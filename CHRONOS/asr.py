"""Retain raw decoding diagnostics separately from valid DTW word landmarks."""
from pathlib import Path
import sys,time
from common import atomic,sha
import json
from _kara_turbo import TurboDecoder,pcm_file,RATE

class ObservedDecoder(TurboDecoder):
    def read_line(self,deadline):
        row=super().read_line(deadline)
        if hasattr(self,'wire') and row.startswith((b'segment ',b'token ')):
            self.wire.append(row.decode())
        return row

def run(name,audio,lang,backend):
    folder=Path('private/asr');folder.mkdir(exist_ok=True)
    if backend=='heart':
        binary=Path('private/heart/decoder').resolve();weights=Path('private/heart/q5.bin').resolve()
    elif backend=='v2':
        binary=Path('private/whisper-v2/decoder').resolve();weights=Path('private/whisper-v2/large-v2.bin').resolve()
    elif backend=='turbo':
        binary=Path.home()/'.cache/kara/native/turbo-1dd3cda59e52f667597c633d'
        weights=Path('../../kara-Samsung/.runtime/preparation-perf/models/ggml-large-v3-turbo-q5_0.bin')
        if not weights.is_file():
            from _kara_turbo import MODEL
            weights=MODEL
    else:
        raise ValueError('unknown ASR model')
    file=folder/(name+'-'+backend+'.json')
    key=[sha(audio),sha(weights),sha(binary),lang,25,2,'beam2' if backend=='heart' else 'beam3',sha(__file__)]
    previous=json.loads(file.read_text()) if file.exists() else {}
    if previous.get('key')!=key:previous={}
    if previous.get('complete'):return
    decoder=ObservedDecoder(binary,weights,'vulkan',2,require_vulkan=True)
    out=previous.get('words',[]);heard=previous.get('raw',[]);wire=previous.get('wire',[])
    if len(heard)!=len(wire):raise ValueError('incomplete window receipt')
    t0=time.monotonic()-previous.get('elapsed',0.)
    try:
        with pcm_file(audio) as (size,read):
            for lo in range(len(heard)*25*RATE,size,25*RATE):
                hi=min(size,lo+25*RATE);decoder.wire=[]
                _,seg=decoder.decode(read(lo,hi),lang,lo/RATE,beam=True)
                # The native no-timestamps mode can report segment bounds
                # outside a short window. Retain lexical observations from
                # raw BPE bytes, independently of that segment validation.
                pieces=[];records=[]
                for row in decoder.wire:
                    f=row.split()
                    if f[0]=='segment':records.append([int(f[1]),int(f[2]),float(f[3])])
                    else:
                        pieces.append(bytes.fromhex(f[3]))
                heard.append(dict(start=lo/RATE,end=hi/RATE,text=b''.join(pieces).decode(errors='replace'),segment_info=records))
                out.extend([w.text,w.start,w.end,w.confidence] for s in seg if s.no_speech<=.65 for w in s.words)
                wire.append(decoder.wire)
                atomic(file,dict(key=key,words=out,raw=heard,wire=wire,identity=decoder.identity,source=sha(audio),complete=hi==size,
                     rss_kib=decoder.peak_rss_kib(),elapsed=time.monotonic()-t0))
                print('ASR',name,backend,round(hi/RATE),len(pieces),'tokens',len(out),'repères',flush=True)
    finally:decoder.close()
if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]),sys.argv[3],sys.argv[4])
