"""Evaluate the English singing HuBERT head on fixed audio tiles and a complete untimed sequence."""
import json,re,subprocess,sys,time
from pathlib import Path
import numpy as np
from common import sha,atomic
from score import metrics
from evidence import write_table
PLAN=json.loads(Path('hfa-design.json').read_text())
FOLDER=Path('private/hfa')
def inputs(name):
    if name.startswith('nus-'):
        src=Path('private/nus')/name
        return src/'source.wav',src/'phones.json'
    return Path('private/umx')/name/'vocals.wav',Path('private/inputs')/name/'lyrics.txt'

def phone_groups(name,path,units=None):
    if name.startswith('nus-'):
        tokens=json.loads(path.read_text());return [[t.upper()] for t in tokens]
    from _kara_words import words
    dictionary={}
    with Path('private/schufo/cmu-cmudict.dict').open() as reader:
        for line in reader:
            tok,*ph=line.split()
            if '(' not in tok:dictionary.setdefault(tok.lower(),[re.sub('[012]','',s) for s in ph if not s.startswith('#')])
    groups=[]
    for unit in path.read_text(encoding='utf-8-sig').split() if units is None else units:
        normalized=words(unit)
        parts=[dictionary.get(w,[]) for w in normalized]
        groups.append([phone for group in parts for phone in group] if parts and all(parts) else [])
    return groups

def emissions(name,audio):
    import torch,torchaudio
    from transformers import HubertModel,HubertConfig
    from networks.layer.backbone.unet import UNetBackbone
    from networks.layer.block.resnet_block import AttentionResidualBasicBlock
    from networks.layer.scaling.stride_conv import DownSampling,UpSampling
    from networks.layer.fusion.curves_fusion import PowerCurveEdgeFusion
    from tools.curves_chronos import get_curves
    torch.set_num_threads(2);torch.set_num_interop_threads(1)
    ck=torch.load(FOLDER/'hfa.ckpt',weights_only=True,map_location='cpu',mmap=True);v=ck['hyper_parameters']['vocab']
    a=ck['hyper_parameters']['config']['fa_arg'];dim=a['hidden_dims']
    weights=ck['state_dict']
    layers=dict(backbone=UNetBackbone(input_dims=768,output_dims=dim,hidden_dims=dim,block=AttentionResidualBasicBlock,
        down_sampling=DownSampling,up_sampling=UpSampling,**{k:a[k] for k in ['down_sampling_factor','down_sampling_times','channels_scaleup_factor','dropout']}),
        head=torch.nn.Conv1d(dim,weights['head.weight'].shape[0],1),
        curves_edge_fusion=PowerCurveEdgeFusion(feature_dim=dim,hidden_dim=64,dropout=a['curves_attention_dropout']))
    for prefix,layer in layers.items():
        selected={k[len(prefix)+1:]:t for k,t in weights.items() if k.startswith(prefix+'.')}
        if prefix=='backbone':
            from hfa_keys import load_backbone
            proof=load_backbone(layer,selected,AttentionResidualBasicBlock)
            print('HuBERT backbone verified',proof,flush=True)
        else:layer.load_state_dict(selected,strict=True)
        layer.eval()
    # Reuse the native local HF loader; encoder files are content-pinned,
    # local-only, and no remote Python or pickle globals are enabled.
    config=HubertConfig.from_pretrained(FOLDER/'hubert',local_files_only=True)
    enc=HubertModel.from_pretrained(FOLDER/'hubert',config=config,local_files_only=True,use_safetensors=False).eval()
    raw=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-threads','1','-i',str(audio),'-t','600','-ac','1','-ar','44100','-f','f32le','-'],timeout=80)
    sig=torch.from_numpy(np.frombuffer(raw,dtype='<f4').copy());T=len(sig)//441
    if not 1<T<60000:raise ValueError('audio range')
    out=[];vocab={k:i for k,i in v.items() if isinstance(i,int) and k.isalpha()}
    if len(vocab)!=40 or vocab.get('SP')!=0:raise ValueError('unexpected ARPAbet inventory')
    with torch.inference_mode():
        for i in range(0,T,1600):
            lo=max(0,i-200);end=min(i+1600,T);hi=min(T,end+200)
            wave=sig[lo*441:hi*441];count=hi-lo
            x=torchaudio.functional.resample(wave,44100,16000)
            hidden=enc(x[None]).last_hidden_state
            index=torch.round(.5*torch.arange(count+1)).long().clamp(max=hidden.shape[1]-1)
            feat=hidden[:,index,:].transpose(1,2).half().float();encoded=layers['backbone'](feat)
            y=layers['head'](encoded)
            power=get_curves(wave,count+1,882,441)
            edge=y[:,0,:]+layers['curves_edge_fusion'](encoded,power).squeeze(1)
            out.append(torch.cat([edge[:,None],y[:,1:]],dim=1)[0,:,i-lo:end-lo].numpy().copy())
    return np.concatenate(out,axis=1),vocab

def paths(y,v,groups):
    from scipy.special import log_softmax
    from _kara_ctc import viterbi
    from tools.decoder_chronos import AlignmentDecoder
    idx=[i for i,q in enumerate(groups) if q and all(ph in v for ph in q)]
    seq=[v[ph] for i in idx for ph in groups[i]]
    dp=log_softmax(np.concatenate([y[1:2],y[3:]],axis=0),axis=0).T.copy()
    spans=viterbi(dp,seq,0);tiers={};ctc=[None]*len(groups);p=0
    for i in idx:
        units=groups[i];ctc[i]=dict(start=spans[p][-1]*.01,end=(spans[p+len(units)-1][0]+1)*.01,
             phones=[[q,spans[j][-1]*.01] for j,q in enumerate(units,p)]);p+=len(units)
    tiers['CTC']=ctc
    ph=['SP'];which=[-1]
    for i in idx:
        ph.extend(groups[i]+['SP']);which.extend([i]*len(groups[i])+[-1])
    # The released upstream decoder can skip the inserted SP states.
    # No annotation or previously predicted word time enters this path.
    if len(ph)*y.shape[1]>80_000_000:raise ValueError('frame decoder working set')
    native=AlignmentDecoder({'vocab':v,'vocab_size':len(v)},44100,441)
    result,_=native.decode(y[None,2:,:],y[None,0,:],y.shape[1]*.01,ph,[str(i) for i in range(len(groups))],which)
    edge=[None]*len(groups)
    for word in result:
        i=int(word.text)
        edge[i]=dict(start=float(word.start),end=float(word.end),phones=[[p.text,float(p.start)] for p in word.phonemes])
    tiers['frame_edge']=edge
    return tiers,len(idx)

def predict(name):
    import numpy as np
    from _kara_ctc import viterbi
    from scipy.special import log_softmax
    sys.path.insert(0,str(Path('private/hfa-upstream').resolve()))
    from tools.decoder_chronos import AlignmentDecoder
    audio,text=inputs(name)
    signature=[sha(audio),sha(text),sha('hfa-design.json'),sha(__file__),sha('private/schufo/cmu-cmudict.dict'),sha('hfa_keys.py')]
    folder=FOLDER/name;folder.mkdir(exist_ok=True);file=folder/'prediction.json';cache=folder/'logits.npy';receipt=folder/'features.json'
    if file.exists() and json.loads(file.read_text())['signature']==signature:return
    start=time.monotonic();net_id=[signature[0],signature[2],signature[3]]
    if cache.exists() and receipt.exists() and (saved:=json.loads(receipt.read_text()))['key']==net_id+[sha(cache)]:
        y=np.load(cache);v=saved['vocab']
    else:
        y,v=emissions(name,audio)
        tmp=cache.with_suffix('.tmp')
        with tmp.open('wb') as stream:np.save(stream,y)
        tmp.replace(cache);atomic(receipt,dict(key=net_id+[sha(cache)],vocab=v))
    groups=phone_groups(name,text)
    tiers,known=paths(y,v,groups)
    atomic(file,dict(name=name,signature=signature,words=len(groups),known_units=known,tiers=tiers,seconds=time.monotonic()-start))
def score(name):
    from preliminary import gold
    from verifier_study import corrected
    if name.startswith('nus-'):
        rows=[l.split() for l in (Path('private/nus')/name/'source.txt').read_text().splitlines() if l.strip()]
        truth=[(float(a),float(b)) for a,b,p in rows if p not in ('sil','sp')];lines={}
    else:truth,lines=gold(name)
    pred=json.loads((FOLDER/name/'prediction.json').read_text());tiers=pred['tiers']
    if not name.startswith('nus-'):
        huang=json.loads((Path('private/multilingual')/(name+'-umx')/'clean.json').read_text())
        tiers['huang']=[corrected(r) for r in huang['rows']]
    # The shared HFA pass supplies its two decoder tiers. Huang is a cached
    # comparator and has a separate timing receipt and phone inventory.
    measure=[dict(case=name,method=k,known_input_units=pred['known_units'] if k!='huang' else None,
                  inference_decode_s=round(pred['seconds'],2) if k!='huang' else None,
                  prediction_implementation=pred['signature'][3] if k!='huang' else None,
                  **metrics(rows,list(range(len(rows))),truth,lines)) for k,rows in tiers.items()]
    write_table('hfa-'+name,measure);return measure

def negatives(name):
    from preliminary import gold
    sys.path.insert(0,str(Path('private/hfa-upstream').resolve()))
    audio,text=inputs(name);folder=FOLDER/name;meta=json.loads((folder/'features.json').read_text())
    f=folder/'logits.npy'
    if meta['key'][-1]!=sha(f) or meta['key'][0]!=sha(audio):raise ValueError('feature source')
    y=np.load(f);rows=[]
    # Four controlled edits exercise acoustic timing when known words are incorrect.
    for corruption in ('common','homophone','repeat','omit'):
        source=Path('private/multilingual')/(name+'-umx')/(corruption+'.json')
        edit=json.loads(source.read_text())
        if edit['text_sha']!=sha(text):raise ValueError('control source')
        tiers,_=paths(y,meta['vocab'],phone_groups(name,text,units=edit['words']))
        for k,values in tiers.items():
            rows.append(dict(case=name,control=corruption,method=k,**metrics(values,edit['index'],*gold(name))))
    write_table('hfa-negatives-'+name,rows)

def freeze():
    fitting={n:{r['method']:r for r in score(n)} for n in PLAN['development']}
    ok=[]
    for k in ('CTC','frame_edge'):
        gains=[d[k]['at300']-d['huang']['at300'] for d in fitting.values()]
        if max(gains)>0 and all(d[k]['at300']+d[k]['total']*.05>=d['huang']['at300'] for d in fitting.values()):ok.append(k)
    atomic(Path('results/hfa-selection.json'),dict(eligible=ok,design=sha('hfa-design.json'),implementation=sha(__file__)))
if __name__=='__main__':
    if sys.argv[1]=='predict':predict(sys.argv[2])
    elif sys.argv[1]=='negatives':negatives(sys.argv[2])
    elif sys.argv[1]=='fit':freeze()
    else:score(sys.argv[2])
