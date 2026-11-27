"""Cache the 392-class speech phoneme model on the exact vocal stem grid."""
import json,sys,time,subprocess
from pathlib import Path
import numpy as np
import onnxruntime as ort
from _kara_ctc import CORE,window_grid
from common import atomic,sha
MODEL=Path.home()/'.local/share/kara/models/wav2vec2-phoneme-int8/model_int8.onnx'
def extract(name,audio):
    dest=Path('private/phone-cache');dest.mkdir(exist_ok=True)
    out=dest/(name+'.npy');receipt=out.with_suffix('.json')
    fingerprint=[sha(audio),sha(MODEL),sha(__file__),ort.__version__]
    if receipt.exists() and out.exists() and json.loads(receipt.read_text())['key']==fingerprint+[sha(out)]:return
    start=time.monotonic()
    opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
    opts.enable_cpu_mem_arena=False
    rt=ort.InferenceSession(str(MODEL),opts,providers=['CPUExecutionProvider'])
    sig=np.frombuffer(subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(audio),'-t','601','-ac','1','-ar','16000','-f','f32le','-'],timeout=90),dtype='<f4')
    if len(sig)>600*16000:raise ValueError('duration')
    chunks=[]
    for left in range(0,len(sig),CORE):
        a,b,mask=window_grid(len(sig),left);x=sig[a:b]
        inputs={v.name:((x-x.mean())/np.sqrt(x.var()+1e-7))[None] if v.name=='input_values' else np.ones((1,len(x)),dtype=np.int64) for v in rt.get_inputs()}
        logits=rt.run(None,inputs)[0][0][mask]
        lp=logits-logits.max(axis=1,keepdims=True);lp-=np.log(np.exp(lp).sum(axis=1,keepdims=True))
        chunks.append(lp)
    with out.with_suffix('.tmp').open('wb') as f:np.save(f,np.concatenate(chunks))
    out.with_suffix('.tmp').replace(out)
    atomic(receipt,dict(key=fingerprint+[sha(out)],seconds=time.monotonic()-start))
    print(name,'phonetic',round(time.monotonic()-start,2),flush=True)
if __name__=='__main__':extract(sys.argv[1],Path(sys.argv[2]))
