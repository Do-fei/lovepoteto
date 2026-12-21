import json
from sources import index,load_post,load_video,require,search
from editor import write
pid='2133398629218210138'
timeline=index('')
articles=index('/articles')
print('Long posts recovered',len(timeline & {a[1] for a in json.load(open('archive.json'))['articles'] if a[-1]=='post'}))
print('Articles recovered',len(articles & {a[1] for a in json.load(open('archive.json'))['articles']}))
require(pid in timeline and '2123159537016533493' in articles,'missing reference posts')
a=load_post('2123159537016533493')
print(a['kind'],len(a['text']))
v=load_video('wyM8cSv85hk',[],True)
print(v['original'],v['cues'])
p=load_post(pid)
print(p['kind'],len(p['text']),flush=True)
for item in [p,v]:
 result=write(item)
 print(json.dumps(result,ensure_ascii=False),flush=True)
