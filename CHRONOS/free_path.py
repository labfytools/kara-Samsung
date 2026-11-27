"""Propose words without reference lyrics, then locate them on real singing-phone frames."""
import hashlib,inspect,json,math,sys
from pathlib import Path
import numpy as np
from common import atomic,sha
from lexical import observed
from _kara_reference import align_words
from _kara_words import words

def lexical_pairs(a,b):
    # Tile-local uniqueness prevents a repeated chorus from donating words to
    # another chorus. The two decoders are related and can agree in error.
    result=[]
    for tile in sorted({int(x[1]//25) for x in a}):
        left=[(i,r) for i,r in enumerate(a) if int(r[1]//25)==tile]
        right=[(i,r) for i,r in enumerate(b) if int(r[1]//25)==tile]
        matches,_,_=align_words([tuple(words(r[0])) for _,r in left],[tuple(words(r[0])) for _,r in right])
        for i,j in sorted(matches.items()):
            ai,ar=left[i];bi,br=right[j]
            if words(ar[0]) and min(ar[2],br[2])>=.35 and abs(ar[1]-br[1])<=.50:
                result.append((ai,bi,ar,br))
    return result

def group(rows):
    fragments=[];current=[]
    for r in rows:
        if current and (r['i']!=current[-1]['i']+1 or r['j']!=current[-1]['j']+1
                        or r['start']-current[-1]['end']>1.2 or len(current)>=8):
            if len(current)>=2:fragments.append(current)
            current=[]
        current.append(r)
    if len(current)>=2:fragments.append(current)
    return fragments

def run(name,language,voice,alternate=None):
    import torch
    from multilingual import ROOT,verify,emissions,phonemizer,decode,HOP
    verify();sys.path.insert(0,str(ROOT.resolve()))
    folder=Path('private/asr')
    files=[folder/(name+'-turbo.json'),folder/((alternate or name)+'-heart.json')]
    turbo,heart=[json.loads(p.read_text()) for p in files]
    audio=sha(voice)
    if any(not r['complete'] or r['source']!=audio for r in (turbo,heart)):raise ValueError('free ASR source')
    p=lexical_pairs(observed(heart),observed(turbo))
    array=Path('private/huang-cache')/(name+'-umx.npy');receipt=array.with_suffix('.json')
    expected=[audio,sha('huang.sha256'),hashlib.sha256(inspect.getsource(emissions).encode()).hexdigest(),torch.__version__]
    cached=json.loads(receipt.read_text()) if receipt.exists() else {}
    if cached.get('signature')==expected and array.exists() and sha(array)==cached['array_sha']:
        lp=np.load(array,allow_pickle=False)
    else:lp=emissions(voice) if p else None
    phone=phonemizer(language);rows=[];last=0.
    for i,j,a,b in p:
        lo=max(0,math.floor((min(a[1],b[1])-.55)/HOP));hi=min(len(lp),math.ceil((max(a[1],b[1])+1.05)/HOP))
        if hi<=lo:continue
        r=decode(lp[lo:hi],[a[0]],phone)[0]
        if not r or r['margin']< -4.5:continue
        start=max(0,r['start']+(lo-1)*HOP);end=r['end']+(lo-1)*HOP
        if not start<end or start<last or max(abs(start-a[1]),abs(start-b[1]))>.55:continue
        rows.append(dict(text=a[0],i=i,j=j,start=start,end=end,phones=[[s,max(0,t+(lo-1)*HOP)] for s,t in r['phones']],
                         margin=r['margin'],heart_confidence=a[2],turbo_confidence=b[2],heart_start=a[1],turbo_start=b[1]))
        last=end
    directory=Path('private/free');directory.mkdir(exist_ok=True)
    atomic(directory/(name+'.json'),dict(rows=rows,groups=group(rows),matched_pairs=len(p),policy=sha('free-protocol.json'),source=audio,
                                         inputs=[sha(f) for f in files],implementation=sha(__file__)))
if __name__=='__main__':run(sys.argv[1],sys.argv[2],Path(sys.argv[3]),*sys.argv[4:])
