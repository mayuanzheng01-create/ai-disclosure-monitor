"""Rule-based announcement classification, not a financial materiality assessment."""
import json,re
from pathlib import Path
RULES=json.loads(Path(__file__).with_name('classification.json').read_text(encoding='utf-8'))
COMPILED=[(r, re.compile(r['pattern'],re.I) if r.get('pattern') else None) for r in RULES]
def classify(title,kind=''):
    f=kind.strip().upper().removesuffix('/A')
    for r, rx in COMPILED:
        if f in r.get('forms',[]) or (rx and rx.search(f'{title} {kind}')):
            return r['category'],r['priority']
    return '其他／待核查','待核查'
