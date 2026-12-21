from x_index import *
import json
from sources import load_post
rows=json.load(open('archive.json'))['articles']
known={a[1] for a in rows}
hidden={a[1] for a in rows if a[0] in {'rules-in-code','factory-checks','shared-room','quick-fixes','bot-briefing'}}
errors=[]
ids=discover_x([a for a in rows if a[1] not in hidden],print,errors)
print('Discovery without archived examples', len(ids&hidden),'of',len(hidden),errors)
for pid,it,err in parallel(load_post,ids-(known-hidden)):
    if err or it:
        print(pid,posted(pid).date(),err or (it['kind'],len(it['text']),pid in hidden))
