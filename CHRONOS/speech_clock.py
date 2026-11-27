"""Project the existing 20-ms speech CTC alignment and retain phone-level support."""
import json,sys
from pathlib import Path
import numpy as np
from _kara_ctc import viterbi
from common import atomic,sha
from legacy import represent
from multilingual import phonemizer,ROOT,verify

def extract(cache,text,lang):
    verify();sys.path.insert(0,str(ROOT.resolve()))
    model=Path.home()/'.local/share/kara/models/wav2vec2-phoneme-int8/vocab.json'
    v=json.loads(model.read_text()); ph=phonemizer(lang)
    audio=Path('private/phone-cache')/(cache+'.npy'); receipt=audio.with_suffix('.json')
    key=[sha(audio),sha(text),sha(model),sha(__file__),lang]
    if json.loads(receipt.read_text())['key'][-1]!=key[0]:raise ValueError('speech emissions identity')
    dest=Path('private/speech-clock');dest.mkdir(exist_ok=True);path=dest/(cache+'.json')
    if path.exists() and json.loads(path.read_text())['key']==key:return
    lp=np.load(audio);tokens=text.read_text(encoding='utf-8-sig').split()
    labels=[represent(ph(w),v) for w in tokens];flat=[p for word in labels for p in word]
    try:spans=viterbi(lp,flat,v['<pad>'])
    except ValueError as error:
        if str(error) not in {'Référence CTC hors limites','Aucun chemin CTC complet'}:raise
        atomic(path,dict(key=key,rows=[None]*len(labels)));return
    peaks=lp.max(axis=1);k=0;rows=[]
    for word in labels:
        if not word:rows.append(None);continue
        support=[];times=[]
        for phone in word:
            frames=np.asarray(spans[k]);scores=lp[frames,phone]-peaks[frames]
            support.append(float(scores.max()));times.append(float(frames[-1]*.02+.0025));k+=1
        start=times[0];end=spans[k-1][0]*.02+.0225
        rows.append(dict(start=start,end=end,phone_margins=support) if end>start else None)
    atomic(path,dict(key=key,rows=rows))
if __name__=='__main__':extract(sys.argv[1],Path(sys.argv[2]),sys.argv[3])
