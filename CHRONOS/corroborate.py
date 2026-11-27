"""Create a private review draft only where both verified paths support the same word."""
import argparse,hashlib,json,os,tempfile
from pathlib import Path
from common import sha,atomic
from lrc import export,validate
from source_review import load

def decision(a,b,mode):
    if mode not in ('supported_pair','lexical_pair'):raise ValueError('unknown evidence')
    if not a or not b:return None
    if not (a.get('lexical') or (mode=='supported_pair' and a.get('acoustic'))):return None
    if abs(a['start']-b['start'])>.30+1e-8:return None
    return dict(a,corroboration=dict(mode=mode,second_start=b['start'],second_end=b['end'],teacher=b.get('teacher')))

def draft(left,right,mode):
    a,b=load(left),load(right)
    fields=('recording_sha256','lyrics_sha256','language')
    if any(a['provenance'][k]!=b['provenance'][k] for k in fields):raise ValueError('different recording, source or language')
    if (a['provenance']['policy_sha256'],b['provenance']['policy_sha256'])!=(sha('protocol.json'),sha('verifier-protocol.json')):
        raise ValueError('expected A and B2 input receipts')
    lines=[];rows=[]
    for lx,rx in zip(a['lines'],b['lines'],strict=True):
        if lx['text']!=rx['text']:raise ValueError('line identity')
        lines.append(lx['text'])
        for x,y in zip(lx['words'],rx['words'],strict=True):
            if x['text']!=y['text']:raise ValueError('word identity')
            rows.append(decision(x['observation'],y['observation'],mode))
    provenance={k:a['provenance'][k] for k in fields}
    provenance.update(method=mode,tags=a['provenance'].get('tags',{}),policy_sha256=sha('corroboration-design.json'),
        code=sha(__file__),sources=[sha(p/'complete.json') for p in (left,right)])
    dest=Path('private/corroborated');dest.mkdir(exist_ok=True)
    key=hashlib.sha256(json.dumps(provenance,sort_keys=True).encode()).hexdigest()
    target=dest/key;import fcntl
    with (dest/(key+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if target.exists():
            d=json.loads((target/'complete.json').read_text())
            if d['key']!=key or any(sha(target/p)!=h for p,h in d['files'].items()):raise ValueError('invalid immutable combined draft')
        else:
            with tempfile.TemporaryDirectory(dir=dest) as t:
                stage=Path(t)/'draft';export(stage,lines,rows,provenance)
                atomic(stage/'complete.json',dict(key=key,files={p.name:sha(p) for p in stage.iterdir()}))
                stage.rename(target)
                fd=os.open(dest,os.O_DIRECTORY|os.O_RDONLY)
                try:os.fsync(fd)
                finally:os.close(fd)
    return target
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('support',type=Path);ap.add_argument('teacher',type=Path)
    ap.add_argument('--mode',choices=['lexical_pair','supported_pair'],default='lexical_pair');arg=ap.parse_args()
    print(draft(arg.support,arg.teacher,arg.mode).resolve())
