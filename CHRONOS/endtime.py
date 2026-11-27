"""Extend a CTC pulse to a locally observed vocal decay on the separated voice."""
import subprocess
from pathlib import Path
import numpy as np

def vocal_features(audio):
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(audio),'-t','600','-ac','1','-ar','8000','-f','f32le','-'],timeout=90)
    x=np.frombuffer(raw,dtype='<f4')
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(x,(160,160)),320)[::80]
    level=[];tone=[]
    win=np.hanning(320)
    for i in range(0,len(frames),512):
        a=frames[i:i+512]*win
        energy=np.mean(a*a,axis=1)
        corr=np.fft.irfft(abs(np.fft.rfft(a,640))**2,axis=1)[:,:161]
        periodic=np.max(corr[:,14:121],axis=1)/np.maximum(corr[:,0],1e-10)
        level.extend(10*np.log10(np.maximum(energy,1e-12)));tone.extend(periodic)
    return np.asarray(level),np.asarray(tone)

def extend(rows,features,drop,hang):
    level,period=features;floor=np.percentile(level,20)
    out=[]
    for i,r in enumerate(rows):
        if not r:out.append(None);continue
        end=r['end'];following=next((q['start'] for q in rows[i+1:] if q),len(level)/100)
        a=max(0,min(len(level)-1,round(r['start']*100)));b=max(a,min(len(level)-1,round(end*100)))
        limit=min(len(level),int((following-.01)*100),b+350)
        if limit<=b:out.append(r);continue
        peak=np.percentile(level[max(0,b-20):min(len(level),b+6)],80)
        high=max(-68.,floor+4.,peak-drop)
        active=(level[b:limit]>high)&((period[b:limit]>.24)|(level[b:limit]>high+6))
        # Require connected acoustic activity after the forced pulse.
        # A later re-entry after a sustained gap cannot extend the word.
        gap=0;last=-1
        for j,v in enumerate(active):
            if v:gap=0;last=j
            else:gap+=1
            if gap>=hang:break
        updated=min(following,max(end,(b+last+1)/100)) if last>=1 else end
        out.append(dict(r,end=updated))
    return out
