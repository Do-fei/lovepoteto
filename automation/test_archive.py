import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import check
from editor import validate, write
from sources import CHANNELS, chapters, from_feed, parse_post, parse_video, posted


class ArchiveTest(unittest.TestCase):
    pid='2133398629218210138'

    def setUp(self):
        self.tweet=dict(id=self.pid,author=dict(id=2832427459,screen_name='poteto'),
                        created_timestamp=int(posted(self.pid).timestamp()),text='post '*80)

    def test_long_post(self):
        self.assertEqual(parse_post(self.pid,self.tweet)['kind'],'post')
        self.assertIsNone(parse_post(self.pid,dict(self.tweet,text='hello')))
        self.assertIsNone(parse_post(self.pid,dict(self.tweet,replying_to='example')))
        with self.assertRaises(ValueError):
            parse_post(self.pid,dict(self.tweet,author=dict(id=1,screen_name='poteto')))
        with self.assertRaises(ValueError):
            parse_post(self.pid,dict(self.tweet,created_timestamp=0))
        with self.assertRaises(ValueError):
            parse_post(self.pid,dict(self.tweet,text='preview…',is_note_tweet=True))

    def test_article(self):
        article=dict(title='Example',content=dict(blocks=[dict(text='paragraph '*50)]))
        item=parse_post(self.pid,dict(self.tweet,article=article))
        self.assertEqual(item['kind'],'article')
        self.assertIn('paragraph',item['text'])
        article['preview_text']=item['text']
        with self.assertRaises(ValueError):
            parse_post(self.pid,dict(self.tweet,article=article))

    def test_video(self):
        vid='abcdefghijk'
        desc='Lauren Tan on engineering '*25+'\n00:00 Intro\n01:15 Tests\n02:30 Agent tools\n03:50 Review'
        details=dict(videoId=vid,channelId=next(iter(CHANNELS)),lengthSeconds='500',
                     title='Interview with Lauren Tan',shortDescription=desc)
        player=dict(videoDetails=details,microformat=dict(playerMicroformatRenderer=dict(publishDate='2026-12-01T00:00:00Z')))
        item=parse_video(vid,player,[],True)
        self.assertEqual([c[0] for c in item['cues']],[75,150,230])
        with self.assertRaises(ValueError):
            parse_video(vid,player,[{'title':details['title']}],True)
        details['channelId']='unverified'
        with self.assertRaises(ValueError):
            parse_video(vid,player,[],True)
        with self.assertRaises(ValueError):
            chapters(desc,200)
        with self.assertRaises(ValueError):
            chapters(desc+'\n01:20 repeat',500)

    @patch('sources.fetch')
    def test_feed_corroboration(self,fetch):
        channel=next(iter(CHANNELS))
        record=dict(videoId='abcdefghijk',channelId=channel,publishDate='2026-12-01T00:00:00Z')
        hit=dict(videoId=record['videoId'],lengthText=dict(simpleText='1:32:42'),
                 ownerText=dict(runs=[dict(navigationEndpoint=dict(browseEndpoint=dict(browseId=channel)))]))
        fetch.return_value='"videoRenderer":'+json.dumps(hit)
        self.assertEqual(from_feed(record)['videoDetails']['lengthSeconds'],5562)
        with self.assertRaises(ValueError):
            from_feed(dict(record,channelId='wrong-channel'))
        with self.assertRaises(ValueError):
            from_feed(dict(record,videoId='wrong-video'))

    def test_veto_and_language(self):
        item=parse_post(self.pid,self.tweet)
        ja=json.loads(Path('japanese.json').read_text())['articles']['pr-signals']
        en={k:'The details of engineering work matter to the reader.' for k in ja}
        for key in ('detail','note'):
            en[key]='What would you ask about the specific engineering work?'
        zh={k:'工作细节值得仔细推敲。' for k in ja}
        tr=dict(en=en,zh=zh,ja=ja)
        validate(item,tr)
        with self.assertRaisesRegex(ValueError,'hypothetical'):
            validate(dict(item,text='You might consider doing this'),tr)
        bad=copy.deepcopy(tr)
        bad['en']['detail']='Work must always proceed quickly.'
        with self.assertRaisesRegex(ValueError,'reader questions'):
            validate(item,bad)
        bad=copy.deepcopy(tr)
        bad['en']['title']='<script>'
        with self.assertRaises(ValueError):
            validate(item,bad)
        with patch('editor.ask',side_effect=[en,zh,ja,dict(primary=True,substantive=True,grounded=False,faithful=True,safe=True)]):
            with self.assertRaisesRegex(ValueError,'grounded'):
                write(item)
        conditional=dict(item,text='If you use the tool, you might find a bug.')
        correction=dict(example='If you use the tool, you might find a bug.')
        verdict=dict(primary=True,substantive=True,grounded=True,faithful=True,safe=True)
        with patch('editor.ask',side_effect=[en.copy(),correction,zh,ja,verdict]) as ask:
            self.assertEqual(write(conditional)['en']['example'],correction['example'])
            self.assertEqual(ask.call_args_list[2].args[1]['example'],correction['example'])
            self.assertEqual(ask.call_count,5)
        with patch('editor.ask',side_effect=[en.copy(),dict(example='A bug was found.')]) as ask:
            with self.assertRaisesRegex(ValueError,'hypothetical'):
                write(conditional)
            self.assertEqual(ask.call_count,2)

    @patch('check.discover_x',return_value={'2133398629218210138','2132325221256532115'})
    @patch('check.load_post')
    @patch('check.collect')
    def test_no_repeat(self,collect,load,discover_x):
        collect.side_effect=[{'u5OUdy1VuEw'},set()]
        held={self.pid:[check.epoch,0],'u5OUdy1VuEw':[check.epoch,0]}
        self.assertEqual(check.discover(held,{}),[])
        self.assertEqual(held,{})
        load.assert_not_called()
