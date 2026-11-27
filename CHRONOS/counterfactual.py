"""Contrast expected phones against unrestricted phones on the very same frames."""
import numpy as np

def path_value(lp,tokens,blank):
    # Local endpoints surrounding the word can be blank or spaces. Use
    # float64 so a small lexical margin survives a long silence prefix.
    t=np.asarray(tokens)
    labels=np.full(2*len(t)+1,blank)
    labels[1::2]=t
    jump=(labels[2:]!=blank)&(labels[2:]!=labels[:-2])
    prev=np.full(len(labels),-np.inf);prev[0]=0
    for frame in lp:
        now=prev.copy()
        now[1:]=np.maximum(now[1:],prev[:-1])
        now[2:]=np.maximum(now[2:],np.where(jump,prev[:-2],-np.inf))
        prev=now+frame[labels]
    return max(prev[-1],prev[-2])

def scores(lp,rows,inventory,hop):
    scored=[]
    for r in rows:
        if not r:scored.append(None);continue
        a=max(0,round(r['start']/hop)-2);b=min(len(lp),round(r['end']/hop)+2)
        ids=[inventory.get(p,70) for p,t in r['phones']]
        if b-a>110 or not ids or len(ids)>32:scored.append(None);continue
        local=lp[a:b].copy()
        local[:,71]=np.maximum(local[:,71],local[:,69])
        # Add a wildcard head per phone position. Its best competing label
        # must differ from that expected phone; blank and space are excluded.
        peaks=np.argsort(local[:,:69],axis=1)[:,-2:]
        competitor=np.stack([np.where(peaks[:,1]!=v,local[np.arange(len(local)),peaks[:,1]],local[np.arange(len(local)),peaks[:,0]]) for v in ids],axis=1)
        both=np.concatenate([local,competitor],axis=1)
        expected=path_value(both,ids,71)
        unrestricted=path_value(both,list(range(72,72+len(ids))),71)
        null=local[:,71].sum(dtype=np.float64)
        # Margin vs a complete alternate pronunciation and vs no word.
        scored.append(dict(impostor=float((expected-unrestricted)/len(ids)),
                           silence=float((expected-null)/len(ids))))
    return scored
