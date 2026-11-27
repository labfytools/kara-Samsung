"""Text-conditioned alignment of polyphonic recordings, on the 16 ms model grid."""
import hashlib
import json
from pathlib import Path
import pickle
import re
import subprocess
import sys
import numpy as np
import torch

ROOT=Path('private/schufo')
def sha(path):
    with Path(path).open('rb') as inp:
        return hashlib.file_digest(inp,'sha256').hexdigest()

class PlainDict(pickle.Unpickler):
    def find_class(self,*args):
        raise ValueError('non-data opcode')

class Encoder:
    def __init__(self):
        for row in Path('schufo.sha256').read_text().splitlines():
            expected,file=row.split(maxsplit=1)
            if sha(file)!=expected:
                raise ValueError('unverified upstream file '+file)
        sys.path.insert(0,str(ROOT.resolve()))
        from model import InformedOpenUnmix3
        self.net=InformedOpenUnmix3().eval()
        self.net.load_state_dict(torch.load(ROOT/'model_parameters.pth',map_location='cpu',weights_only=True))
        with (ROOT/'phoneme2idx.pickle').open('rb') as f:
            self.index=PlainDict(f).load()
        self.dictionary={}
        for row in (ROOT/'cmu-cmudict.dict').read_text().splitlines():
            fields=row.split('#')[0].split()
            if fields:
                self.dictionary.setdefault(fields[0],[p.rstrip('012') for p in fields[1:]])

    @torch.inference_mode()
    def audio(self,path):
        duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(path)]))
        if not 0.04<duration<600: raise ValueError('duration outside experimental envelope')
        raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(path),'-t','600','-ac','1','-ar','16000','-f','f32le','-'],timeout=90)
        audio=torch.from_numpy(np.frombuffer(raw,dtype='<f4').copy())
        n=self.net
        # This is the upstream uncentred STFT. The phase-free input and the
        # first encoder are sufficient for its bilinear alignment scores.
        spec=torch.stft(audio,512,256,window=n.stft.window,center=False,return_complex=True).abs().T
        x=n.bn1(n.fc1((spec+n.input_mean)*n.input_scale)).tanh()
        h,_=n.audio_encoder_lstm(x[:,None,:])
        return h[:,0,:]

    @torch.inference_mode()
    def scores(self,h,words):
        symbols=['>']; ranges=[]
        for word in words:
            key=re.sub("[^a-z']","",word.lower().replace('’',"'"))
            phones=self.dictionary.get(key) if key else None
            if not phones:
                ranges.append(None)
                continue
            start=len(symbols)
            symbols.extend(phones)
            ranges.append((start,len(symbols)))
            symbols.append('>')
        if len(symbols)>len(h) or len(symbols)*len(h)>64000000: raise ValueError('text grid outside experimental envelope')
        ids=torch.tensor([self.index[s] for s in symbols])
        onehot=torch.nn.functional.one_hot(ids,num_classes=self.net.vocab_size).float()
        text,_=self.net.lstm_txt(onehot[None])
        score=h @ (self.net.w_s @ text[0].T)
        return score.numpy(),symbols,ranges

def path(scores):
    # Every state needs an observed frame. The boundaries are fixed only at
    # the leading/trailing silence states, never at a supplied lyric onset.
    n,m=scores.shape
    if not 0<m<=n or not np.isfinite(scores).all(): raise ValueError('invalid alignment grid')
    back=np.zeros((n,m),dtype=bool)
    prev=np.full(m,-np.inf,dtype=np.float64)
    prev[0]=scores[0,0]
    for i in range(1,n):
        advance=prev[:-1]>prev[1:]
        back[i,1:]=advance
        prev[1:]=np.maximum(prev[:-1],prev[1:])
        prev+=scores[i]
    start=np.zeros(m,dtype=int)
    state=m-1
    for i in range(n-1,0,-1):
        if back[i,state]:
            start[state]=i
            state-=1
    assert state==0
    return start

def align(encoder,h,words):
    scores,symbols,ranges=encoder.scores(h,words)
    starts=path(scores)
    # Compare each assigned phone with alternative occurrences/phones on the
    # same frames. This relative evidence is an uncalibrated ranking signal.
    ceiling=scores.max(axis=1)
    out=[]
    for pair in ranges:
        if pair is None:
            out.append(None)
            continue
        lo,hi=pair
        gaps=[float(np.max(scores[starts[p]:starts[p+1],p]-ceiling[starts[p]:starts[p+1]])) for p in range(lo,hi)]
        out.append(dict(start=float(starts[lo])*.016,end=float(starts[hi])*.016,
            margin=float(np.mean(gaps)),phones=[[symbols[p],float(starts[p])*.016] for p in range(lo,hi)]))
    return out
