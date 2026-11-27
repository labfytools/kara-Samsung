"""Select only on designated development/tuning artists, then score the frozen verifier."""
import csv,json,math,sys
from pathlib import Path
from common import atomic,sha
from policy import HOP
from preliminary import gold
from score import metrics

def corrected(row):
    if row is None:return None
    r=dict(row,start=max(0,row['start']-HOP),end=max(0,row['end']-HOP),phones=[[p,max(0,t-HOP)] for p,t in row['phones']])
    return r if r['end']>r['start'] else None

def decisions(rows,checks,logp,information):
    return [corrected(row) if p and p['logp']>=logp and p['information']>=information else None for row,p in zip(rows,checks,strict=True)]

def inputs(name):
    receipt=json.loads(Path('private/teacher',name+'-heart','full.json').read_text());score=receipt['rows']
    source=Path('private/multilingual')/(name+'-umx')
    stem=json.loads((Path('private/umx')/name/'stem.json').read_text())['identity']
    if stem[-1]!=receipt['key'][0] or [sha(source/(k+'.json')) for k in sorted(score)]!=receipt['key'][5:]:
        raise ValueError('verifier recording or text variant changed')
    data={}
    for key,v in score.items():
        d=json.loads(Path('private/multilingual',name+'-umx',key+'.json').read_text())
        data[key]=(d['rows'],d['index'],v)
    return data

def fit():
    design=json.loads(Path('verifier-design.json').read_text())
    cases=design['fit']+design['tune']
    payload={name:inputs(name) for name in cases};truth={name:gold(name) for name in cases};grid=[]
    for t in design['threshold_grid']['logp']:
        for delta in design['threshold_grid']['information']:
            results={}
            for name,controls in payload.items():
                false=total=0;clean=None
                for key,(r,ids,checks) in controls.items():
                    selected=decisions(r,checks,t,delta)
                    if key=='clean':
                        clean=metrics(selected,ids,*truth[name])
                    false+=sum(row is not None and i is None for row,i in zip(selected,ids))
                    total+=ids.count(None)
                results[name]=dict(clean_at300=clean['at300'],words=clean['total'],fp=false,negative=total)
            grid.append(dict(logp=t,information=delta,cases=results))
    def rank(row):
        rr=row['cases']
        ratio=lambda n:rr[n]['clean_at300']/rr[n]['words']
        return (min(map(ratio,design['tune'])),min(map(ratio,cases)),sum(r['clean_at300'] for r in rr.values()),-sum(r['fp'] for r in rr.values()))
    eligible=[v for v in grid if all(20*r['fp']<=r['negative'] for r in v['cases'].values())]
    best=max(eligible,key=rank) if eligible else None
    dest=Path('verifier-protocol.json')
    record=dict(design=sha('verifier-design.json'),choice=best,accepted_settings=len(eligible),source=sha('teacher.py'))
    if dest.exists() and json.loads(dest.read_text())!=record:raise ValueError('frozen verifier differs')
    atomic(Path('results/verifier-grid.json'),grid);atomic(dest,record)
    print(record,flush=True)

def final(name):
    p=json.loads(Path('verifier-protocol.json').read_text())
    if not p['choice']:return
    choice=p['choice'];data=inputs(name)
    # Serialize predictions and abstentions before consulting final timestamps.
    selected={}
    d=Path('private/verifier')/name;d.mkdir(parents=True,exist_ok=True)
    for k,(r,idx,checks) in data.items():
        selected[k]=decisions(r,checks,choice['logp'],choice['information'])
        atomic(d/(k+'.json'),dict(rows=selected[k],index=idx,policy=sha('verifier-protocol.json')))
    truth,lines=gold(name);out=[]
    for k,(r,idx,checks) in data.items():
        neighbor=set()
        mapped={i for i in idx if i is not None}
        for j,i in enumerate(idx):
            if i is None:neighbor.update(v for v in idx[max(0,j-1):j+2] if v is not None)
        for i in set(range(len(truth)))-mapped:neighbor.update({i-1,i+1}&mapped)
        for method,rows in [('teacher',selected[k]),('forced',[corrected(v) for v in r])]:
            scored=metrics(rows,idx,truth,lines)
            out.append(dict(case=name,control=k,method=method,**scored,
                neighbor_total=sum(math.isfinite(truth[i][0]) for i in neighbor),
                neighbor_at300=sum(v is not None and abs(v['start']-truth[i][0])<=.3 for v,i in zip(rows,idx) if i in neighbor)))
    folder=Path('results/verifier');folder.mkdir(exist_ok=True)
    atomic(folder/(name+'.json'),out)
    tmp=folder/(name+'.tmp')
    with tmp.open('w') as f:
        w=csv.DictWriter(f,fieldnames=out[0],lineterminator='\n');w.writeheader();w.writerows(out)
    tmp.replace(folder/(name+'.csv'))
if __name__=='__main__':
    if sys.argv[1]=='fit':fit()
    else:
        for name in sys.argv[1:]:final(name)
