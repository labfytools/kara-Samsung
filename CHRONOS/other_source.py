"""Whole-recording mismatch, keeping ambiguous shared words out of the absence truth."""
import ast,json,sys
from pathlib import Path
import numpy as np
from common import sha,atomic
from lexical import observed
from _kara_words import words as normalized
from counterfactual import scores
from policy import decide
from multilingual import decode,phonemizer,verify,ROOT,HOP
def run(name,other,lang):
    verify();sys.path.insert(0,str(ROOT.resolve()))
    from utils import phone2int
    ph=phonemizer(lang)
    f=Path('private/inputs')/other/'lyrics.txt'
    lines=[l.split() for l in f.read_text().splitlines() if l.strip()]
    ws=[w for l in lines for w in l]
    sources={};contrast={}
    for mode in ('umx','demucs'):
        p=Path('private/huang-cache')/(name+'-'+mode+'.npy')
        if not p.exists():continue
        lp=np.load(p);sources[mode]=decode(lp,ws,ph);contrast[mode]=scores(lp,sources[mode],phone2int,HOP)
    asr=json.loads(Path('private/asr',name+'-turbo.json').read_text())
    obs=decide(lines,sources['umx'],sources.get('demucs'),observed(asr),contrast)
    out=Path('private/foreign');out.mkdir(exist_ok=True)
    atomic(out/(name+'-'+other+'.json'),dict(proposals=obs,candidate_sha=sha(f),words=ws))
    # Terms present in both transcriptions may genuinely occur; count only
    # normalized forms absent from the recording's reference as negatives.
    canonical=set(normalized(Path('private/inputs',name,'lyrics.txt').read_text()))
    missing=[bool(set(normalized(w))-canonical) for w in ws]
    ok=[bool(v and (v['lexical'] or v['acoustic'])) for v in obs];start=0;complete=0
    for line in lines:
        complete+=int(all(ok[start:start+len(line)]));start+=len(line)
    atomic(Path('results')/('foreign-'+name+'.json'),dict(case=name,wrong_lyrics_from=other,candidate_sha=sha(f),
        total=len(ws),accepted=sum(ok),lexically_absent=sum(missing),absent_accepted=sum(a and b for a,b in zip(ok,missing)),
        lines=len(lines),complete_exportable_lines=complete,policy=sha('protocol.json')))
if __name__=='__main__':run(*sys.argv[1:])
