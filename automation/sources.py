"""Discover public links. Never follow an arbitrary URL found in a post."""
import concurrent.futures
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from urllib.parse import quote_plus

CST = timezone(timedelta(hours=8))
WINDOW = 30
# Public indexes only provide leads. Validate the account and content separately.
MIRRORS = ['www.teapawt.org', 'www.nitter.gq', 'teapawt.net']
CHANNELS = {
    'UCxBcwypKK-W3GHd_RZ9FZrQ': 'Latent Space',
    'UCyU5wkjgQYGRB0hIHMwm2Sg': 'Syntax',
    'UCpe4azYvizhOPP22aSYnxwQ': 'Matt Palmer',
    'UCLKPca3kwwd-B59HNr-_lvA': 'AI Engineer',
    'UCswG6FSbgZjbWtdf_hMLaow': 'Matt Pocock',
    'UCcefcZRL2oaA_uBNeo5UOWg': 'Y Combinator',
    'UCnpBg7yqNauHtlNSpOl5-cg': 'Peter Yang',
    'UClWkDGXEzsh77GAhs90wpXw': 'MTS',
}
VIDEO_ID = r'[a-zA-Z0-9_-]{11}'
POST_ID = r'\d{19}'
NAME = re.compile(r'\b(?:Lauren Tan|poteto)\b', re.I)
YOUTUBE = 'https://www.youtube.com/'
NOW = datetime.now(timezone.utc)
SINCE = NOW - timedelta(days=WINDOW)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def fetch(url):
    r = subprocess.run(['curl','--proto','=https','-fsSL','--max-redirs','3',
                        '--max-time','20','--max-filesize','8000000','--compressed',url],
                       capture_output=True, timeout=25)
    require(not r.returncode, 'request failed (%s)' % r.returncode)
    return r.stdout.decode('utf-8')


def posted(pid):
    return datetime.fromtimestamp(((int(pid) >> 22) + 1288834974657) / 1000, CST)


def parse_post(pid, tweet):
    author = tweet['author']
    require(str(tweet['id']) == pid and str(author['id']) == '2832427459'
            and author['screen_name'].lower() == 'poteto' and not author.get('protected'),
            'account or ID mismatch')
    require(abs(tweet['created_timestamp']-posted(pid).timestamp()) < 3, 'date mismatch')
    if tweet.get('replying_to_status') or tweet.get('reposted_by') or tweet.get('replying_to'):
        return None
    article = tweet.get('article')
    if article:
        title = article['title'].strip()
        body = '\n'.join(b['text'] for b in article['content']['blocks'] if b.get('text')).strip()
        require(title and len(body) >= 280 and body != article.get('preview_text'), 'incomplete article')
    else:
        body = tweet['text'].strip()
        require(body, 'missing post text')
        if not tweet.get('is_note_tweet') and len(re.sub(r'https?://\S+', '', body)) <= 280:
            return None
        require(len(body) > 280 and not body.endswith(('…','...')), 'check long post for truncation')
        title = '“' + ' '.join(body.split()[:9])[:80].rstrip('.,:') + '…”'
    return dict(id=pid, kind='article' if article else 'post', date=posted(pid).date().isoformat(),
                original=title, text=body)


def load_post(pid):
    require(re.fullmatch(POST_ID,pid),'invalid status ID')
    tweet = json.loads(fetch('https://api.fxtwitter.com/poteto/status/' + pid))['tweet']
    return parse_post(pid, tweet)


def search(query):
    after = (SINCE-timedelta(days=1)).date().isoformat()
    page = fetch(YOUTUBE+'results?search_query='+quote_plus(query+' after:'+after)+'&sp=CAI%253D')
    hits = set()
    require('"videoRenderer":' in page or 'No results found' in page, 'unavailable results')
    for m in re.finditer('"videoRenderer":',page):
        video = json.JSONDecoder().raw_decode(page,m.end())[0]
        title = ''.join(r['text'] for r in video['title']['runs'])
        channel = video['ownerText']['runs'][0].get('navigationEndpoint',{}).get('browseEndpoint',{}).get('browseId')
        if NAME.search(title) or channel in CHANNELS or NAME.search(str(video.get('detailedMetadataSnippets',''))):
            hits.add(video['videoId'])
    return hits


def channel_leads(page):
    """Title matches are leads only, never sufficient to publish a video."""
    hits = {}
    seen = 0
    for match in re.finditer(r'"(lockupViewModel|videoRenderer)":\s*',page):
        row=json.JSONDecoder().raw_decode(page, match.end())[0]
        if match[1]=='lockupViewModel':
            vid=row.get('contentId','')
            title=row.get('metadata',{}).get('lockupMetadataViewModel',{}).get('title',{}).get('content','')
        else:
            vid=row.get('videoId','')
            title=''.join(part.get('text','') for part in row.get('title',{}).get('runs',[]))
        if re.fullmatch(VIDEO_ID,vid) and title:
            seen+=1
            if NAME.search(title):
                hits[vid]=None
    require(seen,'empty YouTube channel page')
    return hits


def feed(channel):
    require(channel in CHANNELS,'unknown channel')
    try:
        return rss_feed(channel)
    except (ValueError,ET.ParseError,subprocess.TimeoutExpired,TypeError):
        print('RSS unavailable, checking public videos for',CHANNELS[channel])
        return channel_leads(fetch(YOUTUBE+'channel/'+channel+'/videos'))


def rss_feed(channel):
    root = ET.fromstring(fetch(YOUTUBE+'feeds/videos.xml?channel_id='+channel))
    require(root.tag.endswith('feed') and root.findall('{*}entry'), 'unavailable feed')
    records={}
    for entry in root.findall('{*}entry'):
        vid=entry.findtext('{*}videoId') or ''
        title=entry.findtext('{*}title') or ''
        desc=entry.findtext('.//{*}description') or ''
        date=entry.findtext('{*}published')
        if (re.fullmatch(VIDEO_ID,vid) and entry.findtext('{*}channelId')==channel
                and NAME.search(title+' '+desc)
                and datetime.fromisoformat(date.replace('Z','+00:00')) >= SINCE):
            records[vid]=dict(channelId=channel,videoId=vid,title=title,shortDescription=desc,publishDate=date)
    return records


def from_feed(record):
    """Require YouTube search to confirm the exact feed item and runtime."""
    page=fetch(YOUTUBE+'results?search_query='+record['videoId'])
    for m in re.finditer('"videoRenderer":',page):
        hit=json.JSONDecoder().raw_decode(page,m.end())[0]
        if hit.get('videoId')!=record['videoId']:
            continue
        owner=hit['ownerText']['runs'][0]['navigationEndpoint']['browseEndpoint']['browseId']
        require(owner==record['channelId'] and owner in CHANNELS,'channel mismatch')
        runtime=hit.get('lengthText',{}).get('simpleText','')
        require(re.fullmatch(r'(?:[0-9]{1,2}:)?[0-9]{1,2}:[0-5][0-9]',runtime),'unknown runtime')
        seconds=sum(int(n)*60**i for i,n in enumerate(reversed(runtime.split(':'))))
        require('LIVE' not in str(hit.get('badges',[])), 'live or upcoming video')
        return dict(videoDetails=dict(record,lengthSeconds=seconds),
                    microformat=dict(playerMicroformatRenderer=dict(publishDate=record['publishDate'])))
    raise ValueError('could not corroborate feed metadata')


def chapters(desc, duration):
    cues = []
    for line in desc.splitlines():
        m = re.match(r'^\s*\[?(?:(\d{1,2}):)?(\d{1,2}):([0-5]\d)\]?\s*[-–—|:]?\s+(.+)',line)
        if not m:
            continue
        h,minute,second,label = m.groups()
        sec = int(h or 0)*3600+int(minute)*60+int(second)
        require((not h or int(minute)<60) and sec < duration and (not cues or sec>cues[-1][0]), 'invalid chapter order')
        if sec and not re.search(r'\b(sponsor|intro|outro|ads?|brought to you|shameless plugs)\b|https?://', label, re.I):
            cues.append([sec,label.strip()[:160]])
    require(len(cues)>=3, 'insufficient host chapters')
    n = min(5,len(cues))
    return [cues[round(i*(len(cues)-1)/(n-1))] for i in range(n)]


def parse_video(vid,player,existing,allow_old=False):
    require('videoDetails' in player, 'missing YouTube details')
    v = player['videoDetails']
    require(v['videoId']==vid and not v.get('isPrivate'), 'video mismatch')
    meta = player['microformat']['playerMicroformatRenderer']
    when = datetime.fromisoformat(meta['publishDate'].replace('Z','+00:00'))
    if not when.tzinfo:
        when = when.replace(tzinfo=timezone.utc)
    if not allow_old and when < SINCE:
        return None
    title,desc = v['title'], v['shortDescription']
    if not NAME.search(title+' '+desc[:500]):
        return None
    require(v['channelId'] in CHANNELS, 'unconfirmed host or reupload')
    require(not v.get('isLive') and when <= NOW and not meta.get('isUnlisted'), 'not yet publicly archived')
    duration = int(v['lengthSeconds'])
    require(duration >= 300 and len(desc) >= 300 and len(desc.split())>=60, 'insufficient description')
    require(re.search(r'\b(react|pstack|grok|cursor|spacex|coding|agents?|engineering|compiler|poteto)\b',title+' '+desc,re.I),'ambiguous identity')
    for row in existing:
        a,b=[re.sub(r'\W+','',s.lower()) for s in (title,row['title'])]
        require(SequenceMatcher(None,a,b).ratio()<.9, 'possible duplicate session')
    return dict(kind='video',id=vid,original=title,date=when.isoformat(),duration=duration,
                channel=v['channelId'],cues=chapters(desc,duration),text=desc[:6000])


def load_video(vid, existing, allow_old=False, record=None):
    require(re.fullmatch(VIDEO_ID,vid),'invalid video ID')
    try:
        s=fetch(YOUTUBE+'watch?v='+vid)
        m=re.search(r'var ytInitialPlayerResponse\s*=\s*',s)
        require(m,'unavailable video page')
        player=json.JSONDecoder().raw_decode(s,m.end())[0]
        require('videoDetails' in player,'missing YouTube details')
    except (ValueError,subprocess.TimeoutExpired):
        if not record:
            raise
        player=from_feed(record)
    return parse_video(vid,player,existing,allow_old)


def parallel(fn, items):
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        futures=[(k,pool.submit(fn,k)) for k in sorted(items)]
        for k,future in futures:
            try:
                yield k,future.result(),None
            except Exception as e:
                yield k,None,str(e) if type(e) is ValueError else type(e).__name__
