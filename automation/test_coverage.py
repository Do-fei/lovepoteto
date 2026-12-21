import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import check
from sources import NOW, CHANNELS, feed
from x_index import Page, walk, inspect, discover_x


def pid(days):
    stamp=int((NOW-timedelta(days=days)).timestamp()*1000)
    return str((stamp-1288834974657)<<22)


def page(days,cursor=None):
    parts=[f'<div class="timeline-item"><a class="tweet-link" href="/poteto/status/{pid(n)}#m"></a></div>' for n in days]
    if cursor:
        parts.append(f'<a href="/poteto?cursor={cursor}">Load more</a>')
    return ''.join(parts)


class CoverageTest(unittest.TestCase):
    def setUp(self):
        for name in ('report','errors'):
            target=patch.object(check,name,[])
            target.start()
            self.addCleanup(target.stop)
        output=patch('check.output')
        output.start()
        self.addCleanup(output.stop)

    @patch('x_index.fetch')
    def test_overlap_pins_and_quotes(self,fetch):
        pinned=page([120]).replace('</a>','</a><div class="pinned"></div>')
        quote=f'<a href="/poteto/status/{pid(150)}"></a>'
        fetch.side_effect=[pinned+page([0,1,2],'after%2B2')+quote,
                           page([2,15,20],'older'),page([40,61,62,63])]
        found=set()
        walk('example.org','/poteto',NOW-timedelta(days=60),8,found,lambda _:None)
        self.assertIn(pid(40),found)
        self.assertEqual(fetch.call_count,3)
        self.assertEqual(fetch.call_args_list[1].args[0],'https://example.org/poteto?cursor=after%2B2')
        self.assertEqual(len(found),11)

    @patch('x_index.fetch')
    def test_repeated_cursor_and_missing_page_are_partial(self,fetch):
        for second in [page([1,2],'A'),page([3,4],'A'),page([5,6]),'']:
            fetch.side_effect=[page([1,2],'A'),second]
            found=set()
            with self.assertRaises(ValueError):
                walk('example.org','/poteto',NOW-timedelta(days=60),8,found,lambda _:None)
            self.assertIn(pid(1),found)

    def test_external_cursor_and_pinned_date_ignored(self):
        p=Page('/poteto')
        p.feed(page([90]).replace('</a>','</a><div class="pinned"></div>')+
               '<a href="https://example.org/poteto?cursor=abc">Load more</a>')
        self.assertFalse(p.main)
        self.assertIsNone(p.cursor)

    @patch('x_index.fetch')
    def test_failover_preserves_partial_leads(self,fetch):
        fetch.side_effect=[page([1,2],'A'),ValueError('unavailable'),page([3,61,62,63])]
        ids,ok,_=inspect('/poteto')
        self.assertTrue(ok)
        self.assertTrue({pid(1),pid(3)}<=ids)

    @patch('x_index.fetch')
    def test_rss_and_missing_known(self,fetch):
        def serve(url):
            if url.endswith('/rss'):
                return f'<rss><channel><item><link>https://example.org/poteto/status/{pid(1)}#m</link></item></channel></rss>'
            return page([2,62,63,64])
        fetch.side_effect=serve
        errors=[]
        ids=discover_x([['example',pid(12)]],lambda _:None,errors)
        self.assertEqual(ids,{pid(1),pid(2)})
        self.assertIn('X coverage gap',errors)

    @patch('check.collect',return_value=set())
    @patch('check.discover_x')
    @patch('check.load_post')
    def test_retry_disappearing_item_and_negative_cache(self,load,discover,collect):
        queue,checked={},{}
        discover.return_value={pid(1),pid(2)}
        load.side_effect=lambda k: None if k==pid(2) else (_ for _ in ()).throw(ValueError('outage'))
        self.assertEqual(check.discover(queue,checked),[])
        self.assertEqual(set(queue),{pid(1)})
        self.assertEqual(set(checked),{pid(2)})
        discover.return_value={pid(2)}
        load.side_effect=None
        load.return_value=dict(id=pid(1),kind='post',date='2026-01-01')
        self.assertEqual(check.discover(queue,checked)[0]['id'],pid(1))
        self.assertEqual(load.call_count,3)
        checked[pid(2)]=0
        check.discover(queue,checked)
        self.assertEqual(load.call_count,5)

    @patch('sources.fetch')
    def test_channel_page_after_feed_failure(self,fetch):
        title={'title':{'content':'Lauren Tan on tests'}}
        row={'contentId':'abcdefghijk','metadata':{'lockupMetadataViewModel':title}}
        fetch.side_effect=[ValueError('RSS unavailable'),json.dumps({'lockupViewModel':row})]
        self.assertEqual(feed(next(iter(CHANNELS))),{'abcdefghijk':None})
        self.assertTrue(fetch.call_args.args[0].endswith('/videos'))

    def test_checkpoint_survives_failed_publication(self):
        with tempfile.TemporaryDirectory() as folder:
            cache=Path(folder)/'cache'
            batch=Path(folder)/'batch'
            cache.write_text(json.dumps({pid(1):[check.epoch,0]}))
            def find(queue,checked):
                self.assertIn(pid(1),queue)
                for n in range(1,6):
                    queue[pid(n)]=[check.epoch,0]
                return [dict(id=k,text='source',kind='post') for k in queue]
            with patch.object(check,'pending',cache),patch.object(check,'proposals',Path(folder)/'result'),patch('check.discover',find),patch('check.subprocess.run'),patch('check.write',return_value={}):
                check.collect_batch(batch)
                self.assertNotIn('source',cache.read_text())
                self.assertEqual(len(json.loads(batch.read_text())),3)
                check.edit(batch,False)
                self.assertEqual(len(check.state()['queue']),5)
