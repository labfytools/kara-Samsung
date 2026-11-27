"""Compare identical encoder inputs and forced token histories across native and upstream implementations."""
import ctypes as C
import json,subprocess,sys
from pathlib import Path
import numpy as np
from common import atomic,sha

ROOT=Path('private/decoder-parity')
MODELS=Path.home()/'.local/share/kara/models/HeartTranscriptor-oss-pinned'
CASES={'embers':50.,'hila':30.,'silence':0.}
def pcm(name):
    if name=='silence':return np.zeros(160000,dtype='<f4')
    data=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-ss',str(CASES[name]),'-i',f'private/umx/{name}/vocals.wav','-t','10','-ac','1','-ar','16000','-f','f32le','-'],timeout=30)
    return np.frombuffer(data,dtype='<f4')

def reference():
    import gc,torch
    from safetensors import safe_open
    from transformers import WhisperConfig,WhisperFeatureExtractor,WhisperTokenizerFast
    from transformers.models.whisper.modeling_whisper import WhisperEncoder,WhisperDecoder
    torch.set_num_threads(2);torch.set_num_interop_threads(1)
    weights=MODELS/'model.safetensors'
    if sha(weights)!='9e09145b687c26330da96ad2d7ca1fe542d46247700a43a3156b924a6b6e6a07':raise ValueError('source')
    cfg=WhisperConfig.from_pretrained(MODELS,local_files_only=True);cfg._attn_implementation='sdpa'
    fe=WhisperFeatureExtractor.from_pretrained(MODELS,local_files_only=True)
    tok=WhisperTokenizerFast.from_pretrained(MODELS,local_files_only=True)
    prefix=tok.convert_tokens_to_ids(['<|startoftranscript|>','<|en|>','<|transcribe|>','<|notimestamps|>'])
    def load(cls,kind):
        # Preserve the original FP32 parameters, while admitting only one
        # side of the official model to memory at a time. The independent
        # decoder is tied to its token embedding as in the checkpoint.
        with torch.device('meta'):module=cls(cfg)
        pre='model.'+kind+'.'
        with safe_open(str(weights),framework='pt',device='cpu') as f:
            block={k[len(pre):]:f.get_tensor(k) for k in f.keys() if k.startswith(pre)}
        module.load_state_dict(block,strict=True,assign=True);return module.eval()
    if not cfg.tie_word_embeddings:raise ValueError('untied projection missing')
    with torch.inference_mode():
        model=load(WhisperEncoder,'encoder')
        for name in CASES:
            folder=ROOT/name;folder.mkdir(parents=True,exist_ok=True)
            feat=fe(pcm(name),sampling_rate=16000,return_tensors='pt').input_features.contiguous()
            if feat.shape!=(1,80,3000):raise ValueError('mel shape')
            np.save(folder/'mel.npy',feat.numpy()[0])
            encoded=model(feat).last_hidden_state
            np.save(folder/'encoder.npy',encoded.numpy());del encoded
        del model;gc.collect()
        model=load(WhisperDecoder,'decoder')
        for name in CASES:
            folder=ROOT/name;encoded=torch.from_numpy(np.load(folder/'encoder.npy'))
            ids=prefix.copy();targets=[];out=[]
            for j in range(8):
                hidden=model(input_ids=torch.tensor([ids]),encoder_hidden_states=encoded,use_cache=False).last_hidden_state[0,-1]
                logits=torch.nn.functional.linear(hidden,model.embed_tokens.weight)
                out.append(logits.float().numpy().copy())
                token=int(logits[:50257].argmax());targets.append(token);ids.append(token)
            np.save(folder/'logits.npy',out);atomic(folder/'reference.json',dict(prefix=prefix,tokens=targets,mel_sha=sha(folder/'mel.npy'),logits_sha=sha(folder/'logits.npy')))
            print('Transformers',name,flush=True)

def compare(ref,native):
    a=np.array(ref,dtype='d');b=np.array(native,dtype='d')
    if a.shape!=b.shape or not np.isfinite(b).all():raise ValueError('native output')
    a-=a.max(axis=1,keepdims=True);b-=b.max(axis=1,keepdims=True)
    p=np.exp(a);p/=p.sum(axis=1,keepdims=True);q=np.exp(b);q/=q.sum(axis=1,keepdims=True)
    mid=(p+q)/2
    js=.5*np.sum(p*np.log(p/mid)+q*np.log(q/mid),axis=1)
    top=np.argmax(p,axis=1);ix=np.arange(len(top))
    top5=sum(len(set(x)&set(y)) for x,y in zip(np.argsort(p,axis=1)[:,-5:],np.argsort(q,axis=1)[:,-5:]))
    return dict(prefixes=len(p),top1_agree=int(sum(top==np.argmax(q,axis=1))),top5_intersection=top5,top5_total=5*len(p),
                median_js_nats=float(np.median(js)),maximum_js_nats=float(max(js)),max_top1_logp_delta=float(np.max(np.abs(np.log(p[ix,top])-np.log(q[ix,top])))))

def native(variant):
    from teacher import Decoder
    weight=Path('private/heart')/('medium.bin' if variant=='f16' else 'q5.bin')
    rt=Decoder(weight,'en');lib=rt.lib;ptr=C.c_void_p;integer=C.c_int
    for fn,args,result in [('whisper_set_mel',[ptr,ptr,integer,integer],integer),('whisper_encode',[ptr,integer,integer],integer),
        ('whisper_decode',[ptr,C.POINTER(integer),integer,integer,integer],integer),('whisper_get_logits',[ptr],C.POINTER(C.c_float)),('whisper_n_vocab',[ptr],integer)]:
        f=getattr(lib,fn);f.argtypes=args;f.restype=result
    rows=[]
    try:
        for name in CASES:
            folder=ROOT/name;rec=json.loads((folder/'reference.json').read_text())
            ref=np.load(folder/'logits.npy');mel=np.ascontiguousarray(np.load(folder/'mel.npy'))
            if rec['logits_sha']!=sha(folder/'logits.npy') or rec['mel_sha']!=sha(folder/'mel.npy'):raise ValueError('reference hash')
            vocab=lib.whisper_n_vocab(rt.ctx)
            if vocab!=ref.shape[1]:raise ValueError('vocabulary size')
            for condition in ('same_mel','native_pcm'):
                if condition=='same_mel':
                    if lib.whisper_set_mel(rt.ctx,mel.ctypes.data,mel.shape[1],mel.shape[0]) or lib.whisper_encode(rt.ctx,0,2):raise RuntimeError('native mel')
                else:rt.audio(pcm(name))
                ids=rec['prefix'];array=(integer*len(ids))(*ids)
                if lib.whisper_decode(rt.ctx,array,len(ids),0,2):raise RuntimeError('native prefix')
                out=[]
                for i,t in enumerate(rec['tokens']):
                    buf=np.ctypeslib.as_array(lib.whisper_get_logits(rt.ctx),shape=((len(ids) if i==0 else 1)*vocab,))
                    out.append(buf[-vocab:].copy())
                    next_id=integer(t)
                    if lib.whisper_decode(rt.ctx,C.byref(next_id),1,i+len(ids),2):raise RuntimeError('native token')
                rows.append(dict(case=name,precision=variant,frontend=condition,source_sha=sha(folder/'mel.npy'),**compare(ref,out)))
    finally:lib.whisper_free(rt.ctx)
    atomic(Path('results')/('parity-'+variant+'.json'),rows);print([(v['case'],v['frontend'],v['top1_agree']) for v in rows],flush=True)
if __name__=='__main__':
    if sys.argv[1]=='reference':reference()
    else:native(sys.argv[1])
