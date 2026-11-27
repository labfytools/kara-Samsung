"""Compare a fixed small discriminative model with the audio/silence verifier."""
import json,sys
from pathlib import Path
import numpy as np
from common import atomic,sha
from evidence import write_table
from joint_verifier import features,fit,predict
from verifier_study import inputs,corrected,decisions
from preliminary import gold
from score import metrics

def select(rows,scores,cutoff):
    return [corrected(r) if p is not None and p>=cutoff else None for r,p in zip(rows,scores,strict=True)]

def train(plan):
    groups=[]
    for n in plan['fit']:
        data=inputs(n);neg=[]
        for k,(rows,indices,checks) in data.items():
            x,ok=features(rows,checks)
            if k=='clean':groups.append((x[ok],1))
            else:neg.extend(x[[v and i is None for v,i in zip(ok,indices)]])
        groups.append((np.asarray(neg),0))
    return fit(groups)

def freeze():
    plan=json.loads(Path('joint-design.json').read_text())
    model=train(plan);names=plan['fit']+plan['tune'];grid={t:{} for t in plan['thresholds']}
    for n in names:
        data=inputs(n);truth,lines=gold(n)
        features_by_case={k:predict(rows,checks,model) for k,(rows,_,checks) in data.items()}
        for t in grid:
            fp=neg=0
            for k,(rows,indices,checks) in data.items():
                obs=select(rows,features_by_case[k],t)
                if k=='clean':clean=metrics(obs,indices,truth,lines)
                fp+=sum(i is None and v is not None for i,v in zip(indices,obs));neg+=indices.count(None)
            grid[t][n]=dict(fp=fp,negative=neg,at300=clean['at300'],total=clean['total'])
    def rank(t):
        return (min(grid[t][n]['at300']/grid[t][n]['total'] for n in plan['tune']),
                sum(v['at300'] for v in grid[t].values()),-sum(v['fp'] for v in grid[t].values()))
    eligible=[t for t,d in grid.items() if all(20*r['fp']<=r['negative'] for r in d.values())]
    best=max(eligible,key=rank) if eligible else None
    ref=json.loads(Path('verifier-protocol.json').read_text())['choice']['cases']
    gain=rank(best)[0]-min(ref[n]['clean_at300']/ref[n]['words'] for n in plan['tune']) if best is not None else None
    result=dict(design=sha('joint-design.json'),implementation=sha('joint_verifier.py'),model=model,threshold=best,
                eligible=len(eligible),gain=gain,promoted=gain is not None and gain>=.05)
    path=Path('joint-protocol.json')
    if path.exists() and json.loads(path.read_text())!=result:raise ValueError('frozen protocol changed')
    atomic(path,result);atomic(Path('results/joint-grid.json'),grid)
    print('selection',best,gain,result['promoted'])

def test(n):
    rule=json.loads(Path('joint-protocol.json').read_text())
    ctl=json.loads(Path('verifier-protocol.json').read_text())['choice']
    pred={};folder=Path('private/joint-decisions')/n;folder.mkdir(parents=True,exist_ok=True)
    for k,(rows,idx,checks) in inputs(n).items():
        pred[k]=dict(teacher=decisions(rows,checks,ctl['logp'],ctl['information']),forced=[corrected(r) for r in rows])
        if rule['threshold'] is not None:pred[k]['joint']=select(rows,predict(rows,checks,rule['model']),rule['threshold'])
        atomic(folder/(k+'.json'),dict(index=idx,methods=pred[k],protocol=sha('joint-protocol.json')))
    truth,lines=gold(n);out=[]
    for k,methods in pred.items():
        idx=json.loads((folder/(k+'.json')).read_text())['index']
        for method,rows in methods.items():out.append(dict(case=n,control=k,method=method,**metrics(rows,idx,truth,lines)))
    write_table('joint-'+n,out)
if __name__=='__main__':
    if sys.argv[1]=='fit':freeze()
    else:
        for n in sys.argv[1:]:test(n)
