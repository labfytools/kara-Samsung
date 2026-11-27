"""Fixed acoustic interventions on the recording clock, independent of supplied lyrics."""
import json,subprocess,sys,time
from pathlib import Path
import numpy as np
from common import atomic,sha
from teacher import Decoder

def exposures(row):
    points=np.array([t for _,t in row['phones']]+[(row['start']+row['end'])/2])
    return np.bincount((np.floor(points/.8).astype(int)%3),minlength=3)/len(points)

def masks(time_grid):
    # Raised cosine prevents a synthetic edge from replacing the lost cue.
    phase=time_grid/.8
    stripe=np.floor(phase).astype(int)%3
    dist=np.minimum(phase%1,1-phase%1)*.8
    attenuation=(.5-.5*np.cos(np.pi*np.minimum(dist/.012,1.))).astype('f')
    return [1-attenuation*(stripe==k) for k in range(3)]

def run(name,lang):
    root=Path('private/umx',name,'vocals.wav');base=Path('private/multilingual',name+'-umx')
    weights=Path('private/heart/q5.bin')
    identity=[sha(root),sha(weights),sha(__file__),sha('teacher.py'),sha('private/teacher.so'),lang]
    sig=np.frombuffer(subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(root),'-t','600','-ac','1','-ar','16000','-f','f32le','-'],timeout=90),dtype='<f4')
    floor=(len(sig)-1)//160000;bytile={};out={}
    for f in sorted(base.glob('*.json')):
        d=json.loads(f.read_text());out[f.stem]=[None]*len(d['rows']);identity.append(sha(f))
        for i,(row,w) in enumerate(zip(d['rows'],d['words'])):
            if row:
                j=min(floor,int((row['start']+row['end'])/20))
                bytile.setdefault(j,{}).setdefault(f.stem,[]).append((w,i,exposures(row)))
    directory=Path('private/occlusion')/name;directory.mkdir(parents=True,exist_ok=True)
    rt=None;begin=time.monotonic()
    try:
        for j,cases in sorted(bytile.items()):
            f=directory/(str(j)+'.json');saved=json.loads(f.read_text()) if f.exists() else {}
            if saved.get('key')!=identity:
                if rt is None:rt=Decoder(weights,lang)
                a=max(0,int((j*10-.65)*16000));b=min(len(sig),int(((j+1)*10+.65)*16000))
                obs={case:[] for case in cases}
                for mask in masks(np.arange(a,b)/16000):
                    rt.audio((sig[a:b]*mask).astype('f'));cache={}
                    for case,seq in cases.items():
                        ws=tuple(w for w,i,frac in seq)
                        if ws not in cache:cache[ws]=rt.text(ws)
                        obs[case].append([s[0] for s in cache[ws]])
                saved=dict(key=identity,obs=obs);atomic(f,saved)
            for case,seq in cases.items():
                matrix=saved['obs'][case]
                for k,(_,i,frac) in enumerate(seq):
                    if max(frac)-min(frac)<.40:continue
                    affected=[matrix[g][k] for g in range(3) if frac[g]==max(frac)]
                    control=[matrix[g][k] for g in range(3) if frac[g]==min(frac)]
                    out[case][i]=float(np.mean(control)-np.mean(affected))
            print('Occlusion',name,j,'/',max(bytile),flush=True)
        atomic(directory/'full.json',dict(key=identity,rows=out,seconds=time.monotonic()-begin))
    finally:
        if rt:rt.lib.whisper_free(rt.ctx)
if __name__=='__main__':run(*sys.argv[1:])
