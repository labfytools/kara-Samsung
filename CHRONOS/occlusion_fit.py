"""Compare the registered local masking test with the frozen audio/silence verifier."""
import json,sys
from pathlib import Path
from common import atomic,sha
from verifier_study import inputs,corrected
from score import metrics
from preliminary import gold

def load(n):
    return inputs(n),json.loads(Path('private/occlusion',n,'full.json').read_text())['rows'],gold(n)
def evaluate(name,loaded,logp,specificity):
    source,obs,(truth,lines)=loaded;out=[]
    for k,(rows,idx,baseline) in source.items():
        output=[corrected(row) if b and local is not None and b['logp']>=logp and b['information']>=-1 and local>=specificity else None
                for row,b,local in zip(rows,baseline,obs[k],strict=True)]
        out.append(dict(case=name,control=k,method='occlusion',**metrics(output,idx,truth,lines)))
    return out
def fit():
    design=json.loads(Path('occlusion-design.json').read_text())
    names=design['fit']+design['tune'];data={n:load(n) for n in names}
    grid=[]
    for lp in design['logp']:
        for t in design['specificity']:
            cases={}
            for n in names:
                rows=evaluate(n,data[n],lp,t);clean=next(r for r in rows if r['control']=='clean')
                cases[n]=dict(clean_at300=clean['at300'],words=clean['total'],fp=sum(r['false_accepted'] for r in rows),
                              negative=sum(r['fake'] for r in rows))
            grid.append(dict(logp=lp,specificity=t,cases=cases))
    def rate(r,n):
        x=r['cases'][n];return x['clean_at300']/x['words']
    def rank(r):return (min(rate(r,n) for n in design['tune']),min(rate(r,n) for n in names),sum(v['clean_at300'] for v in r['cases'].values()))
    eligible=[r for r in grid if all(20*v['fp']<=v['negative'] for v in r['cases'].values())]
    best=max(eligible,key=rank) if eligible else None
    reference=json.loads(Path('verifier-protocol.json').read_text())['choice']
    gain=rank(best)[0]-min(rate(reference,n) for n in design['tune']) if best and reference else None
    selected=dict(design=sha('occlusion-design.json'),best=best,gain=gain,promoted=gain is not None and gain>=.05)
    atomic(Path('results/occlusion-grid.json'),grid)
    atomic(Path('results/occlusion-selection.json'),selected)
    print(json.dumps(selected),flush=True)
if __name__=='__main__':fit()
