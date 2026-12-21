"""Check the published bytes, including new or changed detail pages and covers."""
import concurrent.futures
import os
import subprocess
import sys
import time
from pathlib import Path

BASE = 'https://do-fei.github.io/lovepoteto/'
HOME = ['index.html','index-zh.html','index-ja.html']


def matches(name):
    path=Path('docs')/name
    result=subprocess.run(['curl','-fsSL','--max-time','15','--max-filesize','8000000',
                           BASE+name+'?v='+os.environ.get('GITHUB_SHA','local')+'-'+str(int(time.time()))],
                          capture_output=True)
    if result.returncode:
        print('Unavailable',name)
        return None
    return result.stdout==path.read_bytes()


if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        status=[matches(name) for name in HOME]
        if False in status:
            print('Live index differs from the archive, scheduling a new deployment')
            with open(os.environ['GITHUB_OUTPUT'],'a') as f:
                print('stale=yes',file=f)
        elif None in status:
            print('::warning::Cannot verify the live homepage')
        else:
            print('All three live homepages match')
    else:
        changed=subprocess.check_output(['git','diff','--diff-filter=AM','--name-only','HEAD^','HEAD','--','docs'],text=True)
        names=set(HOME)|{name[5:] for name in changed.splitlines() if name.endswith(('.html','.jpg','.css'))}
        for delay in [0,10,20,30,45,60]:
            time.sleep(delay)
            with concurrent.futures.ThreadPoolExecutor(6) as pool:
                failures=[name for name,ok in zip(sorted(names),pool.map(matches,sorted(names))) if not ok]
            if not failures:
                print('Verified',len(names),'published files')
                break
            print('Waiting for',failures)
        else:
            sys.exit('Published files do not match')
