"""Search a whole recording per phrase and reconstruct a partial ordered path."""
import bisect,ctypes,json,math,sys
from pathlib import Path
import numpy as np
from common import atomic,sha

def retrieve(grid,labels,words):
    if not labels:return []
    f32=np.ctypeslib.ndpointer(dtype=np.float32,flags='C_CONTIGUOUS')
    i32=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS')
    lib=ctypes.CDLL(str(Path('private/phrase_search.so').resolve()));run=lib.phrase_search
    run.argtypes=[f32,ctypes.c_int32,ctypes.c_int32,i32,ctypes.c_int32,ctypes.c_int32,f32,i32];run.restype=ctypes.c_int
    scores=np.empty(len(grid),dtype='f');begins=np.empty(len(grid),dtype='i')
    rc=run(grid,len(grid),grid.shape[1],np.asarray(labels,dtype='i'),len(labels),min(2000,int((8+1.4*words)/(768/22050))),scores,begins)
    if rc:raise ValueError('phrase kernel status '+str(rc))
    return distinct(scores,begins)

def distinct(scores,begins):
    selected=[]
    for b in np.argsort(-scores,kind='stable'):
        if not np.isfinite(scores[b]):break
        a=int(begins[b]);end=int(b)+1
        # Retain distinct localizations, not 48 variants of the same ending.
        if any(max(0,min(end,y)-max(a,x))>.55*min(end-a,y-x) for x,y,_ in selected):continue
        selected.append((a,end,float(scores[b])))
        if len(selected)==48:break
    return selected

def path(candidates,lengths,cut):
    ends=sorted({b for group in candidates for a,b,s in group})
    tree=[(0.,-1)]*(len(ends)+1);nodes=[]
    for i,group in enumerate(candidates):
        updates=[]
        for a,b,s in group:
            reward=(s-cut)*math.sqrt(lengths[i])
            if reward<=0:continue
            j=bisect.bisect_right(ends,a);best=(0.,-1)
            while j:
                best=max(best,tree[j]);j-=j&-j
            nodes.append((best[1],i,a,b,s));updates.append((bisect.bisect_left(ends,b)+1,(best[0]+reward,len(nodes)-1)))
        for j,item in updates:
            while j<len(tree):tree[j]=max(tree[j],item);j+=j&-j
    out=[None]*len(candidates);index=max(tree)[1]
    while index>=0:index,i,a,b,s=nodes[index];out[i]=(a,b,s)
    return out

def run(n,lang,search=retrieve,root='private/phrase-paths',controls=None):
    from multilingual import ROOT,verify,phonemizer,decode,emissions,HOP
    from evaluate import line_shape
    verify();sys.path.insert(0,str(ROOT.resolve()))
    phone=phonemizer(lang);plan=json.loads(Path('phrase-design.json').read_text())
    folder=Path('private/multilingual')/(n+'-umx');source=Path('private/huang-cache')/(n+'-umx.npy')
    voice=Path('private/umx')/n/'vocals.wav'
    receipt=source.with_suffix('.json')
    if receipt.exists():
        meta=json.loads(receipt.read_text())
        if sha(source)!=meta['array_sha'] or sha(voice)!=meta['signature'][0]:raise ValueError('acoustic identity')
        lp=np.load(source)
    else:
        # Early development caches predate durable array receipts. Compute
        # these emissions again from the exact separated audio, without
        # rewriting outputs used in frozen experiments.
        lp=emissions(voice)
    grid=np.ascontiguousarray(lp-lp.max(axis=1,keepdims=True))
    grid[:,71]=np.maximum(grid[:,69],grid[:,71])
    original=[x.split() for x in (Path('private/inputs')/n/'lyrics.txt').read_text().splitlines()]
    dest=Path(root)/n;dest.mkdir(parents=True,exist_ok=True)
    lookup={};local={}
    for file in sorted(folder.glob('*.json')):
        if controls is not None and file.stem not in controls:continue
        d=json.loads(file.read_text());lines=line_shape(original,d['words'],d['index'])
        candidates=[];lengths=[]
        for line in lines:
            key=tuple(line)
            if key not in lookup:
                labels=[]
                for w in line:
                    phones=phone(w)
                    if phones:
                        if labels:labels.append(69)
                        labels.extend(i for p,i in phones)
                lookup[key]=(search(grid,labels,len(line)),len(labels))
            options,length=lookup[key];candidates.append(options);lengths.append(length)
        variants={}
        for cut in plan['thresholds']:
            intervals=path(candidates,lengths,cut);rows=[]
            for words_found,where in zip(lines,intervals):
                if where is None:rows.extend([None]*len(words_found));continue
                a,b,score=where;key=(tuple(words_found),a,b)
                if key not in local:
                    # Re-decode only the acoustic substring. Adjacent paths
                    # cannot overlap and the same one-hop shift applies to all.
                    decoded=decode(lp[a:b],words_found,phone)
                    local[key]=[dict(r,start=max(0.,r['start']+(a-1)*HOP),end=max(0.,r['end']+(a-1)*HOP),
                        phones=[[p,max(0.,t+(a-1)*HOP)] for p,t in r['phones']]) if r else None for r in decoded]
                rows.extend(local[key])
            variants[str(cut)]=dict(rows=rows,intervals=intervals)
        atomic(dest/file.name,dict(variants=variants,index=d['index'],lengths=list(map(len,lines)),input_sha=sha(file),design=sha('phrase-design.json')))
        print('Phrases',n,file.stem,'distinctes',len(lookup),flush=True)
if __name__=='__main__':run(*sys.argv[1:])
