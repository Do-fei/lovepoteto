from sources import feed,from_feed,parse_video
from editor import write
import json
pid='wyM8cSv85hk'
item=parse_video(pid,from_feed(feed('UCxBcwypKK-W3GHd_RZ9FZrQ')[pid]),[])
print('Verified',item['id'],item['duration'],len(item['cues']))
result=write(item)
del item['text']
json.dump([[item,result]],open('proposals.json','w'))
