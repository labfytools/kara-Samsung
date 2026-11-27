"""Singing CTC with an explicit cost for blank frames *inside* a word."""
import json,sys,time
from pathlib import Path
import numpy as np
from common import atomic
from multilingual import ROOT,HOP,phonemizer,verify
from trials import controls

def boundaries(lp,groups,sep,cost):
    tokens=[];split=[];ranges=[]
    for ph in groups:
        if not ph:ranges.append(None);continue
        if tokens: tokens.append(sep);split.append(True)
        ranges.append((len(tokens),ph))
        for j,(_,v) in enumerate(ph):
            tokens.append(v);split.append(j==len(ph)-1)
    if not tokens:return [None]*len(groups)
    blank=71
    labels=np.full(2*len(tokens)+1,blank)
    labels[1::2]=tokens
    n,m=len(lp),len(labels)
    if n*m>100000000:raise ValueError('grid bound')
    penalty=np.zeros(m,dtype='f')
    # Penalize a sustained blank only between two phones of the same
    # orthographic word. A word boundary or instrumental gap is unbounded.
    penalty[2::2]=np.where(split,0.,-cost)
    back=np.zeros((n,m),dtype=np.uint8)
    score=np.full(m,-np.inf,dtype=np.float32);score[0]=0.
    jump=(labels[2:]!=blank)&(labels[2:]!=labels[:-2])
    for i,row in enumerate(lp):
        best=score+penalty
        step=score[:-1]>best[1:]
        best[1:]=np.maximum(best[1:],score[:-1])
        back[i,1:]=step
        advance=jump&(score[:-2]>best[2:])
        best[2:][advance]=score[:-2][advance]
        back[i,2:][advance]=2
        score=best+row[labels]
    st=m-(2 if score[-2]>score[-1] else 1)
    if not np.isfinite(score[st]):raise ValueError('unreachable')
    spans=[[] for _ in tokens]
    for i in range(n-1,-1,-1):
        if st%2:spans[st//2].append(i)
        st-=int(back[i,st])
    assert st==0
    peak=lp.max(axis=1);rows=[]
    for item in ranges:
        if item is None:rows.append(None);continue
        a,ph=item
        evidence=[];quality=[]
        for j,(sym,v) in enumerate(ph,a):
            ix=spans[j]
            quality.append(float(np.max(lp[ix,v]-peak[ix])))
            evidence.append([sym,HOP*ix[-1]])
        j=a+len(ph)-1;end=(spans[j][0]+1)*HOP
        rows.append(dict(start=evidence[0][1],end=end,phones=evidence,margin=float(np.mean(quality)),
            min_margin=min(quality),separator_start=(spans[j+1][-1]*HOP if j+1<len(tokens) else None)))
    return rows

def experiment(name,lang,costs,clean=False):
    verify();sys.path.insert(0,str(ROOT.resolve()))
    from utils import phone2int
    phone=phonemizer(lang)
    lp=np.load(Path('private/huang-cache')/(name+'-umx.npy'))
    lines=[l.split() for l in (Path('private/inputs')/name/'lyrics.txt').read_text().splitlines() if l.strip()]
    for cost in costs:
        d=Path('private/duration')/name/str(cost);d.mkdir(parents=True,exist_ok=True)
        for case,w,ids in controls(lines):
            if clean and case!='clean':continue
            tic=time.monotonic()
            rows=boundaries(lp,[phone(x) for x in w],phone2int[' '],cost)
            atomic(d/(case+'.json'),dict(words=w,index=ids,rows=rows,decode_s=time.monotonic()-tic))
if __name__=='__main__':experiment(sys.argv[1],sys.argv[2],[float(x) for x in sys.argv[3].split(',')],len(sys.argv)>4)
