"""Partial ordered phrase retrieval over saved acoustic candidate intervals."""
from bisect import bisect_right,bisect_left
import json,sys
from pathlib import Path
import numpy as np
from common import atomic

def chain(rows,threshold):
    # A line may be skipped. Defer all updates until its candidates have
    # been queried, so a line cannot be matched to itself more than once.
    ends=sorted({b for row in rows for a,b,s in row})
    tree=[(0.,-1)]*(len(ends)+1);nodes=[]
    for i,row in enumerate(rows):
        if not row:continue
        vals=np.array([v[2] for v in row])
        med=float(np.median(vals));scale=max(.1,float(np.median(abs(vals-med)))*1.4826)
        updates=[]
        for a,b,s in row:
            weight=(s-med)/scale-threshold
            if weight<=0:continue
            j=bisect_right(ends,a);best=(0.,-1)
            while j:
                best=max(best,tree[j]);j-=j&-j
            idx=len(nodes);nodes.append((best[1],i,a,b))
            updates.append((bisect_left(ends,b)+1,(best[0]+weight,idx)))
        for j,value in updates:
            while j<len(tree):
                tree[j]=max(tree[j],value);j+=j&-j
    out=[None]*len(rows)
    idx=max(tree)[1]
    while idx>=0:
        idx,i,a,b=nodes[idx]
        out[i]=(a,b)
    return out
if __name__=='__main__':
    import csv
    p=next((Path.home()/'.local/state/kara').glob('tifa-phrase*/phrase-candidates.json'))
    rows=json.loads(p.read_text())['lines']
    truth=[float(r['start_time']) for r in csv.DictReader(open('../../kara-Samsung/.runtime/omega-ii/ctc-heldout/en-embers/lines.csv'))]
    report={}
    for cutoff in [0,1,2,3]:
        result=chain(rows,cutoff)
        report[cutoff]=dict(total=len(rows),retrieved=sum(v is not None for v in result),line500=sum(v is not None and abs(t-v[0])<=.5 for v,t in zip(result,truth)),path=result)
    atomic(Path('results/retrieval.json'),report)
    print([(k,v['retrieved'],v['line500']) for k,v in report.items()])
