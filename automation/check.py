"""Read-only job. No repository credentials, model tools, or paid APIs."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from editor import write
from sources import (CHANNELS, NOW, SINCE, POST_ID, VIDEO_ID, feed, index, load_post,
                     load_video, parallel, posted, require, search)

pending = Path('.pending.json')
proposals = Path('proposals.json')
report = []
errors = []
epoch = int(NOW.timestamp())


def log(line):
    print(line)
    report.append('- '+line)


def output(name, value):
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:
            print(name+'='+str(value), file=f)


def collect(fn, keys, records=None):
    ids=set()
    healthy=0
    for key,found,error in parallel(fn, keys):
        label = fn.__name__+' '+(CHANNELS.get(key,key) or 'timeline')
        if error:
            log(label+' unavailable ('+error+')')
        else:
            healthy+=1
            ids.update(found)
            if records is not None:
                records.update(found)
            log(label+' · '+str(len(found))+' links')
    if not healthy or (fn is index and healthy!=len(keys)):
        errors.append(fn.__name__)
    return ids


def link(pid):
    return '['+pid+']('+('https://x.com/poteto/status/' if len(pid)==19
                          else 'https://www.youtube.com/watch?v=')+pid+')'


def discover(held):
    articles=json.loads(Path('archive.json').read_text())['articles']
    talks=json.loads(Path('talks.json').read_text())
    known={a[1] for a in articles}|{t['id'] for t in talks}
    # Exact IDs resolved by manual review may still be in the last Actions cache.
    reviewed=set(json.loads(Path(__file__).with_name('reviewed.json').read_text()))
    xids=collect(index,['','/articles'])
    records={}
    vids=collect(feed,CHANNELS,records) | collect(search,['"Lauren Tan" poteto','"poteto" "Grok"'])
    candidates={pid for pid in xids if SINCE<=posted(pid)<=NOW}
    candidates.update(v for v in vids if v and re.fullmatch(VIDEO_ID,v))
    for pid in list(held):
        if pid in known or pid in reviewed or held[pid][0]<SINCE.timestamp():
            del held[pid]
    ids=(candidates|set(held))-known-reviewed
    ready={k for k in ids if k not in held or held[k][1]<=epoch}
    log(f'{len(known)} already archived · {len(ready)} to inspect · {len(ids-ready)} deferred')
    def load(pid):
        return load_post(pid) if len(pid)==19 else load_video(pid,talks,record=records.get(pid))
    items=[]
    for pid,item,error in parallel(load,ready):
        first=held.pop(pid,[epoch])[0]
        if error:
            log('Retry '+link(pid)+' · '+error)
            held[pid]=[first,0]
        elif item:
            items.append(item)
            held[pid]=[first,0]
    for pid in sorted(ids-ready):
        log('Awaiting another review '+link(pid))
    return sorted(items,key=lambda item:item['date'],reverse=True)


def run(replay):
    old=json.loads(pending.read_text()) if pending.exists() else {}
    held=old.copy()
    if replay:
        items=[load_post('2133398629218210138')]
        require(items[0] and items[0]['kind']=='post','failed long post replay')
        log('Replay only · publishing disabled')
    else:
        items=discover(held)
    accepted=[]
    if items:
        subprocess.run(['bash','automation/start-model.sh'],check=True)
    for item in items[:3]:
        pid=item['id']
        try:
            tr=write(item)
        except ValueError as e:
            if replay:
                raise
            log('Review held '+link(pid)+' · '+(str(e) if type(e) is ValueError else 'invalid result'))
            held[pid][1]=epoch+86400
            continue
        except Exception as e:
            log('Editor error '+link(pid)+' · '+type(e).__name__)
            errors.append('editor')
            continue
        log('Verified '+item['kind']+' '+link(pid))
        held.pop(pid,None)
        accepted.append(({k:v for k,v in item.items() if k!='text'},tr))
    if held!=old and not replay:
        pending.write_text(json.dumps(held,sort_keys=True))
        output('changed','yes')
    if accepted:
        proposals.write_text(json.dumps(accepted,ensure_ascii=False))
        output('ready','yes')
    log(f'{len(accepted)} passed · {len(held)} held for retry')
    if errors:
        log('Incomplete scan · '+', '.join(errors))
        output('incomplete','yes')
    if replay:
        require(len(accepted)==1,'failed replay')


if __name__=='__main__':
    try:
        run(sys.argv[1:]==['--replay'])
    finally:
        if 'GITHUB_STEP_SUMMARY' in os.environ:
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
                print('## LovePoteto · '+NOW.isoformat()+'\n'+'\n'.join(report),file=f)
