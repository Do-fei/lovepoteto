"""Read-only job. No repository credentials, model tools, or paid APIs."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from editor import write
from sources import (CHANNELS, NOW, SINCE, VIDEO_ID, feed, load_post,
                     load_video, parallel, require, search)
from x_index import X_SINCE, discover_x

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
    if not healthy:
        errors.append(fn.__name__)
    return ids


def link(pid):
    return '['+pid+']('+('https://x.com/poteto/status/' if len(pid)==19
                          else 'https://www.youtube.com/watch?v=')+pid+')'


def discover(held, checked):
    articles=json.loads(Path('archive.json').read_text())['articles']
    talks=json.loads(Path('talks.json').read_text())
    known={a[1] for a in articles}|{t['id'] for t in talks}
    # Exact IDs resolved by manual review may still be in the last Actions cache.
    reviewed=set(json.loads(Path(__file__).with_name('reviewed.json').read_text()))
    xids=discover_x(articles,log,errors)
    records={}
    vids=collect(feed,CHANNELS,records) | collect(search,['"Lauren Tan" poteto','"poteto" "Grok"'])
    candidates=set(xids)
    candidates.update(v for v in vids if v and re.fullmatch(VIDEO_ID,v))
    for pid, expiry in list(checked.items()):
        if expiry<=epoch or pid in held or pid in known or pid in reviewed:
            del checked[pid]
    for pid in list(held):
        if len(pid)==19:
            expired=held[pid][0]<X_SINCE.timestamp()
        else:
            expired=held[pid][0]<SINCE.timestamp()
        if expired:
            log('Retry window elapsed '+link(pid))
        if pid in known or pid in reviewed or expired:
            del held[pid]
    ids=(candidates|set(held))-known-reviewed-set(checked)
    ready={k for k in ids if k not in held or held[k][1]<=epoch}
    log(f'{len(known)} already archived · {len(ready)} to inspect · {len(ids-ready)} deferred')
    def load(pid):
        return load_post(pid) if len(pid)==19 else load_video(pid,talks,record=records.get(pid))
    items=[]
    verified_x=0
    for pid,item,error in parallel(load,ready):
        first=held.pop(pid,[epoch])[0]
        if not error and len(pid)==19:
            verified_x+=1
        if error:
            log('Retry '+link(pid)+' · '+error)
            held[pid]=[first,0]
        elif item:
            log('Eligible for review '+link(pid))
            items.append(item)
            held[pid]=[first,0]
        elif len(pid)==19:
            # Only cache a definitive negative, never failed or incomplete responses.
            checked[pid]=epoch+86400
    attempted_x=sum(len(pid)==19 for pid in ready)
    log(f'X body checks · {verified_x}/{attempted_x} successful · {len(checked)} recent exclusions cached')
    if attempted_x and not verified_x:
        errors.append('no X bodies verified')
    for pid in sorted(ids-ready):
        log('Awaiting another review '+link(pid))
    # Break ties by publication date and reserve a slot for fresh work.
    items.sort(key=lambda item:item['date'],reverse=True)
    return items[:1]+sorted(items[1:],key=lambda item:held[item['id']][0])


def state():
    saved=json.loads(pending.read_text()) if pending.exists() else {}
    # The previous cache contained just the queue.
    return saved if 'queue' in saved else {'queue':saved,'checked':{}}


def save(saved):
    pending.write_text(json.dumps(saved,sort_keys=True))


def collect_batch(batch):
    saved=state()
    items=discover(saved['queue'],saved['checked'])
    save(saved)
    # Full source material stays on this runner, never in the cache or artifact.
    batch.write_text(json.dumps(items[:3]))
    log(f"{len(items)} eligible · {max(0,len(items)-3)} waiting for a later batch · {len(saved['queue'])-len(items)} held for retry")
    if errors:
        log('Incomplete scan · '+', '.join(errors))
        output('incomplete','yes')


def edit(batch,replay):
    saved=state()
    held=saved['queue']
    if replay:
        items=[load_post('2133398629218210138')]
        require(items[0] and items[0]['kind']=='post','failed long post replay')
        log('Replay only · publishing disabled')
    else:
        items=json.loads(batch.read_text())
    accepted=[]
    if items:
        subprocess.run(['bash','automation/start-model.sh'],check=True)
    for item in items:
        pid=item['id']
        try:
            tr=write(item)
        except Exception as e:
            if replay:
                raise
            reason=str(e) if type(e) is ValueError else type(e).__name__
            log('Review held '+link(pid)+' · '+reason)
            # Defer failed reviews so the rest of the batch can proceed.
            held[pid][1]=epoch+(86400 if isinstance(e,ValueError) else 3600)
            if not isinstance(e,ValueError):
                errors.append('editor')
            continue
        log('Verified '+item['kind']+' '+link(pid))
        # Keep the ID queued until a future scan sees it in the committed archive.
        accepted.append(({k:v for k,v in item.items() if k!='text'},tr))
    if not replay and len(accepted)<len(items):
        save(saved)
        output('cooldown','yes')
    if accepted:
        proposals.write_text(json.dumps(accepted,ensure_ascii=False))
        output('ready','yes')
    log(f'{len(accepted)} passed review')
    if errors:
        output('incomplete','yes')
    if replay:
        require(len(accepted)==1,'failed replay')


if __name__=='__main__':
    batch=Path(os.environ['RUNNER_TEMP'])/'editor-batch.json'
    try:
        if sys.argv[1:]==['--collect']:
            collect_batch(batch)
        elif sys.argv[1:] in (['--edit'],['--replay']):
            edit(batch,sys.argv[1]=='--replay')
        else:
            sys.exit('Choose --collect, --edit or --replay')
    finally:
        if 'GITHUB_STEP_SUMMARY' in os.environ:
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
                print('## LovePoteto · '+NOW.isoformat()+'\n'+'\n'.join(report),file=f)
