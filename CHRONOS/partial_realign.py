"""Test a weakly supported run as untranscribed audio, preserving its text as null."""
import json,sys
from pathlib import Path
import numpy as np
from common import atomic
from multilingual import verify,ROOT,phonemizer,HOP
from _kara_ctc import viterbi
from score import metrics
from preliminary import gold

def realign(lp,ws,phones,mask,blank,space):
    labels=[];groups=[];in_gap=False
    # A run of unknown words gets one acoustic garbage state. Its winning
    # label is never interpreted as a recognized word or timestamp.
    for w,masked in zip(ws,mask):
        ph=phones(w)
        if masked or not ph:
            if not in_gap:labels.append(lp.shape[1])
            groups.append(None);in_gap=True;continue
        if labels and not in_gap:labels.append(space)
        groups.append((len(labels),len(ph)));labels.extend(i for s,i in ph);in_gap=False
    noisy=np.maximum(lp[:,blank],lp[:,:69].max(axis=1)-1.5)
    grid=np.column_stack((lp,noisy))
    spans=viterbi(grid,labels,blank)
    return [dict(start=spans[a][-1]*HOP,end=(spans[a+k-1][0]+1)*HOP) if g else None
            for g in groups for a,k in ([g] if g else [(0,0)])]

def run(name,lang):
    verify();sys.path.insert(0,str(ROOT.resolve()))
    from utils import phone2int
    ph=phonemizer(lang)
    truth,lines=gold(name)
    folder=Path('private/multilingual')/(name+'-umx')
    lp=np.load(Path('private/huang-cache')/(name+'-umx.npy'))
    teacher=json.loads(Path('private/teacher',name+'-heart','full.json').read_text())['rows']
    out=[]
    for case,checks in teacher.items():
        d=json.loads((folder/(case+'.json')).read_text());ids=d['index'];ws=d['words'];rows=d['rows']
        for limit,mar in [(-10,-3),(-7,-2)]:
            mask=[r is None or (p and p['logp']<limit and p['information']<0 and r['margin']<mar) for p,r in zip(checks,rows)]
            proposals=realign(lp,ws,ph,mask,71,phone2int[' '])
            for mode,rr in [('original',rows),('without_realign',[None if b else r for r,b in zip(rows,mask)]),('realign',proposals)]:
                neighbor=set()
                for i,v in enumerate(ids):
                    if v is None:neighbor.update(j for j in ids[max(0,i-1):i+2] if j is not None)
                m=metrics(rr,ids,truth,lines)
                hit=sum(v is not None and abs(v['start']-truth[j][0])<=.3 for v,j in zip(rr,ids) if j in neighbor)
                out.append(dict(case=name,control=case,mode=mode,limit=limit,margin=mar,neighbor_total=len(neighbor),neighbor_at300=hit,**m))
    atomic(Path('results')/('partial-'+name+'.json'),out)
if __name__=='__main__':run(*sys.argv[1:])
