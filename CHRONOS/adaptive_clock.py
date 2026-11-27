"""Choose the speech or singing clock from local acoustic evidence, within time order."""
import math
from verifier_study import corrected

def route(lengths,singing,speech,threshold):
    if sum(lengths)!=len(speech) or len(singing)!=len(speech):raise ValueError('unaligned word identities')
    spans=[[corrected(r) for r in singing],speech]
    states=[(0.,[],0.),(0.,[],0.)]
    begin=0
    for size in lengths:
        end=begin+size
        support=[math.exp(m) for r in speech[begin:end] if r for m in r['phone_margins']]
        quality=sum(support)/len(support) if support else 0.
        options=[]
        for mode,tier in enumerate(spans):
            seen=[r for r in tier[begin:end] if r]
            gap_count=size-len(seen)
            # Per-word weighting keeps one short interjection from taking a
            # long verse onto another clock. A switch cannot cross the last
            # interval actually taken on the preceding path.
            advantage=size*(quality-threshold) if mode else 0.
            valid=[]
            for i,(value,path,last) in enumerate(states):
                if not math.isfinite(value) or (seen and seen[0]['start']+1e-8<last):continue
                score=value+advantage-gap_count-(.30 if begin and i!=mode else 0.)
                valid.append((score,path+[mode],seen[-1]['end'] if seen else last))
            options.append(max(valid,key=lambda r:r[0]) if valid else (-math.inf,[],0))
        states=options;begin=end
    best=max(states,key=lambda r:r[0])
    if len(best[1])!=len(lengths):raise ValueError('incompatible clock paths')
    modes=[mode for mode,size in zip(best[1],lengths) for _ in range(size)]
    return [dict(spans[m][i],clock='speech' if m else 'singing') if spans[m][i] else None for i,m in enumerate(modes)]
