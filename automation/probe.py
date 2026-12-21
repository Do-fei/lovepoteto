import json
from pathlib import Path
import check
from unittest.mock import patch

store = Path('archive.json')
archive=json.loads(store.read_text())
hidden={a[1] for a in archive['articles'] if a[0] in {'rules-in-code','factory-checks','shared-room','quick-fixes','bot-briefing'}}
assert len(hidden)==5
archive['articles']=[a for a in archive['articles'] if a[1] not in hidden]
store.write_text(json.dumps(archive))
held,checked={},{}
items=check.discover(held,checked)
found={i['id'] for i in items if i['kind']=='post'}
print('Recovered standalone posts',len(hidden & found),'of',len(hidden), 'other leads',len(found-hidden),check.errors)
assert hidden <= found and not check.errors
assert not set(held)&set(checked)
