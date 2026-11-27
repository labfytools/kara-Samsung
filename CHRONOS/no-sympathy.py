"""Validate two exact prepared recording identities and stage untimed text privately."""
from pathlib import Path
import json,sys
from common import atomic,sha
from hashlib import sha256
sys.path.insert(0,str(Path('../bin').resolve()))
from _kara_prepare import CACHE_ROOT,path_id,SECTION
from _kara_words import words
p=Path('private/edition-input');p.mkdir(exist_ok=True)
if len(sys.argv)!=3:raise SystemExit('no-sympathy.py SHORT_RECORDING LONG_RECORDING')
for label,audio in zip(('short','long'),map(Path,sys.argv[1:]),strict=True):
    receipt=CACHE_ROOT/path_id(audio)/'prepared.json'
    d=json.loads(receipt.read_text());text=d['source_lrc']
    if sha(audio)!=d['audio']['sha256'] or sha256(text.encode()).hexdigest()!=d['source']['sha256']:raise ValueError('source mismatch')
    lines=[r.strip() for r in text.splitlines() if words(r) and not SECTION.fullmatch(r.strip())]
    if any('[' in r or '<' in r for r in lines):raise ValueError('expected plain lyrics')
    (p/(label+'.txt')).write_text('\n'.join(lines))
    atomic(p/(label+'.json'),dict(recording_sha=sha(audio),source_sha=d['source']['sha256'],receipt_sha=sha(receipt),line_count=len(lines),tokens=sum(len(words(r)) for r in lines)))
