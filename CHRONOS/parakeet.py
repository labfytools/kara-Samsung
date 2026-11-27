"""Timestamped independent TDT transcription. No reference lyrics enter inference."""
import json,math,subprocess,sys,time
from pathlib import Path
import numpy as np
import onnxruntime as ort
from common import sha,atomic
sys.path.insert(0,str(Path('private/onnx-asr').resolve()))
import onnx_asr

REV='8f23f0c03c8761650bdb5b40aaf3e40d2c15f1ce'
ROOT=Path.home()/'.cache/huggingface/hub/models--istupakov--parakeet-tdt-0.6b-v3-onnx/snapshots'/REV

def transcribe(name,audio):
    out=Path('private/asr')/(name+'-parakeet.json')
    digest=sha(audio)
    key=[digest,sha(__file__),REV,sha('private/onnx-asr/origin.json'),ort.__version__,*[sha(p) for p in sorted(ROOT.iterdir())]]
    prev=json.loads(out.read_text()) if out.exists() else {}
    if prev.get('key')!=key:prev={}
    if prev.get('complete'):return
    duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(audio)]))
    if not .1<duration<600:raise ValueError('audio duration')
    begin=time.monotonic()-prev.get('elapsed',0)
    opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1;opts.enable_cpu_mem_arena=False
    rt=onnx_asr.load_model('nemo-conformer-tdt',path=ROOT,quantization='int8',providers=['CPUExecutionProvider'],sess_options=opts,cpu_preprocessing=True).with_timestamps()
    pcm=np.frombuffer(subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(audio),'-t','600','-ac','1','-ar','16000','-f','f32le','-'],timeout=90),dtype='<f4')
    rows=prev.get('raw',[]);heard=prev.get('heard',[])
    for start in range(len(rows)*25*16000,len(pcm),25*16000):
        end=min(len(pcm),start+25*16000)
        result=rt.recognize(pcm[start:end].copy(),sample_rate=16000)
        token_words=[]
        for token,t,lp in zip(result.tokens,result.timestamps,result.logprobs or [None]*len(result.tokens),strict=True):
            if not 0<=t<(end-start)/16000:continue
            if token.startswith(('▁',' ')) or not token_words:
                token_words.append([token.lstrip('▁ '),start/16000+t,[]])
            else:token_words[-1][0]+=token
            if lp is not None:token_words[-1][2].append(math.exp(min(0,lp)))
        heard.extend([w,t,min(ps) if ps else 1.] for w,t,ps in token_words if w)
        rows.append(dict(start=start/16000,end=end/16000,text=result.text))
        atomic(out,dict(key=key,source=digest,complete=end==len(pcm),backend='ONNX Runtime CPU',raw=rows,heard=heard,
                        elapsed=time.monotonic()-begin))
        print('TDT',name,end/16000,'s',len(heard),'mots',flush=True)
if __name__=='__main__':transcribe(sys.argv[1],Path(sys.argv[2]))
