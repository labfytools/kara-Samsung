"""Frozen proposal selection and lexical evidence policy."""
from math import inf,isfinite
from statistics import mean
from lexical import support
HOP=768/22050

def difficult(rows):
    return sum(r is None or r['margin'] < -3 for r in rows)/max(1,len(rows))>.20

def select(lines,cheap,deep):
    # One acoustic path per line. A two-state DP admits a switch only when
    # the actual observed intervals on both sides preserve ordering.
    if deep is None or not difficult(cheap):return cheap,['umx']*len(cheap)
    paths=[cheap,deep];states=[(0.,[]),(0.,[])];left=0
    for length in map(len,lines):
        right=left+length
        options=[]
        for mode,rows in enumerate(paths):
            block=rows[left:right]
            found=[v for v in block if v]
            quality=mean(sorted(r['margin'] if r else -15 for r in block)[:max(1,(length+2)//3)])
            valid=[]
            for prev,(score,trace) in enumerate(states):
                prior=next((r for r in reversed(paths[prev][:left]) if r),None)
                if left and found and prior and prior['end']>found[0]['start']+1e-7:continue
                valid.append((score+quality-(.3 if left and prev!=mode else 0),trace+[mode]))
            options.append(max(valid,key=lambda a:a[0]) if valid else (-inf,[]))
        states=options;left=right
    _,trace=max(states,key=lambda a:a[0])
    if len(trace)!=len(lines):return cheap,['umx']*len(cheap)
    modes=[m for line,m in zip(lines,trace) for w in line]
    return [paths[m][i] for i,m in enumerate(modes)],['demucs' if m else 'umx' for m in modes]

def decide(lines,cheap,deep,heard,contrasts):
    words=sum(lines,[])
    if len(cheap)!=len(words) or deep is not None and len(deep)!=len(words):raise ValueError('word identity')
    proposal,sources=select(lines,cheap,deep)
    flags=support(words,proposal,heard)
    decisions=[]
    for i,(r,source,flag) in enumerate(zip(proposal,sources,flags)):
        margin=contrasts[source][i] if source in contrasts else None
        if r is None:decisions.append(None);continue
        # The trained frame classifier has delayed emissions on development
        # recordings. One model hop is the fixed correction to the whole tier.
        corrected=dict(r,start=max(0.,r['start']-HOP),end=max(0.,r['end']-HOP),
              phones=[[p,max(0.,t-HOP)] for p,t in r['phones']])
        acoustic=bool(margin and margin['impostor']>=-.5 and r['margin']>=-3)
        corrected.update(source=source,lexical=flag,acoustic=acoustic,
            impostor=None if not margin else margin['impostor'])
        decisions.append(corrected if corrected['end']>corrected['start'] else None)
    return decisions
