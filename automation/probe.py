from sources import *
import html
from urllib.parse import urljoin,urlparse
recent={a[1] for a in json.load(open('archive.json'))['articles'] if a[14:] and a[14]=='post'}
def scan(path):
    base='https://www.teapawt.org/poteto'+path
    url=base
    for i in range(7):
        s=fetch(url)
        ids=set(re.findall(r'(?i)/poteto/(?:status|article)/(\d{19})',s))
        mains=re.findall(r'class="tweet-link" href="/poteto/status/(\d+)',s)
        dates=re.findall(r'class="tweet-date">.*?href="/poteto/status/(\d+)',s)
        nexts=[html.unescape(u) for u in re.findall('href="([^"]+)"',s) if 'cursor=' in u or '?page=' in u]
        print(path or 'timeline',i,len(ids),len(mains),len(dates),[str(posted(p).date()) for p in dates[:2]+dates[-2:]],sorted(recent&ids),[n.split('=')[0] for n in nexts])
        if not i:
            m=s.find('timeline-item')
            print(path,s[m:m+300], re.findall(r'.{0,70}class="tweet-date".{0,130}',s)[:1],re.findall(r'.{0,125}Load more.{0,120}',s)[-1:])
        if not nexts or not ids:break
        url=urljoin(base,nexts[-1])
        if urlparse(url).netloc!=urlparse(base).netloc or urlparse(url).path!=urlparse(base).path:break
for k,n,e in parallel(scan,['','/articles']):print(k,e)
