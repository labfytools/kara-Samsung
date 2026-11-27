"""Evaluate exact duration-limited free-start CTC without changing the registered fast kernel."""
from pathlib import Path
import sys
import numpy as np
from phrase_limit_check import kernel
from phrases import distinct,run
from common import atomic,sha


def exact(grid,labels,limit,evaluate,block=96):
    # Relax the left boundary for a block. Its winning path is exact for any
    # end at which its origin remains feasible. Only invalid winners need a
    # separate solve on the exact admissible suffix. The edge tie convention
    # is inherited from the same C17 trellis in both computations.
    block=min(block,2001-limit)
    scores=np.empty(len(grid),dtype=np.float32);starts=np.empty(len(grid),dtype=np.int32)
    for lo in range(0,len(grid),block):
        hi=min(lo+block,len(grid));left=max(0,lo-limit+1)
        s,a=evaluate(grid[left:hi],labels,hi-left,True)
        for t in range(lo,hi):
            begin=int(a[t-left])+left
            if begin<t-limit+1 and np.isfinite(s[t-left]):
                base=t-limit+1
                v,ix=evaluate(grid[base:t+1],labels,limit,True)
                scores[t],starts[t]=v[-1],base+ix[-1]
            else:
                scores[t],starts[t]=s[t-left],begin
    return scores,starts


def main(name,lang):
    from phrase_study import evaluate
    from evidence import write_table
    calc=kernel()
    def retrieve(grid,labels,words):
        if not labels:return []
        return distinct(*exact(grid,np.array(labels,dtype=np.int32),min(2000,int((8+1.4*words)/(768/22050))),calc))
    folder='private/exact-phrase-paths'
    selected={'clean','insert','repeat','tail','extra_section'}
    run(name,lang,retrieve,folder,selected)
    rows=[]
    for label,root in [('rapide','private/phrase-paths'),('exact',folder)]:
        for r in evaluate(name,['-20','-7','0'],root=root):
            if r['control'] in selected:rows.append(dict(trellis=label,**r))
    write_table('exact-phrases-'+name,rows)
    atomic(Path(folder,name,'identity'),dict(code=sha(__file__),kernel=sha('phrase_search.c'),selection=sorted(selected)))


if __name__=='__main__':main(*sys.argv[1:])
