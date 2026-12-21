"""Public X indexes are leads only. All ID and authorship checks live in sources."""
import re
from datetime import timedelta
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlencode, urlsplit
from xml.etree import ElementTree as ET

from sources import MIRRORS, NOW, fetch, parallel, posted, require

X_DAYS = 60
X_SINCE = NOW - timedelta(days=X_DAYS)
MAX_PAGES = 16
LINK = re.compile(r'/poteto/(?:status|article)/([0-9]{19})\b', re.I)


class Page(HTMLParser):
    """Never use sidebar links, quotes, or pinned posts as pagination boundaries."""
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.ids = set()
        self.main = []
        self.cursor = None
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get('class') or '').split()
        if 'timeline-item' in classes:
            self.current = None
        if 'pinned' in classes and self.current:
            self.main.remove(self.current)
            self.current = None
        if tag != 'a':
            return
        href = attrs.get('href') or ''
        m = LINK.search(href)
        if m and posted(m[1]) <= NOW:
            self.ids.add(m[1])
            if 'tweet-link' in classes:
                self.current = m[1]
                self.main.append(m[1])
        if 'cursor=' in href and len(href) <= 3000:
            url = urlsplit(href)
            if not url.netloc and not url.scheme and url.path in ('', self.path):
                # Only the opaque cursor is reused, never the destination link.
                value = parse_qs(url.query).get('cursor', [''])[0]
                if value:
                    self.cursor = value


def walk(host, path, cutoff, limit, found, note):
    seen = set()
    cursor = None
    page_ids = set()
    for number in range(1, limit+1):
        url = 'https://' + host + path
        if cursor:
            url += '?' + urlencode({'cursor':cursor})
        page = Page(path)
        page.feed(fetch(url))
        found.update(page.ids)
        rows = page.main
        require(rows, 'no dated timeline entries')
        require(set(rows)-page_ids, 'repeated page')
        page_ids.update(rows)
        dates = [posted(pid) for pid in rows]
        note(f'{host}{path} p{number} · {len(rows)} rows · {min(dates).date()} – {max(dates).date()}')
        # A single old item in a conversation must not terminate the sweep.
        if len(dates)>=2 and max(dates[-3:]) < cutoff:
            return
        require(page.cursor, 'missing next page before cutoff')
        require(page.cursor not in seen, 'repeated cursor')
        cursor = page.cursor
        seen.add(cursor)
    raise ValueError('page budget exhausted')


def inspect(path, cutoff=X_SINCE):
    found = set()
    notes = []
    hosts = MIRRORS[1:]+MIRRORS[:1] if path.endswith('/rss') else MIRRORS
    for host in hosts:
        try:
            if path.endswith('/rss'):
                root = ET.fromstring(fetch('https://'+host+path))
                for entry in root.findall('.//item'):
                    m = LINK.search(entry.findtext('link') or '')
                    if m and posted(m[1]) <= NOW:
                        found.add(m[1])
                require(found, 'empty RSS')
            else:
                walk(host, path, cutoff, MAX_PAGES, found, notes.append)
            return found, True, notes
        except Exception as e:
            reason = str(e) if type(e) is ValueError else type(e).__name__
            notes.append(f'{host}{path} · {reason}')
    return found, False, notes


def headlines(host):
    page=Page('/poteto')
    page.feed(fetch('https://'+host+'/poteto'))
    require(page.main, 'empty timeline')
    return page.ids


def discover_x(articles, log, errors, cutoff=X_SINCE):
    ids = set()
    for path, result, error in parallel(lambda p: inspect(p,cutoff),
                                        ['/poteto','/poteto/articles','/poteto/rss']):
        found, complete, notes = result or (set(),False,[error])
        for line in notes:
            log(line)
        log(f'X {path} · {len(found)} links · {len(found-ids)} additional')
        ids.update(found)
        if not complete:
            log('Incomplete coverage '+path)
            if path!='/poteto/rss':
                errors.append(path)
    # Additional hosts can cache different snapshots of the latest posts.
    for host, leads, error in parallel(headlines,MIRRORS[1:]):
        if error:
            log(f'{host} extra snapshot unavailable')
        else:
            log(f'{host} · {len(leads-ids)} additional links')
            ids.update(leads)
    ids={pid for pid in ids if cutoff<=posted(pid)<=NOW}
    expected={a[1] for a in articles if cutoff<=posted(a[1])<=NOW}
    missing=expected-ids
    log(f'X · {len(ids)} distinct links in window · {len(expected)-len(missing)}/{len(expected)} known entries recovered')
    if missing:
        log('Missing known X IDs · '+', '.join(sorted(missing)))
        errors.append('X coverage gap')
    if not ids or NOW-posted(max(ids))>timedelta(days=4):
        errors.append('possibly stale X timeline')
    return ids
