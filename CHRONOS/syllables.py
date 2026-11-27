"""Independent a cappella diagnostic using the untimed CSD syllable sequence."""
import csv,json,sys,time
from pathlib import Path
from common import sha,atomic
from multilingual import ROOT,verify,decode,emissions,HOP
from score import metrics

# CSD romanization to published IPA and the nearest available Huang category.
# Diphthong ɔɪ is represented by both phones; ɒ is approximated by ɑː.
IPA={'g':'ɡ','r':'ɹ','j':'dʒ','zh':'ʒ','ch':'tʃ','sh':'ʃ','th':'θ','dh':'ð','ng':'ŋ','y':'j',
     'ae':'æ','ei':'eɪ','e':'e','ii':'iː','i':'ɪ','ai':'aɪ','a':'ɑː','ou':'oʊ','u':'ʊ','ao':'ʌ',
     'uu':'uː','oi':'ɔ ɪ','au':'aʊ','eo':'ə','er':'ɚ','oo':'ɔː'}
def run(name):
    verify();sys.path.insert(0,str(ROOT.resolve()))
    from utils import phone2int
    d=Path('private/csd')/name
    origin=json.loads((d/'origin.json').read_text())
    for f,h in origin['hashes'].items():
        if sha(d/f)!=h:raise ValueError('CSD integrity')
    def phones(syll):
        labels=[label for p in syll.split('_') for label in IPA.get(p,p).split()]
        return [(label,phone2int[label]) for label in labels]
    sylls=(d/'txt.txt').read_text().split()
    start=time.monotonic()
    lp=emissions(d/'wav.wav')
    proposal=decode(lp,sylls,phones)
    corrected=[dict(start=max(0,r['start']-HOP),end=max(0,r['end']-HOP)) if r else None for r in proposal]
    atomic(d/'predictions.json',dict(rows=corrected,input_sha=sha(d/'txt.txt')))
    # CSD boundaries are score/note proxies for syllables. There is no
    # manual per-phoneme onset or word-end tier in this diagnostic.
    with (d/'csv.csv').open() as stream:annot=list(csv.DictReader(stream))
    if [r['syllable'] for r in annot]!=sylls:raise ValueError('cannot identify scoring tier')
    truth=[(float(r['start']),float(r['end'])) for r in annot]
    result=dict(case=name,measure='syllable versus score onset',backend='torch CPU',seconds=time.monotonic()-start,
                manifest=origin,**metrics(corrected,list(range(len(sylls))),truth,[]))
    atomic(Path('results')/('syllables-'+name+'.json'),result)
    print(name,result['at300'],len(sylls),'syllables',flush=True)
if __name__=='__main__':
    for name in sys.argv[1:]:run(name)
