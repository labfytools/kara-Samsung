"""Extract local htdemucs vocals with context; reduce threads near thermal limit."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,wave
import numpy as np
import torch
from demucs.apply import apply_model
from demucs.pretrained import get_model
from common import sha,atomic

def main(audio,name,variant="base"):
    target=Path('private/stems')/name
    target.mkdir(parents=True,exist_ok=True)
    digest=sha(audio)
    if variant not in ('base','ft'):raise ValueError('unknown separation model')
    weights=Path('private/demucs-ft/04573f0d-f3cf25b2.th') if variant=='ft' else Path.home()/'.cache/torch/hub/checkpoints/955717e8-8726e21a.th'
    model_sha=sha(weights)
    if variant=='ft' and model_sha!='f3cf25b222c4eed7cd49dd8b2c9597d50c18bd154090f7b919cfa5f93cf22c49':raise ValueError('FT weight identity')
    version=hashlib.sha256((sha(__file__)+model_sha).encode()).hexdigest()
    receipt=target/'stem.json'
    out=target/'vocals.wav'
    if receipt.exists() and out.exists():
        r=json.loads(receipt.read_text())
        if [digest,version,sha(out)]==r['identity']:return
    duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(audio)]))
    if not .1<duration<600:raise ValueError('duration')
    pcm=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(audio),'-t','600','-ac','2','-ar','44100','-f','s16le','-'],timeout=90)
    x=torch.from_numpy(np.frombuffer(pcm,dtype='<i2').copy().reshape(-1,2).T).float()/32768
    del pcm
    center=x.mean(0);mu=center.mean();sigma=center.std();del center
    if not float(sigma)>0:raise ValueError('no varying center signal to separate')
    if variant=='ft':
        from fractions import Fraction
        from demucs.htdemucs import HTDemucs
        # Only the checked upstream archive's class and NumPy scalar metadata
        # are admitted to the restricted PyTorch 2.6 loader.
        admitted=[HTDemucs,Fraction,np.dtype,np.core.multiarray.scalar,type(np.dtype('float64'))]
        with torch.serialization.safe_globals(admitted):
            net=get_model('04573f0d',repo=weights.parent).eval()
        if net.sources.index('vocals')!=3:raise ValueError('ensemble vocal column')
    else:net=get_model('htdemucs').eval()
    idx=net.sources.index('vocals'); sr=44100
    sensor=next(p.parent/'temp1_input' for p in Path('/sys/class/hwmon').glob('*/name') if p.read_text().strip()=='k10temp')
    begin=time.monotonic()
    with wave.open(str(target/'vocals.tmp'),'wb') as wav,torch.inference_mode():
        wav.setparams((1,2,sr,0,'NONE','not compressed'))
        for lo in range(0,x.shape[-1],sr*18):
            end=min(x.shape[-1],lo+sr*18);a=max(0,lo-sr*3);b=min(x.shape[-1],end+sr*3)
            fragment=target/f'{lo}.pcm';check=fragment.with_suffix('.json')
            if not (fragment.exists() and check.exists() and json.loads(check.read_text())==[digest,version,sha(fragment)]):
                temp=int(sensor.read_text())/1000
                torch.set_num_threads(1 if temp>=88 else 2)
                if temp>=90:time.sleep(4)
                pred=apply_model(net,((x[:,a:b]-mu)/sigma)[None],device='cpu',shifts=0,
                      split=True,overlap=.1,segment=7,progress=False,num_workers=0)
                samples=(pred[0,idx,:,lo-a:end-a].mean(0)*sigma+mu).clamp(-1,32767/32768)
                fragment.with_suffix('.part').write_bytes((samples.numpy()*32768).round().astype('<i2').tobytes())
                fragment.with_suffix('.part').replace(fragment)
                atomic(check,[digest,version,sha(fragment)])
            wav.writeframes(fragment.read_bytes())
            print('Demucs',name,round(end/sr),round(duration),'s',flush=True)
    (target/'vocals.tmp').replace(out)
    atomic(receipt,dict(identity=[digest,version,sha(out)],seconds=time.monotonic()-begin))
if __name__=='__main__':main(Path(sys.argv[2]),sys.argv[1],*sys.argv[3:])
