"""Local singing phoneme CTC model, with deterministic bounded inference."""
import functools,json,sys,subprocess,time,resource
from pathlib import Path
import numpy as np
import torch
from _kara_ctc import viterbi
from common import sha,atomic
from trials import controls
from extras import additional
from itertools import chain
ROOT=Path('private/huang')
HOP=768/22050

def verify():
    for line in Path('huang.sha256').read_text().splitlines():
        digest,file=line.split(maxsplit=1)
        if sha(file)!=digest:raise ValueError(file)

def emissions(audio):
    import torchaudio
    from model import AcousticModel,train_audio_transforms
    net=AcousticModel(1,256,72,32).eval()
    weights=torch.load(ROOT/'checkpoint_Baseline',map_location='cpu',weights_only=True)
    net.load_state_dict(weights['model_state_dict'])
    duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(audio)]))
    if not 0.1<duration<600:raise ValueError('duration')
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(audio),'-t','600','-ac','1','-ar','16000','-f','f32le','-'],timeout=90)
    x=torch.from_numpy(np.frombuffer(raw,dtype='<f4').copy())
    with torch.inference_mode():
        x=torchaudio.functional.resample(x,16000,22050)
        spec=train_audio_transforms(x)
        total=spec.shape[-1]//3
        parts=[]
        # Blocks align with maxpool stride. Surround each interior block
        # with two seconds of context for the first bidirectional LSTM.
        for i in range(0,total,480):
            lo=max(0,i-60);end=min(i+480,total);hi=min(total,end+60)
            lp=net(spec[None,None,:,lo*3:hi*3]).log_softmax(-1)[0]
            parts.append(lp[i-lo:end-lo].numpy())
        return np.concatenate(parts)

def phonemizer(language):
    sys.path.append(str(next((Path.home()/'.local/state/kara').glob('phoneme-ctc-test.*/site'))))
    import espeakng_loader
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    from phonemizer.backend import EspeakBackend
    from phonemizer.separator import Separator
    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
    backend=EspeakBackend(language,with_stress=False,language_switch='remove-flags')
    from utils import phone2int
    @functools.lru_cache(maxsize=4096)
    def phones(word):
        s=backend.phonemize([word],separator=Separator(phone=';',word='|',syllable=''),strip=True)[0]
        return [(p,phone2int.get(p,70)) for p in s.replace('|',';').split(';') if p]
    return phones

def decode(lp,words,phones):
    from utils import phone2int
    labels=[];groups=[]
    for w in words:
        ph=phones(w)
        if not ph:
            groups.append(None);continue
        if labels:labels.append(phone2int[' '])
        groups.append((len(labels),ph))
        labels.extend(i for _,i in ph)
    spans=viterbi(lp,labels,71)
    peak=lp.max(axis=1)
    out=[]
    for g in groups:
        if g is None:out.append(None);continue
        a,ph=g
        margins=[];times=[]
        for j,(symbol,label) in enumerate(ph,a):
            frames=spans[j]
            margins.append(float(np.max(lp[frames,label]-peak[frames])))
            times.append([symbol,float(frames[-1]*HOP)])
        out.append(dict(start=times[0][1],end=(spans[a+len(ph)-1][0]+1)*HOP,
            margin=float(np.mean(margins)),min_margin=min(margins),phones=times))
    return out

def run(name,audio,text,language,clean_only=False):
    verify()
    sys.path.insert(0,str(ROOT.resolve()))
    since=time.monotonic()
    lp=emissions(audio)
    cache=Path('private/huang-cache');cache.mkdir(exist_ok=True)
    with (cache/(name+'.tmp')).open('wb') as f:np.save(f,lp)
    (cache/(name+'.tmp')).replace(cache/(name+'.npy'))
    el=time.monotonic()-since
    print(name,'Huang CPU',len(lp),'frames',round(el,2),'s',flush=True)
    phone=phonemizer(language)
    d=Path('private/multilingual')/name;d.mkdir(parents=True,exist_ok=True)
    lines=[l.split() for l in text.read_text().splitlines() if l.strip()]
    for kind,w,ids in chain(controls(lines),additional(lines,language.startswith('fr'))):
        if clean_only and kind!="clean":continue
        result=decode(lp,w,phone)
        atomic(d/(kind+'.json'),dict(words=w,index=ids,rows=result,audio_sha=sha(audio),text_sha=sha(text),
            inference_s=el,elapsed_s=time.monotonic()-since,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
if __name__=='__main__':
    run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],len(sys.argv)>5 and sys.argv[5]=="clean")
