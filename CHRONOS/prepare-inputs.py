import csv,json,hashlib
from pathlib import Path

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
root=Path('../../kara-Samsung/.runtime/omega-ii')
cases={'embers':root/'ctc-heldout/en-embers','crowd':root/'ctc-heldout/en-crowd','seculaire':root/'ctc/fr-seculaire'}
cases.update({p.name:p for p in Path('private/corpus').iterdir()})
manifest={}
frozen=Path('results/corpus.json')
expected=json.loads(frozen.read_text()) if frozen.exists() else {}
for name,p in cases.items():
    hashes={s:sha(p/s) for s in ['audio.mp3','words.words.txt','manual.csv','lines.csv']}
    if name in expected and hashes!=expected[name]['hashes']:raise ValueError('frozen corpus digest '+name)
    if (p/'case.json').exists():
        ref=json.loads((p/'case.json').read_text())
        assert list(hashes.values())==[ref['audio_sha256'],*ref['reference_hashes']]
    lines=[r['lyrics_line'] for r in csv.DictReader((p/'lines.csv').open())]
    words=(p/'words.words.txt').read_text().splitlines()
    assert [w for l in lines for w in l.split()]==words
    d=Path('private/inputs')/name
    d.mkdir(parents=True,exist_ok=True)
    (d/'lyrics.txt').write_text('\n'.join(lines))
    manifest[name]=dict(folder=str(p),hashes=hashes,split={'embers':'dev','hila':'tune','crowd':'regression','seculaire':'regression'}.get(name,'final'))
Path('results/corpus.json').write_text(json.dumps(manifest,indent=2))
