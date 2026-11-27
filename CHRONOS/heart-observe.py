"""Independent local singing ASR, with no reference-text prompt."""
import json,sys,time
from pathlib import Path
from _kara_turbo import TurboDecoder,pcm_file,RATE
from common import atomic,sha
p=Path(sys.argv[2])
folder=Path('private/heard');folder.mkdir(exist_ok=True)
model=Path(sys.argv[3]) if len(sys.argv)>3 else Path('private/heart/medium.bin')
decoder=TurboDecoder(Path('private/heart/decoder').resolve(),model.resolve(),'vulkan',2,require_vulkan=True)
try:
    out=[]
    began=time.monotonic()
    with pcm_file(p) as (size,read):
        for low in range(0,size,25*RATE):
            high=min(size,low+25*RATE)
            _,segments=decoder.decode(read(low,high),'en',low/RATE,beam=True)
            out.extend([w.text,w.start,w.end,w.confidence] for s in segments if s.no_speech<=.65 for w in s.words if low/RATE<=w.start<high/RATE)
            atomic(folder/(sys.argv[1]+'.json'),dict(audio_sha=sha(p),backend=decoder.identity,words=out,
              seconds=time.monotonic()-began,complete=high==size))
            print('Heart',sys.argv[1],high/RATE,'/',size/RATE,flush=True)
finally:
    decoder.close()
