"""Fuse acoustic log odds on matched IPA states before selecting a path."""
from pathlib import Path
import sys,time,json
import numpy as np
from _kara_ctc import viterbi
from common import atomic,sha
from trials import controls
from multilingual import HOP,phonemizer,verify,ROOT

def common_grid(sung,spoken,phone_map,inventory,weight):
    # Work on the 20 ms speech grid. Interpolate only acoustic evidence.
    # No interpolation of a lyric time or unsupported phone boundary.
    t=((np.arange(len(spoken))+.125)*.02)/HOP
    i=t.astype(int).clip(0,len(sung)-1);j=(i+1).clip(max=len(sung)-1)
    alpha=(t-i).clip(0,1)[:,None]
    singing=(1-alpha)*sung[i]+alpha*sung[j]
    singing-=singing[:,71,None]
    speech=spoken-spoken[:,0,None]
    columns=[np.zeros(len(t)),(1-weight)*singing[:,inventory[' ']]]
    keys={' ':1}
    for symbol,idx in inventory.items():
        if symbol==' ':continue
        h=singing[:,idx]
        v=phone_map.get(symbol)
        # A missing phone head contributes no independent acoustic evidence.
        value=(1-weight)*h+weight*speech[:,v] if v is not None else h
        keys[symbol]=len(columns);columns.append(value)
    return np.asarray(columns,dtype='f').T.copy(),keys

def locate(grid,keys,words,phone,shift):
    tokens=[];group=[]
    for word in words:
        phones=phone(word)
        if not phones or any(p not in keys for p,_ in phones):
            group.append(None);continue
        if tokens:tokens.append(keys[' '])
        group.append((len(tokens),phones))
        tokens.extend(keys[p] for p,_ in phones)
    if not tokens:return [None]*len(words)
    spans=viterbi(grid,tokens,0)
    best=grid.max(axis=1)
    output=[]
    for item in group:
        if item is None:output.append(None);continue
        base,ph=item;quality=[];evidence=[]
        for k,(sym,_) in enumerate(ph,base):
            ix=spans[k];cls=tokens[k]
            quality.append(float(np.max(grid[ix,cls]-best[ix])))
            evidence.append([sym,max(0.,ix[-1]*.020+.0025-shift)])
        output.append(dict(start=evidence[0][1],end=max(0.,(spans[base+len(ph)-1][0]+1)*.02+.0025-shift),
            margin=float(np.mean(quality)),min_margin=min(quality),phones=evidence))
    return output

def experiment(name,language,weights,shift):
    verify()
    sys.path.insert(0,str(ROOT.resolve()))
    from utils import phone2int
    phone=phonemizer(language)
    text=Path('private/inputs')/name/'lyrics.txt'
    audio=Path('private/umx')/name/'vocals.wav'
    sung=np.load(Path('private/huang-cache')/(name+'-umx.npy'))
    spoken=np.load(Path('private/phone-cache')/(name+'.npy'))
    if abs(len(sung)*HOP-len(spoken)*.020)>.09:raise ValueError('unequal emission clocks')
    vocab=json.loads((Path.home()/'.local/share/kara/models/wav2vec2-phoneme-int8/vocab.json').read_text())
    for weight in weights:
        out=Path('private/fusion')/name/str(weight);out.mkdir(parents=True,exist_ok=True)
        grid,keys=common_grid(sung,spoken,vocab,phone2int,weight)
        for kind,w,ids in controls([l.split() for l in text.read_text().splitlines() if l.strip()]):
            tic=time.monotonic()
            rows=locate(grid,keys,w,phone,shift)
            atomic(out/(kind+'.json'),dict(words=w,index=ids,rows=rows,weight=weight,shift=shift,source_sha=sha(audio),text_sha=sha(text),decode_s=time.monotonic()-tic))
        print('Fusion',name,weight,flush=True)
if __name__=='__main__':experiment(sys.argv[1],sys.argv[2],[float(w) for w in sys.argv[3].split(',')],float(sys.argv[4]))
