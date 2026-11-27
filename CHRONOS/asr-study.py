"""Separate transcription errors from the repeat ambiguity and acoustic clock error."""
import csv,json,math,sys
from pathlib import Path
from statistics import median
import numpy as np
from common import atomic
from lexical import observed,support
from _kara_words import words
from _kara_reference import align_words
from preliminary import gold

def edit_counts(a,b):
    # Select the diagonal on a tied edit cost, then deletion, then insertion.
    # Equal-cost paths may distribute S/I/D differently; total WER is invariant.
    prior=[(j,0,j,0) for j in range(len(b)+1)]
    for i,x in enumerate(a,1):
        row=[(i,0,0,i)]
        for j,y in enumerate(b,1):
            d,s,ins,dele=prior[j-1];c=int(x!=y);diag=(d+c,s+c,ins,dele)
            d,s,ins,dele=prior[j];delete=(d+1,s,ins,dele+1)
            d,s,ins,dele=row[-1];insert=(d+1,s,ins+1,dele)
            row.append(min((diag,delete,insert),key=lambda opt:opt[0]))
        prior=row
    return prior[-1]

def time_match(reference,est,heard,radius):
    # Candidate time is an acoustic proposal. A chronological weighted LCS
    # assigns each independent observation at most once, including repetitions.
    ref=[(token,i) for i,w in enumerate(reference) for token in words(w)]
    found=[(token,t,c) for w,t,c in heard for token in words(w) if c>=.25]
    n,m=len(ref),len(found)
    if n*m>4000000:raise ValueError('matching budget')
    back=np.zeros((n+1,m+1),dtype=np.uint8)
    prev=np.zeros(m+1)
    for i,(w,k) in enumerate(ref,1):
        score=np.full(m+1,-np.inf)
        if est[k]:
            for j,(h,t,c) in enumerate(found,1):
                dt=abs(t-est[k]['start'])
                if w==h and dt<radius:score[j]=prev[j-1]+1-.45*(dt/radius)**2
        best=np.maximum(prev,score);row=np.maximum.accumulate(best)
        back[i,1:]=np.where(row[1:]==prev[1:],0,np.where(row[1:]==score[1:],2,1))
        prev=row
    flags=[True]*len(reference);matched=set();i=n;j=m
    while i and j:
        v=back[i,j]
        if v==2:matched.add(i-1);i-=1;j-=1
        elif v==1:j-=1
        else:i-=1
    for i,(_,k) in enumerate(ref):
        if i not in matched:flags[k]=False
    return [v and bool(words(w)) for w,v in zip(reference,flags)]

def study(name):
    d=json.load(open(f'private/multilingual/{name}-umx/clean.json'))
    ref=[t for w in d['words'] for t in words(w)]
    out=[];soft=[]
    for engine in ['turbo','heart','v2','parakeet','mix-turbo','mix-heart','demucs-turbo','demucs-heart']:
        rec=Path('private/asr')/(('embers-vocals' if (name,engine)==('embers','heart') else name)+'-'+engine+'.json')
        if not rec.exists():continue
        h=json.loads(rec.read_text())
        if not h.get('complete'):continue
        heard=h['heard'] if 'heard' in h else observed(h)
        hyp=[w for r in h['raw'] for w in words(r['text'])]
        es,sub,ins,dele=edit_counts(ref,hyp)
        out.append(dict(case=name,engine=engine,reference_tokens=len(ref),hypothesis_tokens=len(hyp),
            edits=es,substitutions=sub,insertions=ins,deletions=dele,wer=round(es/len(ref),5),timed_observations=len(heard),seconds=round(h['elapsed'],3),
            backend=h.get('backend') or h.get('identity',{}).get('backend_observed')))
        for f in sorted((Path('private/multilingual')/(name+'-umx')).glob('*.json')):
            c=json.loads(f.read_text());rows=c['rows'];ids=c['index']
            for method,flag in [('text_lcs',support(c['words'],rows,heard)),('clock_lcs',time_match(c['words'],rows,heard,.90))]:
                from score import metrics
                truth,lines=gold(name)
                soft.append(dict(case=name,engine=engine,control=f.stem,mode=method,**metrics([r if ok else None for r,ok in zip(rows,flag)],ids,truth,lines)))
    atomic(Path('results')/('recognition-'+name+'.json'),dict(wer=out,support=soft))
    print(name,[(r['engine'],r['edits'],r['reference_tokens']) for r in out],flush=True)
if __name__=='__main__':
    for n in sys.argv[1:]:study(n)
