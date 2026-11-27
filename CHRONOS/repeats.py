"""Test cross-occurrence alignment using vocal phoneme posteriorgrams."""
import json,sys
from pathlib import Path
import numpy as np
from _kara_ctc import viterbi
from common import atomic
HOP=768/22050

def matches(words):
    found=[]
    for a in range(len(words)):
        for b in range(a+4,len(words)):
            if a and words[a-1]==words[b-1]:continue
            k=0
            while b+k<len(words) and a+k<b and words[a+k]==words[b+k]:k+=1
            if k>=4:found.append((a,b,k))
    return found

def warp(query,target):
    cost=1-query@target.T
    n,m=cost.shape
    if min(n,m)<5:return None
    # A bounded local slope makes a prolonged vowel unable to absorb a
    # whole neighbouring phrase. The target start and end are both free.
    prev=cost[0].copy()
    older=np.full(m,np.inf);back=np.zeros((n,m),dtype='B')
    for i in range(1,n):
        x=np.r_[np.inf,prev[:-1]]
        y=np.r_[np.inf,np.inf,prev[:-2]]+.08
        z=np.r_[np.inf,older[:-1]]+.08+cost[i-1]
        opts=np.stack([x,y,z]);j=opts.argmin(axis=0)
        cur=opts.min(axis=0)+cost[i];back[i]=j
        older,prev=prev,cur
    j=int(prev.argmin())
    if not np.isfinite(prev[j]):return None
    err=float(prev[j]/n)
    path=np.zeros(n,dtype=int);i=n-1
    while i>=0:
        path[i]=j
        if i==0:break
        step=back[i,j]
        if step==2:
            path[i-1]=j;i-=2;j-=1
        else:i-=1;j-=int(step)+1
    return path,err

def attempt(lp,rows,words,inventory):
    f=lp[:,:69].copy()
    f-=f.mean(axis=1,keepdims=True)
    f/=np.maximum(1e-6,np.linalg.norm(f,axis=1,keepdims=True))
    choices={};pairs=matches(words)
    for a,b,n in pairs:
        for src,dst in [(a,b),(b,a)]:
            donor=rows[src:src+n];target=rows[dst:dst+n]
            if not all(donor+target):continue
            offsets=[r['start']-s['start'] for r,s in zip(target,donor)]
            delta=float(np.median(offsets))
            l=max(0,int((donor[0]['start']-.25)/HOP))
            h=min(len(lp),int((donor[-1]['end']+.25)/HOP)+1)
            if not .7<(h-l)*HOP<22:continue
            k=max(0,l+int((delta-5)/HOP));j=min(len(lp),h+int((delta+5)/HOP))
            if j<=k:continue
            obs=warp(f[l:h],f[k:j])
            if obs is None:continue
            path,err=obs
            if err>.14:continue
            for u,(s,t) in enumerate(zip(donor,target)):
                if s['margin']<t['margin']+.5:continue
                first=k+path[np.clip(round(s['start']/HOP)-l,0,len(path)-1)]
                last=k+path[np.clip(round(s['end']/HOP)-l,0,len(path)-1)]
                left=max(0,first-4);right=min(len(lp),last+5)
                phones=[inventory.get(p,70) for p,_ in t['phones']]
                if right-left<2*len(phones)+1:continue
                sub=lp[left:right]
                spans=viterbi(sub,phones,71);best=sub.max(1)
                margins=[float(np.max(sub[ix,v]-best[ix])) for ix,v in zip(spans,phones)]
                new=float(np.mean(margins))
                if new<=t['margin']+.35:continue
                ev=[[p,(left+ix[-1])*HOP] for (p,_),ix in zip(t['phones'],spans)]
                row=dict(t,start=ev[0][1],end=(left+spans[-1][0]+1)*HOP,phones=ev,margin=new)
                index=dst+u
                if index not in choices or new>choices[index]['margin']:choices[index]=row
    out=rows.copy()
    # Require compatibility on the original timeline before replacing a word.
    for i,r in sorted(choices.items(),key=lambda kv:-kv[1]['margin']):
        if (i==0 or out[i-1] is None or out[i-1]['end']<=r['start']) and (i+1==len(out) or out[i+1] is None or out[i+1]['start']>=r['end']):out[i]=r
    return out,len(pairs),sum(a is not b for a,b in zip(rows,out))
if __name__=='__main__':
    import ast
    nodes=ast.parse(Path('private/huang/utils.py').read_text()).body
    phones=next(ast.literal_eval(x.value) for x in nodes if isinstance(x,ast.Assign) and getattr(x.targets[0],'id','')=='phone_dict')
    for name in sys.argv[1:]:
        d=json.load(open(f'private/multilingual/{name}/clean.json'))
        lp=np.load(f'private/huang-cache/{name}.npy')
        rows,pairs,updated=attempt(lp,d['rows'],d['words'],{p:i for i,p in enumerate(phones)})
        out=Path('private/repeats');out.mkdir(exist_ok=True)
        atomic(out/(name+'.json'),dict(rows=rows,index=d['index'],pairs=pairs,updated=updated))
        print(name,pairs,updated)
