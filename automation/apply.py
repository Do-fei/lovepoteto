"""Only structured proposals cross from discovery into the publishing job."""
import json
import re
import sys
import textwrap
from datetime import datetime
from pathlib import Path

from editor import DISCLOSE, validate
from sources import CHANNELS, POST_ID, VIDEO_ID, posted, require

LABEL = {'en':'AI-assisted reading. ', 'zh':'本篇由 AI 辅助整理。', 'ja':'AI を活用して作成した解説です。'}


def cover(key, item, title):
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    path = Path('docs/assets/covers', key+'.jpg')
    require(not path.exists(), 'cover collision')
    scene = Image.open('docs/assets/sakura-night.jpg').convert('RGB')
    canvas = ImageOps.fit(scene, (960,540), centering=(1,0.5))
    fade = Image.new('L',(960,1))
    fade.putdata([int(max(0,min(239,(805-x)*0.86))) for x in range(960)])
    canvas.paste((12,20,49),(0,0,960,540),fade.resize(canvas.size))
    draw = ImageDraw.Draw(canvas)
    def font(name,size):
        return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVu'+name+'.ttf',size)
    mono = font('SansMono',21)
    section = {'article':'X ARTICLE','post':'LONG POST','video':'SCREENING'}[item['kind']]
    draw.text((56,54),'LOVE POTETO   /   '+section,font=mono,fill='#ffbbd2')
    draw.line((57,104,138,104), fill='#9edcfa', width=3)
    for size in range(52,16,-1):
        face = font('Serif-Bold',size)
        lines = textwrap.fill(title, max(12,int(865/size)))
        box = draw.multiline_textbbox((0,0),lines,font=face,spacing=9)
        if box[2]<=560 and box[3]<=300:
            break
    draw.multiline_text((54,265-box[3]/2),lines,font=face,fill='#fff6f4',spacing=9)
    draw.text((56,455),item['date'][:10]+'    /    @poteto',font=mono,fill='#aadaf7')
    canvas.save(path,quality=90,optimize=True)


def apply(proposals, replay=False):
    archive, talks, jp = [json.loads(Path(f+'.json').read_text()) for f in ('archive','talks','japanese')]
    require(0<len(proposals)<=3,'invalid batch size')
    for item,tr in proposals:
        pid,kind,date = item['id'],item['kind'],item['date']
        require(isinstance(item['original'],str) and 0<len(item['original'])<=350,'invalid title')
        require(kind in ('video','post','article'),'unknown source')
        if kind=='video':
            require(re.fullmatch(VIDEO_ID,pid) and datetime.fromisoformat(date).tzinfo,'invalid video')
            require(item['channel'] in CHANNELS and type(item['duration']) is int,'invalid metadata')
            times=[c[0] for c in item['cues']]
            require(3<=len(times)<=5 and all(type(t) is int for t in times)
                    and sorted(set(times))==times and 0<times[0]<times[-1]<item['duration'],'bad chapters')
            slug=pid
        else:
            require(re.fullmatch(POST_ID,pid) and date==posted(pid).date().isoformat(),'invalid post')
            slug='x-'+pid
        if replay:
            archive['articles']=[a for a in archive['articles'] if a[1]!=pid]
            talks=[t for t in talks if t['id']!=pid]
            Path('docs/assets/covers',slug+'.jpg').unlink(missing_ok=True)
        require(all(t['id']!=pid for t in talks) and all(a[1]!=pid for a in archive['articles']),'duplicate source')
        validate(item,tr)
        en,zh,ja=tr['en'],tr['zh'],tr['ja']
        cover(slug,item,en['title'])
        if kind=='video':
            talks.insert(0, dict(id=pid, event=date[:4]+' · '+CHANNELS[item['channel']],
                title=item['original'], titleZh=zh['title'], zh=DISCLOSE['zh']+zh['notes'],
                en=DISCLOSE['en']+en['notes'], duration=item['duration'],
                chapters=[[s,zh['cue'+str(s)],en['cue'+str(s)]] for s in times],
                source='https://www.youtube.com/watch?v='+pid,youtubePublishedAt=date))
            jp['talks'][pid]=dict(title=ja['title'],notes=DISCLOSE['ja']+ja['notes'],
                                  chapters={str(s):ja['cue'+str(s)] for s in times})
        else:
            row=[slug,pid,date,item['original'],zh['title'],en['title'],None,
                 zh['opening'],en['opening'],zh['example'],en['example'],
                 LABEL['zh']+zh['note'],LABEL['en']+en['note'],
                 [zh['detailTitle'],en['detailTitle'],zh['detail'],en['detail']]]
            if kind=='post':
                row.append('post')
            archive['articles'].insert(0,row)
            jp['articles'][slug]={**ja,'note':LABEL['ja']+ja['note']}
    archive['articles'].sort(key=lambda a:a[2],reverse=True)
    for f,data in [('archive',archive),('talks',talks),('japanese',jp)]:
        Path(f+'.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    apply(json.loads(Path(sys.argv[1]).read_text()),sys.argv[2:]==['--replay'])
