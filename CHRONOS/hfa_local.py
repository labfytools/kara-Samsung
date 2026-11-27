"""Automatically delimit lines before running the two English singing-head decoders."""
import hashlib,json,math,sys
from pathlib import Path
import numpy as np
from common import atomic,sha
from hfa_study import FOLDER,inputs,paths,phone_groups
from verifier_study import corrected
from score import metrics
from preliminary import gold
from evidence import write_table

def local(name,control='clean'):
    audio,text=inputs(name);directory=FOLDER/name;lf=directory/'logits.npy'
    receipt=json.loads((directory/'features.json').read_text())
    if receipt['key'][0]!=sha(audio) or receipt['key'][-1]!=sha(lf):raise ValueError('emission identity')
    src=Path('private/multilingual')/(name+'-umx')/(control+'.json');c=json.loads(src.read_text())
    if c['text_sha']!=sha(text) or c['audio_sha']!=sha(audio):raise ValueError('Huang anchor identity')
    base=[corrected(r) for r in c['rows']]
    original=[l.split() for l in text.read_text().splitlines()]
    from evaluate import line_shape
    lengths=[len(l) for l in line_shape(original,c['words'],c['index'])]
    allphones=phone_groups(name,text,units=c['words'])
    spans=[];start=0
    for size in lengths:
        valid=[r for r in base[start:start+size] if r]
        spans.append((valid[0]['start'],valid[-1]['end']) if valid else None)
        start+=size
    if start!=len(base):raise ValueError('input line shape')
    y=np.load(lf,allow_pickle=False);p=0
    outputs={'CTC':[None]*len(base),'frame_edge':[None]*len(base)};windows=0
    sys.path.insert(0,str(Path('private/hfa-upstream').resolve()))
    for i,(span,size) in enumerate(zip(spans,lengths,strict=True)):
        group=allphones[p:p+size]
        if span and any(q and all(ph in receipt['vocab'] for ph in q) for q in group):
            left=span[0]-.75;right=span[1]+.75
            if i and spans[i-1]:left=max(left,(spans[i-1][1]+span[0])/2)
            if i+1<len(spans) and spans[i+1]:right=min(right,(span[1]+spans[i+1][0])/2)
            # Half-open frame bounds use the same rounded boundary on both
            # sides; quantization cannot introduce a new overlap.
            lo=max(0,round(left*100));hi=min(y.shape[1],round(right*100))
            if hi-lo>=2*sum(map(len,group))+2:
                tiers,_=paths(y[:,lo:hi],receipt['vocab'],group)
                for k,rows in tiers.items():
                    outputs[k][p:p+size]=[dict(r,start=r['start']+lo*.01,end=r['end']+lo*.01,
                       phones=[[s,t+lo*.01] for s,t in r['phones']]) if r else None for r in rows]
                windows+=1
        p+=size
    target=directory/('local-'+control+'.json')
    atomic(target,dict(tiers=outputs,windows=windows,design=sha('hfa-local-design.json'),anchor_sha=sha(src),acoustic_sha=sha(lf)))
    truth,lines=gold(name)
    return [dict(case=name,control=control,method=k,automatic_windows=windows,**metrics(rr,c['index'],truth,lines)) for k,rr in {**outputs,'huang':base}.items()]
def measure(n):
    out=[]
    for control in ('clean','homophone','repeat','omit'):out.extend(local(n,control))
    write_table('hfa-local-'+n,out)
def freeze():
    names=('embers','hila');data={}
    for n in names:data[n]={r['method']:r for r in json.loads(Path('results/hfa-local-'+n+'.json').read_text()) if r['control']=='clean'}
    eligible=[k for k in ('CTC','frame_edge') if all(data[n][k]['at300']>=data[n]['huang']['at300'] for n in names)
              and any(data[n][k]['at300']>data[n]['huang']['at300'] for n in names)]
    atomic(Path('results/hfa-local-selection.json'),dict(eligible=eligible,design=sha('hfa-local-design.json'),implementation=sha(__file__)))
if __name__=='__main__':
    if sys.argv[1]=='fit':freeze()
    else:measure(sys.argv[1])
