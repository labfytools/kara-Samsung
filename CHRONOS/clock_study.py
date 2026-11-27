"""Select on four declared recordings and score the unchanged clock on six new artists."""
import json,sys
from pathlib import Path
from common import atomic,sha
from adaptive_clock import route
from verifier_study import corrected
from score import metrics
from preliminary import gold
from evidence import write_table

def load(n):
    input_path=Path('private/inputs')/n/'lyrics.txt'
    d=json.loads((Path('private/multilingual')/(n+'-demucs')/'clean.json').read_text())
    speech=json.loads((Path('private/speech-clock')/(n+'-demucs.json')).read_text())
    if sha(input_path)!=d['text_sha'] or sha(input_path)!=speech['key'][1]:raise ValueError('clock input mismatch')
    return [len(l.split()) for l in input_path.read_text().splitlines()],d['rows'],speech['rows']

def score(n,tiers,truth):
    return [dict(case=n,method=method,**metrics(rows,list(range(len(rows))),*truth),
                 speech_words=sum(bool(v and v.get('clock')=='speech') for v in rows) if method=='adaptive' else None) for method,rows in tiers.items()]

def freeze():
    design=json.loads(Path('clock-design.json').read_text());names=design['fit']+design['tune'];full={}
    for n in names:
        lengths,singing,speech=load(n);truth=gold(n);idx=list(range(len(singing)))
        full[n]=dict(singing=metrics([corrected(r) for r in singing],idx,*truth),speech=metrics(speech,idx,*truth))
        for t in design['thresholds']:
            rows=route(lengths,singing,speech,t);full[n][str(t)]=metrics(rows,idx,*truth)
    ok=[t for t in design['thresholds'] if all(full[n][str(t)]['at300']>=full[n]['speech']['at300'] for n in ('crowd','seculaire'))
        and all(full[n][str(t)]['at300']+1>=full[n]['singing']['at300'] for n in ('embers','hila'))]
    def rank(t):
        return sum(full[n][str(t)]['at300'] for n in ('embers','hila')),sum(full[n][str(t)]['at100'] for n in names)
    choice=max(ok,key=rank) if ok else None
    result=dict(threshold=choice,eligible=len(ok),implementation=sha('adaptive_clock.py'),design=sha('clock-design.json'))
    dest=Path('clock-protocol.json')
    if dest.exists() and json.loads(dest.read_text())!=result:raise ValueError('frozen clock changed')
    atomic(dest,result);atomic(Path('results/clock-grid.json'),full);print(result,flush=True)

def test(n):
    p=json.loads(Path('clock-protocol.json').read_text());lengths,singing,speech=load(n)
    tiers=dict(singing=[corrected(r) for r in singing],speech=speech)
    if p['threshold'] is not None:tiers['adaptive']=route(lengths,singing,speech,p['threshold'])
    path=Path('private/clock-decisions');path.mkdir(exist_ok=True)
    atomic(path/(n+'.json'),dict(protocol=sha('clock-protocol.json'),tiers=tiers))
    write_table('clock-'+n,score(n,tiers,gold(n)))
if __name__=='__main__':
    if sys.argv[1]=='fit':freeze()
    else:
        for n in sys.argv[1:]:test(n)
