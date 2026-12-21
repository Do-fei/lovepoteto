from sources import *
import html
from urllib.parse import urljoin,urlparse
recent={a[1] for a in json.load(open('archive.json'))['articles'] if a[14:] and a[14]=='post'}
def inspect(url):
    s=fetch(url)
    links=re.findall(r'(?i)/poteto/(?:status|article)/(\d{19})',s)
    print(url[:55],len(s),len(set(links)),sorted(recent & set(links)), 'range',links[:3],links[-3:])
    print(url[:55], [re.sub('(?i)(cursor=)[^"&]+',r'\1...',l.strip())[:160] for l in s.splitlines() if re.search(r'cursor=|show-more|next.page|[?&]page=|load-more|rel="next"',l,re.I)][-5:])
    nexts=[html.unescape(u) for u in re.findall('href="([^"]+)"',s) if 'cursor=' in u or '?page=' in u]
    if nexts:
        dest=urljoin(url,nexts[-1])
        if urlparse(dest).netloc==urlparse(url).netloc and urlparse(dest).path.startswith('/poteto'):
            sec=fetch(dest)
            new=set(re.findall(r'(?i)/poteto/(?:status|article)/(\d{19})',sec))
            print('page 2',url[:55],len(new),len(new-set(links)), sorted(recent & new))
    return len(links)
urls=['https://www.teapawt.org/poteto'+s for s in ['','/articles','/with_replies','/rss','/search?f=tweets&q=since%3A2026-12-03+until%3A2026-12-10']]+['https://www.nitter.gq/poteto','https://teapawt.net/poteto','https://xcopy.uk/poteto','https://syndication.twitter.com/srv/timeline-profile/screen-name/poteto']
for u,_,e in parallel(inspect,urls):
    if e: print(u[:55],e)
