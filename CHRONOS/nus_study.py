"""Compare actually annotated phone boundaries on a research-only pair of solo performances."""
import hashlib,json,sys
from pathlib import Path
from common import atomic,sha
from evidence import write_table
from score import metrics

ROOT=Path('private/nus')
PLAN=json.loads(Path('nus-design.json').read_text())
IPA=dict(aa='ɑː',ae='æ',ah='ʌ',ao='ɔː',ay='aɪ',eh='ɛ',er='ɚ',ey='eɪ',g='ɡ',hh='h',
         ih='ɪ',iy='iː',ng='ŋ',ow='oʊ',r='ɹ',uh='ʊ',uw='uː',y='j')
def destination(f):
    parts=f.split('/')
    if len(parts)==4:return ROOT/('nus-'+parts[1].lower())/('source.'+parts[-1].split('.')[-1])
    return ROOT/parts[-1]
def prepare():
    import requests
    url='https://huggingface.co/datasets/'+PLAN['repository']+'/resolve/'+PLAN['revision']+'/'
    for f,expected in PLAN['files'].items():
        dst=destination(f);dst.parent.mkdir(exist_ok=True,parents=True)
        def check(p):
            if p.stat().st_size!=expected['size']:raise ValueError('size '+f)
            if expected['sha256']:
                if sha(p)!=expected['sha256']:raise ValueError('wav hash '+f)
            else:
                data=p.read_bytes()
                if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=expected['git_blob']:raise ValueError('blob '+f)
        if dst.exists():check(dst);continue
        r=requests.get(url+f,timeout=30);r.raise_for_status()
        tmp=dst.with_suffix(dst.suffix+'.part');tmp.write_bytes(r.content);check(tmp);tmp.replace(dst)
    for name in PLAN['recordings']:
        root=ROOT/name
        # Suppress even the number and placement of annotated silence intervals.
        sequence=[l.split()[2] for l in (root/'source.txt').read_text().splitlines() if l.strip() and l.split()[2] not in ('sil','sp')]
        atomic(root/'phones.json',sequence)

def predict(name,kind):
    import numpy as np
    from _kara_ctc import viterbi
    root=ROOT/name;audio=root/'source.wav';sequence=json.loads((root/'phones.json').read_text())
    # Only the symbolic pronunciation sequence is accepted. The manual tier
    # is read by the scoring stage and cannot determine search windows.
    symbols=[IPA.get(s,s) for s in sequence]
    if kind=='singing':
        from multilingual import emissions,ROOT as huang,HOP,verify
        verify();sys.path.insert(0,str(huang.resolve()))
        from utils import phone2int
        lp=emissions(audio);vocab=phone2int;blank=71;hop=HOP;offset=-HOP
        labels=[vocab[p] for p in symbols]
    elif kind=='speech':
        from legacy import represent
        v=Path.home()/'.local/share/kara/models/wav2vec2-phoneme-int8/vocab.json'
        vocab=json.loads(v.read_text());blank=vocab['<pad>'];hop=.02;offset=.0025
        cached=Path('private/phone-cache')/(name+'.npy')
        key=json.loads(cached.with_suffix('.json').read_text())['key']
        if key[0]!=sha(audio) or key[-1]!=sha(cached):raise ValueError('speech emissions')
        lp=np.load(cached,allow_pickle=False)
        # Maintain one output slot per annotated sound if the inventory needs
        # multiple symbols to approximate it.
        inventories=[represent([(p,0)],vocab) for p in symbols]
        if not all(inventories):raise ValueError('unmapped phone')
        labels=[index for seq in inventories for index in seq]
    else:raise ValueError(kind)
    if kind=='singing':inventories=[[i] for i in labels]
    spans=viterbi(lp,labels,blank);rows=[];i=0
    for sub in inventories:
        start=max(0.,spans[i][-1]*hop+offset)
        end=(spans[i+len(sub)-1][0]+1)*hop+offset
        rows.append(dict(start=start,end=end) if end>start else None);i+=len(sub)
    atomic(root/(kind+'.json'),dict(source=sha(audio),sequence=sha(root/'phones.json'),rows=rows))
def score():
    predictions=[]
    for name in PLAN['recordings']:
        root=ROOT/name;ref=[l.split() for l in (root/'source.txt').read_text().splitlines() if l.strip()]
        kept=[(a,b,p) for a,b,p in ref if p not in ('sil','sp')]
        truth=[(float(a),float(b)) for a,b,p in kept]
        for kind in ('singing','speech'):
            f=root/(kind+'.json');d=json.loads(f.read_text())
            if d['source']!=sha(root/'source.wav') or d['sequence']!=sha(root/'phones.json'):raise ValueError('identity')
            m=metrics(d['rows'],list(range(len(truth))),truth,[])
            predictions.append(dict(case=name,clock=kind,unit='phone lexical',annotated_silences_excluded=len(ref)-len(kept),
                reference_sha=sha(root/'source.txt'),prediction_sha=sha(f),**m))
    write_table('manual-phones',predictions)
if __name__=='__main__':
    if sys.argv[1]=='prepare':prepare()
    elif sys.argv[1]=='score':score()
    else:predict(*sys.argv[1:])
