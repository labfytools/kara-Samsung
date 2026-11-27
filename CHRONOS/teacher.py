"""Compare expected BPE likelihood on actual audio and on matched-duration silence."""
import ctypes as C,json,subprocess,sys,time
from pathlib import Path
import numpy as np
from common import atomic,sha
class Decoder:
    def __init__(self,weights,language):
        self.lib=C.CDLL(str(Path('private/teacher.so').resolve()))
        ptr=C.c_void_p;integer=C.c_int;dbl=C.c_double
        for fn,args,result in [('teacher_open',[C.c_char_p],ptr),('teacher_audio',[ptr,ptr,integer],integer),
            ('teacher_prefix',[ptr,C.c_char_p],integer),('teacher_word',[ptr,C.c_char_p,integer,C.POINTER(dbl),C.POINTER(dbl)],integer),
            ('whisper_free',[ptr],None)]:
            f=getattr(self.lib,fn);f.argtypes=args;f.restype=result
        self.ctx=self.lib.teacher_open(str(weights).encode())
        if not self.ctx:raise RuntimeError('Vulkan initialization')
        self.language=language.encode()
    def audio(self,sig):
        if self.lib.teacher_audio(self.ctx,sig.ctypes.data,len(sig)):raise RuntimeError('encode')
    def text(self,ws):
        if self.lib.teacher_prefix(self.ctx,self.language):raise RuntimeError('prefix')
        past=4;out=[]
        for i,w in enumerate(ws):
            a=C.c_double();b=C.c_double()
            text=' '+(w[:1].upper()+w[1:] if i==0 else w)
            n=self.lib.teacher_word(self.ctx,text.encode(),past,C.byref(a),C.byref(b))
            if n<1:raise ValueError('token count or decode')
            out.append([a.value,b.value]);past+=n
        return out
def run(name,model,lang,mode):
    weights={'heart':Path('private/heart/q5.bin'),'v2':Path('private/whisper-v2/large-v2.bin'),
             'turbo':Path('../../kara-Samsung/.runtime/preparation-perf/models/ggml-large-v3-turbo-q5_0.bin')}[model]
    if model=='turbo' and not weights.exists():
        from _kara_turbo import MODEL
        weights=MODEL
    voice=Path('private/umx')/name/'vocals.wav'; source=Path('private/multilingual')/(name+'-umx')
    folder=Path('private/teacher')/(name+'-'+model);folder.mkdir(parents=True,exist_ok=True)
    identity=[sha(voice),sha(weights),sha(__file__),sha('private/teacher.so'),lang]
    sig=np.frombuffer(subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(voice),'-t','600','-ac','1','-ar','16000','-f','f32le','-'],timeout=90),dtype='<f4')
    tile=10
    by_tile={};lengths={}
    for f in sorted(source.glob('*.json')):
        if mode=='pilot' and f.stem not in ('clean','common','homophone','extra_section','rare'):continue
        d=json.loads(f.read_text());lengths[f.stem]=len(d['rows'])
        for i,(w,r) in enumerate(zip(d['words'],d['rows'],strict=True)):
            if not r:continue
            j=min((len(sig)-1)//(tile*16000),int((r['start']+r['end'])/(2*tile)))
            by_tile.setdefault(j,{}).setdefault(f.stem,[]).append((w,i))
    out={case:[None]*n for case,n in lengths.items()}
    key=identity+[sha(source/(case+'.json')) for case in lengths]
    rt=None;begin=time.monotonic()
    try:
        for j,cases in sorted(by_tile.items()):
            rec=folder/(mode+'-'+str(j)+'.json')
            d=json.loads(rec.read_text()) if rec.exists() else {}
            if d.get('key')!=key:
                if rt is None:rt=Decoder(weights,lang)
                a=max(0,int((j*tile-.65)*16000));b=min(len(sig),int(((j+1)*tile+.65)*16000))
                scores={}
                for condition,x in [('voice',sig[a:b]),('silence',np.zeros(b-a,dtype='f'))]:
                    rt.audio(x);unique={};values={}
                    for case,seq in cases.items():
                        words=tuple(w for w,i in seq)
                        if words not in unique:unique[words]=rt.text(words)
                        values[case]=unique[words]
                    scores[condition]=values
                d=dict(key=key,scores=scores);atomic(rec,d)
            for case,seq in cases.items():
                for (_,i),[vp,vm],[sp,sm] in zip(seq,d['scores']['voice'][case],d['scores']['silence'][case],strict=True):
                    out[case][i]=dict(logp=vp,minimum=vm,information=vp-sp,minimum_difference=vm-sm)
            print('teacher',name,model,j,'/',max(by_tile),flush=True)
        atomic(folder/(mode+'.json'),dict(key=key,rows=out,seconds=time.monotonic()-begin,backend='Vulkan observed'))
    finally:
        if rt:rt.lib.whisper_free(rt.ctx)
if __name__=='__main__':run(*sys.argv[1:])
