"""Use the real exporter and player parser to measure complete, displayable lines."""
import json,sys
from pathlib import Path
from common import sha,atomic
from lrc import export,validate
from preliminary import gold
def run(n):
    decisions=Path('private/decisions')/n/'clean.json';d=json.loads(decisions.read_text())
    text=Path('private/inputs')/n/'lyrics.txt'
    lines=text.read_text().splitlines()
    obs=[x if x and (x['acoustic'] or x['lexical']) else None for x in d['rows']]
    dest=Path('private/examples');dest.mkdir(exist_ok=True)
    path=dest/(n+'-'+sha(decisions)[:12]); provenance={'source_sha256':d['source_sha'],'text_sha256':sha(text),'policy_sha256':d['policy'],'decisions_sha256':sha(decisions),'recording':n}
    if not path.exists():export(path,lines,obs,provenance)
    elif json.loads((path/'draft.json').read_text())['provenance']!=provenance:raise ValueError('example identity')
    published=(path/'lines.draft.lrc').exists()
    plain=validate((path/'lines.draft.lrc').read_text(),False) if published else []
    rich=validate((path/'words.draft.lrc').read_text(),True) if published else []
    if plain!=rich:raise ValueError('parse disagreement')
    truth,starts=gold(n);idx=0;k=0;hits=0;words=0
    for ref,line in zip(starts,lines,strict=True):
        block=obs[idx:idx+len(line.split())];idx+=len(block)
        if not all(block):continue
        stamp,parsed=plain[k];k+=1
        if parsed!=line:raise ValueError('text fidelity')
        words+=len(block);hits+=int(abs(stamp-starts[ref])<=.5)
    if k!=len(plain):raise ValueError('round trip count')
    return dict(case=n,reference_lines=len(lines),exported_lines=k,exported_lines_at500=hits,exported_words=words,private_directory=str(path))
if __name__=='__main__':
    records=[run(n) for n in sys.argv[1:]]
    import fcntl
    target=Path('results/lrc-coverage.json')
    # One partial replay must not erase another recording's export receipt.
    with Path('private/export-coverage.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        previous={r['case']:r for r in json.loads(target.read_text())} if target.exists() else {}
        previous.update({r['case']:r for r in records})
        atomic(target,[previous[k] for k in sorted(previous)])
