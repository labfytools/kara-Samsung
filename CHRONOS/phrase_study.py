"""Evaluate line omission, neighboring word stability, and localization independently."""
import json,math,sys
from pathlib import Path
from common import atomic,sha
from preliminary import gold
from score import metrics
from verifier_study import corrected
from evidence import write_table

def evaluate(n,thresholds,full=False,root='private/phrase-paths'):
    folder=Path(root)/n;truth,lines=gold(n);out=[]
    for file in sorted(folder.glob('*.json')):
        d=json.loads(file.read_text())
        if d['design']!=sha('phrase-design.json'):raise ValueError('phrase policy')
        idx=d['index'];neighbors=set();mapped={i for i in idx if i is not None}
        for j,i in enumerate(idx):
            if i is None:neighbors.update(v for v in idx[max(0,j-1):j+2] if v is not None)
        for i in set(range(len(truth)))-mapped:neighbors.update({i-1,i+1}&mapped)
        variants={str(t):d['variants'][str(t)]['rows'] for t in thresholds}
        if full:
            base=json.loads((Path('private/multilingual')/(n+'-umx')/file.name).read_text())
            variants['forced']=[corrected(r) for r in base['rows']]
        for method,rows in variants.items():
            m=metrics(rows,idx,truth,lines);fake_lines=seen=words=0
            for size in d['lengths']:
                units=idx[words:words+size];block=rows[words:words+size];words+=size
                if file.stem in ('repeat','tail','insert','extra_section') and units and all(i is None for i in units):
                    fake_lines+=1;seen+=int(any(block))
            out.append(dict(case=n,method=method,control=file.stem,**m,artificial_lines=fake_lines,
                artificial_lines_accepted=seen,neighbor_total=sum(math.isfinite(truth[i][0]) for i in neighbors),
                neighbor_at300=sum(v is not None and abs(v['start']-truth[i][0])<=.30 for i,v in zip(idx,rows) if i in neighbors)))
    return out
def fit():
    plan=json.loads(Path('phrase-design.json').read_text());names=plan['fit']+plan['tune'];grid={}
    data={n:evaluate(n,plan['thresholds']) for n in names}
    for t in plan['thresholds']:
        grid[str(t)]={}
        for n in names:
            rows=[r for r in data[n] if r['method']==str(t)];clean=next(r for r in rows if r['control']=='clean')
            grid[str(t)][n]=dict(line500=clean['line500'],lines=clean['lines'],at300=clean['at300'],total=clean['total'],
                                 added=sum(r['artificial_lines'] for r in rows),fp=sum(r['artificial_lines_accepted'] for r in rows))
    eligible=[t for t,s in grid.items() if all(v['added']>0 and 10*v['fp']<=v['added'] for v in s.values())]
    def rank(t):
        return min(grid[t][n]['line500']/grid[t][n]['lines'] for n in plan['tune']),sum(r['at300'] for r in grid[t].values()),-sum(r['fp'] for r in grid[t].values())
    best=max(eligible,key=rank) if eligible else None
    r=dict(threshold=best,eligible=len(eligible),positive=bool(best and rank(best)[0]>0),design=sha('phrase-design.json'),engine=sha('phrase_search.c'))
    dest=Path('phrase-protocol.json')
    if dest.exists() and json.loads(dest.read_text())!=r:raise ValueError('frozen phrase protocol')
    atomic(Path('results/phrase-grid.json'),grid);atomic(dest,r);print(r)
def test(n):
    policy=json.loads(Path('phrase-protocol.json').read_text())
    cuts=list(dict.fromkeys(['-20']+([policy['threshold']] if policy['threshold'] is not None else [])))
    rows=evaluate(n,cuts,True);write_table('phrases-'+n,rows)
if __name__=='__main__':
    if sys.argv[1]=='fit':fit()
    else:
        for n in sys.argv[1:]:test(n)
