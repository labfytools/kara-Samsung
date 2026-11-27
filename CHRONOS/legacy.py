"""Re-evaluate the established phonetic CTC path with all annotated units."""
import json,sys,unicodedata
from pathlib import Path
import numpy as np
from _kara_ctc import viterbi
from common import atomic
from multilingual import phonemizer,ROOT,verify
from trials import controls
def represent(ph,vocabulary):
    out=[]
    for symbol,_ in ph:
        s=unicodedata.normalize('NFC',symbol).replace('ˈ','').replace('ˌ','').replace('͡','').replace('͜','')
        if s in vocabulary:
            out.append(vocabulary[s]);continue
        paths={0:[]}
        for a in range(len(s)):
            if a not in paths:continue
            for b in range(a+1,len(s)+1):
                if s[a:b] in vocabulary:
                    option=paths[a]+[vocabulary[s[a:b]]]
                    if b not in paths or len(option)<len(paths[b]):paths[b]=option
        if len(s) not in paths:return []
        out.extend(paths[len(s)])
    return out
def main(name,lang,cache):
    verify();sys.path.insert(0,str(ROOT.resolve()))
    v=json.loads((Path.home()/'.local/share/kara/models/wav2vec2-phoneme-int8/vocab.json').read_text())
    lp=np.load(Path('private/phone-cache')/(cache+'.npy'))
    ph=phonemizer(lang);p=Path('private/legacy')/cache;p.mkdir(parents=True,exist_ok=True)
    for key,ws,ids in controls([l.split() for l in (Path('private/inputs')/name/'lyrics.txt').read_text().splitlines()]):
        g=[represent(ph(w),v) for w in ws];flat=[x for w in g for x in w]
        spans=viterbi(lp,flat,v['<pad>']);k=0;rows=[]
        for w in g:
            if not w:rows.append(None);continue
            s=spans[k][-1]*.02+.0025;e=spans[k+len(w)-1][0]*.02+.0225
            rows.append(dict(start=s,end=e));k+=len(w)
        atomic(p/(key+'.json'),dict(rows=rows,index=ids))
if __name__=='__main__':main(*sys.argv[1:])
