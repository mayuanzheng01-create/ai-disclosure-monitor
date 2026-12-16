"""Refuse to replace a Pages artifact if a new archive has never verified a source."""
import json
from pathlib import Path
from urllib.parse import urlsplit
p=Path('production')
data=json.loads((p/'archive.json').read_text(encoding='utf-8'))
assert (p/'index.html').is_file(), 'HTML build missing'
assert set(data['status']), 'No collection evidence'
success={m for group in data['status'].values() for m,s in group.items() if s.get('last_success')}
assert success=={'CN','HK','US'}, f'Markets with no successful collection in this archive: {sorted({"CN","HK","US"}-success)}'
rows=data['records']
assert len(rows)==len({r['id'] for r in rows}), 'Duplicate announcement identifiers'
assert all(urlsplit(r['url']).scheme=='https' for r in rows)
assert all(r['priority'] in {'重要','一般','例行'} for r in rows)
print('Verified artifact:',len(rows),'unique public announcements')
