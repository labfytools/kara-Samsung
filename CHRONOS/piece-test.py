"""Known cuts, repeats, rearrangement and a foreign recording test."""
import json,subprocess,wave,sys
from pathlib import Path
import numpy as np
from common import atomic
from edition_pieces import pieces,local_time
def main(name):
    root=Path(json.loads(Path('results/corpus.json').read_text())[name]['folder'])
    audio=root/'audio.mp3'; rate=16000
    def read(path):
        raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(path),'-t','600','-ac','1','-ar',str(rate),'-f','s16le','-'],timeout=90)
        return np.frombuffer(raw,dtype='<i2')
    x=read(audio); foreign=read(Path('private/corpus/hila/audio.mp3'))
    out=[];d=Path('private/edit');d.mkdir(exist_ok=True)
    # Intervals depend solely on the recording clock. Ground truth assigns
    # the original sample offset or marks audio absent from the master.
    for mode,ranges in [('cut',[(0,40),(64,109)]),('repeat',[(12,46),(12,46),(78,109)]),
                        ('reorder',[(72,105),(8,42),(45,72)]),('splice',[(10,41),(None,25),(67,98)])]:
        segments=[];truth=[]
        for a,b in ranges:
            seg=foreign[:b*rate] if a is None else x[a*rate:b*rate]
            if len(seg)!=(b if a is None else b-a)*rate:raise ValueError('fixture duration')
            segments.append(seg);truth.extend([None if a is None else a+j+.5 for j in range(len(seg)//rate)])
        p=d/f'{name}-{mode}.wav'
        with wave.open(str(p),'wb') as wav:
            wav.setparams((1,2,rate,0,'NONE','not compressed'));wav.writeframes(np.concatenate(segments).tobytes())
        fit=pieces(p,audio);errors=[];false=0
        for j,expected in enumerate(truth):
            proposed=local_time(fit,j+.5)
            if proposed is None:continue
            if expected is None:false+=1
            else:errors.append(abs(proposed-expected))
        out.append(dict(mode=mode,shared=sum(v is not None for v in truth),foreign=truth.count(None),
            placed=len(errors),at300=sum(e<=.3 for e in errors),foreign_accepted=false,fit=fit))
    atomic(Path('results')/('pieces-'+name+'.json'),out)
if __name__=='__main__':main(sys.argv[1])
