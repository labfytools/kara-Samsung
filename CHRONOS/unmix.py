"""Reuse Kara's tested UMX-HQ worker with contextual windows on full songs."""
import math,json,runpy,sys,time,subprocess,wave
from pathlib import Path
from common import atomic,sha
RATE=44100
def separate(name,audio):
    code=Path('../tests/qualify-parole-unmix.py')
    model=Path('../../kara-Samsung/.runtime/omega-ii/umx/vocals.onnx')
    signature=[sha(audio),sha(code),sha(model),sha(__file__)]
    folder=Path('private/umx')/name
    folder.mkdir(parents=True,exist_ok=True)
    receipt=folder/'stem.json';out=folder/'vocals.wav'
    if receipt.exists() and out.exists() and json.loads(receipt.read_text())['identity']==signature+[sha(out)]:return
    duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(audio)]))
    if not .2<duration<600:raise ValueError('duration')
    worker=runpy.run_path(str(code))['worker']
    since=time.monotonic()
    with wave.open(str(folder/'vocals.tmp'),'wb') as target:
        target.setparams((2,2,RATE,0,'NONE','not compressed'))
        for lo in range(0,math.ceil(duration),16):
            a=max(0,lo-2); b=min(duration,lo+18)
            part=folder/f'{lo}.pcm'; rec=part.with_suffix('.json')
            if not(part.exists() and rec.exists() and json.loads(rec.read_text())==signature+[sha(part)]):
                if b-a<.15:break
                scratch=folder/'chunk.wav'
                worker(model,audio,a,b,scratch)
                with wave.open(str(scratch),'rb') as w:
                    offset=(lo-a)*RATE
                    if w.getnframes()<=offset:break
                    w.setpos(offset)
                    data=w.readframes(16*RATE)
                part.with_suffix('.part').write_bytes(data)
                part.with_suffix('.part').replace(part)
                atomic(rec,signature+[sha(part)])
            target.writeframes(part.read_bytes())
    (folder/'vocals.tmp').replace(out)
    atomic(receipt,dict(identity=signature+[sha(out)],seconds=time.monotonic()-since))
if __name__=='__main__':separate(sys.argv[1],Path(sys.argv[2]))
