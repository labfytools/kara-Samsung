"""Create predictions from audio and untimed text only."""
import json, time, sys, resource
from pathlib import Path
import numpy as np
from direct import Encoder, align, sha
from _kara_ctc import predict

def controls(lines):
    words=[w for l in lines for w in l]
    ids=list(range(len(words)))
    yield 'clean',words,ids
    for name,probes in [('rare',['xylophone','quasar','cactus','avocado']),('common',['house','see','little','door']),('near',['night','light','right','sight'])]:
        w=words.copy();index=ids.copy()
        for j,v in enumerate(probes,1):
            if name=='near':
                from difflib import SequenceMatcher
                options=[i for i in ids if index[i] is not None and words[i]!=v]
                i=max(options,key=lambda i:SequenceMatcher(None,words[i],v).ratio())
            else:i=j*len(words)//5
            if words[i].casefold()==v:continue
            w[i]=v;index[i]=None
        yield name,w,index
    k=len(lines)//2
    a=sum(map(len,lines[:k]));b=a+len(lines[k])
    for name,extra in [('insert',['silver','rivers','cross','tonight']),('repeat',lines[k])]:
        yield name,words[:b]+extra+words[b:],ids[:b]+[None]*len(extra)+ids[b:]
    yield 'omit',words[:a]+words[b:],ids[:a]+ids[b:]
    yield 'tail',words+lines[0]+lines[1],ids+[None]*(len(lines[0])+len(lines[1]))

def singing(lp,words):
    v=json.loads(Path('private/model/vocab.json').read_text());v['<pad>']=v['[PAD]']
    import re
    cleaned=[re.sub("[^a-z']","",w.casefold().replace('’',"'")) for w in words]
    rows=iter(predict(lp,v,[w for w in cleaned if w],language='lower'))
    out=[]
    for w in cleaned:
        if not w:out.append(None);continue
        s,e,mi,geo=next(rows)
        out.append(dict(start=s,end=e,minimum=mi,geo=geo))
    return out

def atomic(file,obj):
    temp=file.with_suffix('.tmp')
    temp.write_text(json.dumps(obj,allow_nan=False))
    temp.replace(file)

def run(name,audio,text,negative=True):
    folder=Path('private/predictions')/name
    folder.mkdir(parents=True,exist_ok=True)
    tic=time.monotonic()
    net=Encoder()
    h=net.audio(audio)
    print(f'{name} encodeur direct {time.monotonic()-tic:.2f}s',flush=True)
    lp_path=Path('private/cache')/sha(audio)/'all.npy'
    lp=np.load(lp_path) if lp_path.exists() else None
    for kind,w,ids in controls([l.split() for l in text.read_text().splitlines() if l.strip()]):
        if not negative and kind!='clean':continue
        tick=time.monotonic()
        direct=align(net,h,w)
        ctc=singing(lp,w) if lp is not None else None
        result=dict(direct=direct,ctc=ctc,index=ids,words=w,audio_sha=sha(audio),lyrics_sha=sha(text),
                    seconds=time.monotonic()-tick,total=time.monotonic()-tic,
                    maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        atomic(folder/(kind+'.json'),result)
        print(name,kind,round(result['seconds'],2),'s',flush=True)
if __name__=='__main__':
    run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
