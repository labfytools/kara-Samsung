"""Find locally shared audio through cuts and reordered sections without a global clock."""
import json,sys
from pathlib import Path
import numpy as np
from editions import features
from common import sha,atomic

def pieces(source,target):
    x,dx=features(source);y,dy=features(target)
    raw=[];ix=np.arange(-24,25,4)
    for t in range(40,len(x)-40,60):
        if len(y)<=50:continue
        cor=sum(y[24+j:len(y)-24+j]@x[t+j] for j in ix)/len(ix)
        candidates=[]
        for _ in range(3):
            k=int(cor.argmax())
            if cor[k]<.6:break
            candidates.append((t*.05,(k+24)*.05,float(cor[k])))
            cor[max(0,k-30):k+31]=-2
        raw.append(candidates)
    tracks=[]
    # Extend each local affine clock only when a nearby observed anchor
    # agrees. No fabricated path spans a transition or uncovered interval.
    for row in raw:
        for s,t,q in row:
            fits=[]
            for j,track in enumerate(tracks):
                a,b,_=track[-1];ds=s-a
                if not 0<ds<=6.1:continue
                if len(track)==1:
                    if not .75<=(t-b)/ds<=1.30:continue
                    residual=abs(t-b-ds)
                else:
                    u,v,_=track[0];rate=(b-v)/(a-u);residual=abs(t-b-rate*ds)
                    if residual>.27:continue
                fits.append((residual,j))
            if fits:tracks[min(fits)[1]].append((s,t,q))
            else:tracks.append([(s,t,q)])
    proved=[]
    for tr in tracks:
        if len(tr)<4 or tr[-1][0]-tr[0][0]<9:continue
        a,b,_=np.transpose(tr)
        rate,offset=np.polyfit(a,b,1);err=np.abs(a*rate+offset-b)
        if err.max()>.30 or not .75<=rate<=1.3:continue
        proved.append(dict(source=[float(a[0]),float(a[-1])],target=[float(b[0]),float(b[-1])],count=len(tr),
                           rate=float(rate),offset=float(offset),residual_max=float(err.max()),
                           anchors=[[round(s,3),round(t,3)] for s,t,q in tr]))
    return dict(source_sha=sha(source),target_sha=sha(target),source_duration=dx,target_duration=dy,pieces=proved)

def local_time(result,time):
    options=[]
    for p in result['pieces']:
        if any(abs(time-s)<=1.6 for s,t in p['anchors']):options.append(p['offset']+p['rate']*time)
    if not options or max(options)-min(options)>.3:return None
    return float(np.median(options))

if __name__=='__main__':
    out=Path(sys.argv[3])
    if out.exists():raise FileExistsError(out)
    atomic(out,pieces(Path(sys.argv[1]),Path(sys.argv[2])))
