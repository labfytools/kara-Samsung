"""Refine a singing model proposal locally with an independently trained speech model."""
import json,sys,time
from pathlib import Path
import numpy as np
from _kara_ctc import viterbi
from common import atomic

def refine(lp,coarse,vocab):
    rows=[]
    for i,r in enumerate(coarse):
        if r is None:rows.append(None);continue
        ph=r['phones']; tokens=[vocab.get(p) for p,_ in ph]
        # Neighbouring word midpoints bound the search. They are observations
        # from the first acoustic model, with no access to manual intervals.
        a=max(0.,r['start']-.36)
        b=min(len(lp)*.02,r['end']+.36)
        if i and coarse[i-1]:
            a=max(a,(coarse[i-1]['start']+coarse[i-1]['end'])/2)
        if i+1<len(coarse) and coarse[i+1]:
            b=min(b,(coarse[i+1]['start']+coarse[i+1]['end'])/2)
        lo=max(0,int(a/.02));hi=min(len(lp),int(np.ceil(b/.02)))
        result=dict(r,refined=False,speech_margin=None)
        if None not in tokens and hi-lo>=2*len(tokens)+1:
            fragment=lp[lo:hi]
            spans=viterbi(fragment,tokens,vocab['<pad>'])
            best=fragment.max(1)
            margins=[float(np.max(fragment[s,t]-best[s])) for s,t in zip(spans,tokens)]
            eff=float(np.mean(margins))
            # Melodic sustain can last seconds. The first detected phone is
            # eligible only if the independent model supports that very phone.
            t=(lo+spans[0][-1])*.02+.0025
            result['speech_margin']=eff
            if margins[0]>=-2 and eff>=-2.5 and t<r['end'] and abs(t-r['start'])<=.25:
                result.update(start=t,refined=True)
                # The original phone tier belongs to the coarse model.
                result['phones']=[[p,(lo+s[-1])*.02+.0025] for (p,_),s in zip(ph,spans)]
                result['end']=(lo+spans[-1][0]+1)*.02+.0025
        rows.append(result)
    # Mixed-source overlaps invalidate the proposed refinement locally.
    for i in range(1,len(rows)):
        if rows[i] and rows[i-1] and rows[i]['start']<rows[i-1]['end']:
            rows[i]=dict(coarse[i],refined=False,speech_margin=rows[i]['speech_margin'])
            rows[i-1]=dict(coarse[i-1],refined=False,speech_margin=rows[i-1]['speech_margin'])
    # Reversion can create a conflict with the preceding item. At any
    # remaining conflict fall back to the original monotone proposal set.
    kept=[v for v in rows if v]
    if any(b['start']<a['end']-1e-8 for a,b in zip(kept,kept[1:])):
        rows=[dict(r,refined=False,speech_margin=v['speech_margin']) if r else None for r,v in zip(coarse,rows)]
    return rows
def experiment(name):
    lp=np.load(Path('private/phone-cache')/(name+'.npy'))
    vocab=json.loads((Path.home()/'.local/share/kara/models/wav2vec2-phoneme-int8/vocab.json').read_text())
    d=Path('private/refined')/name;d.mkdir(parents=True,exist_ok=True)
    for f in (Path('private/multilingual')/(name+'-umx')).glob('*.json'):
        data=json.loads(f.read_text());t=time.monotonic()
        data['rows']=refine(lp,data['rows'],vocab)
        data['refine_s']=time.monotonic()-t
        atomic(d/f.name,data)
if __name__=='__main__':
    for n in sys.argv[1:]:experiment(n)
