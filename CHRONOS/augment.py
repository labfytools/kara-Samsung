"""Test-time pitch/speed perturbation with exact inversion of the sample clock."""
import json,sys,subprocess,time
from pathlib import Path
import numpy as np
import torch,torchaudio
from common import sha,atomic
from multilingual import ROOT,verify,HOP

def views(audio, shifts):
    verify();sys.path.insert(0,str(ROOT.resolve()))
    from model import AcousticModel,train_audio_transforms
    model=AcousticModel(1,256,72,32).eval()
    model.load_state_dict(torch.load(ROOT/'checkpoint_Baseline',weights_only=True,map_location='cpu')['model_state_dict'])
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(audio),'-t','601','-ac','1','-ar','16000','-f','f32le','-'],timeout=90)
    x=torch.from_numpy(np.frombuffer(raw,dtype='<f4').copy())
    if len(x)>600*16000:raise ValueError('duration')
    for shift in shifts:
        # ffmpeg's bounded polyphase resampler provides arbitrary ratios
        # without constructing a huge prime-ratio torchaudio convolution.
        rate=round(16000*2**(shift/12))
        data=subprocess.run(['ffmpeg','-nostdin','-v','error','-threads','1','-f','f32le','-ar',str(rate),'-ac','1','-i','pipe:0','-ar','22050','-f','f32le','pipe:1'],input=raw,capture_output=True,timeout=90,check=True).stdout
        with torch.inference_mode():
            spec=train_audio_transforms(torch.from_numpy(np.frombuffer(data,dtype='<f4').copy()))
            frames=spec.shape[-1]//3;parts=[]
            for i in range(0,frames,480):
                a=max(0,i-60);b=min(frames,i+480+60)
                lp=model(spec[None,None,:,3*a:3*b]).log_softmax(-1)[0]
                parts.append(lp[i-a:min(frames,i+480)-a].numpy())
        yield shift,rate/16000,np.concatenate(parts)

def grid(lp,ratio,frames):
    t=np.minimum(np.arange(frames)/ratio,len(lp)-1)
    i=t.astype(int);j=np.minimum(i+1,len(lp)-1)
    return (lp[i]*(1-(t-i)[:,None])+lp[j]*(t-i)[:,None]).astype('f')
def run(name,audio,base,shifts):
    d=Path('private/augment')/name;d.mkdir(parents=True,exist_ok=True)
    sig=[sha(audio),sha(__file__),sha(base)]
    n=len(np.load(base,mmap_mode='r'))
    pending=[]
    for s in shifts:
        f=d/f'{s}.npy';r=f.with_suffix('.json')
        if not (r.exists() and f.exists() and json.loads(r.read_text())['key']==sig+[sha(f)]):pending.append(s)
    start=time.monotonic()
    for shift,ratio,lp in views(audio,pending):
        f=d/f'{shift}.npy'
        with f.with_suffix('.tmp').open('wb') as out:np.save(out,grid(lp,ratio,n))
        f.with_suffix('.tmp').replace(f)
        atomic(f.with_suffix('.json'),dict(key=sig+[sha(f)],ratio=ratio,elapsed=time.monotonic()-start))
        print(name,'demi-tons',shift,flush=True)
if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),[int(x) for x in sys.argv[4].split(',')])
