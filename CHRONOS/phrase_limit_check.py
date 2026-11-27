"""Compare the free-start bounded trellis to exact end-specific recomputation."""
import ctypes
import json
import sys
from pathlib import Path

import numpy as np
from common import atomic, sha


def kernel():
    fn=ctypes.CDLL(str(Path('private/phrase_search.so').resolve())).phrase_search
    floats=np.ctypeslib.ndpointer(dtype=np.float32,flags='C_CONTIGUOUS')
    ints=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS')
    fn.argtypes=[floats,ctypes.c_int32,ctypes.c_int32,ints,ctypes.c_int32,ctypes.c_int32,floats,ints]
    fn.restype=ctypes.c_int
    def evaluate(grid,labels,limit,origins=False):
        scores=np.empty(len(grid),dtype=np.float32);starts=np.empty(len(grid),dtype=np.int32)
        if fn(grid,len(grid),grid.shape[1],labels,len(labels),limit,scores,starts):
            raise ValueError('invalid trellis')
        return (scores,starts) if origins else scores
    return evaluate


def inspect(grid,seq,limit,ends,evaluate):
    approx=evaluate(grid,seq,limit)
    result=[]
    # Each point can depend only on the preceding limit frames. Within this
    # slice no feasible origin expires. Keeping the best origin per state is
    # therefore exact for this terminal frame and the same transition model.
    for t in ends:
        sub=grid[max(0,int(t)-limit+1):int(t)+1]
        value=evaluate(sub,seq,limit)[-1]
        estimated=approx[t]
        if value+1e-4<estimated:raise ValueError('exact score below admissible approximation')
        result.append((float(value-estimated) if np.isfinite(value) and np.isfinite(estimated) else None,
                       bool(np.isfinite(value) and not np.isfinite(estimated))))
    return result


def main(names):
    from multilingual import ROOT, verify, phonemizer
    verify();sys.path.insert(0,str(ROOT.resolve()))
    evaluate=kernel();out=[]
    for name in names:
        file=Path('private/huang-cache',name+'-umx.npy')
        grid=np.load(file,allow_pickle=False);grid=np.ascontiguousarray(grid-grid.max(1,keepdims=True),dtype=np.float32)
        grid[:,71]=np.maximum(grid[:,69],grid[:,71])
        words=Path('private/inputs',name,'lyrics.txt').read_text().splitlines()
        phone=phonemizer('fr-fr' if name=='countryfr' else 'en-us')
        findings=[]
        for line in words:
            seq=[]
            for word in line.split():
                ph=phone(word)
                if ph:
                    if seq:seq.append(69)
                    seq.extend(i for _,i in ph)
            if not seq:continue
            labels=np.array(seq,dtype=np.int32);limit=min(2000,int((8+1.4*len(line.split()))/(768/22050)))
            ends=np.linspace(limit-1,len(grid)-1,32,dtype=int)
            findings.extend(inspect(grid,labels,limit,ends,evaluate))
        diffs=[d for d,_ in findings if d is not None]
        out.append(dict(case=name,lines=len(words),sampled_endpoints=len(findings),both_finite=len(diffs),
                        greater_by_1e_4=sum(d>1e-4 for d in diffs),newly_finite=sum(x for _,x in findings),
                        max_difference=max(diffs),median_difference=float(np.median(diffs)),matrix_sha256=sha(file)))
    atomic(Path('results/phrase-duration-audit.json'),out)


if __name__=='__main__':main(sys.argv[1:])
