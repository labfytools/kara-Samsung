"""Independent ASR evidence with strict source-clock boundaries."""
from pathlib import Path
import json
from _kara_turbo import decode_segment
from _kara_reference import align_words
from _kara_words import words

def observed(receipt):
    if not receipt.get('complete'):raise ValueError('incomplete ASR')
    out=[]
    for meta,wire in zip(receipt['raw'],receipt['wire'],strict=True):
        duration=meta['end']-meta['start']
        segment=None;tokens=[]
        def finish():
            if segment is None:return
            a,b,n=segment
            if a>=duration or n>.65:return
            # Whisper's zero-padded 30 s extent is bounded by decoded PCM.
            # Token DTW coordinates remain unchanged. Ignore the derived end.
            seg=decode_segment(a,min(b,duration),n,tokens,meta['start'],duration)
            if seg:out.extend((w.text,w.start,w.confidence) for w in seg.words)
        for r in wire:
            f=r.split()
            if f[0]=='segment':
                finish();segment=(int(f[1])/100,int(f[2])/100,float(f[3]));tokens=[]
            elif f[0]=='token':tokens.append((int(f[1])/100,float(f[2]),bytes.fromhex(f[3])))
        finish()
    return out

def support(reference,rows,heard):
    flat=[];ranges=[]
    for w in reference:
        left=len(flat);flat.extend(words(w));ranges.append(range(left,len(flat)))
    tokens=[(part,t,conf) for w,t,conf in heard for part in words(w)]
    matches,_,_=align_words(flat,[x[0] for x in tokens])
    flags=[]
    for r,group in zip(rows,ranges):
        js=[matches.get(i) for i in group]
        ok=bool(r and js and all(j is not None for j in js))
        if ok:
            ok=(js==list(range(js[0],js[0]+len(js))) and abs(tokens[js[0]][1]-r['start'])<=.65 and min(tokens[j][2] for j in js)>=.25)
        flags.append(ok)
    return flags
