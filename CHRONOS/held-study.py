"""Descriptive, text-conditional test on independently labeled sustained-note recordings."""
import csv,json,subprocess,sys
from pathlib import Path
from common import sha,atomic
import runpy
from verifier_study import corrected
from score import metrics
from evidence import write_table
CASES={'held-de':('de','de','Freifliegen_-_durch.dick.und.duenn'),'held-es':('es','es','Te_Recuerdo_-_Wilson_Way')}
def prep():
    fetch=runpy.run_path('fetch-corpus.py')['fetch']
    for n,(lang,ph,stem) in CASES.items():
        folder=Path('private/held')/n;folder.mkdir(parents=True,exist_ok=True)
        for kind,local in [('subsets/'+lang+'/mp3/'+stem+'.mp3','audio.mp3'),('lyrics/'+stem+'.txt','lyrics.txt')]:
            if not (folder/local).exists():fetch(kind,folder/local)
        recorded=folder/'inputs.json';values={s:sha(folder/s) for s in ('audio.mp3','lyrics.txt')}
        if recorded.exists() and json.loads(recorded.read_text())!=values:raise ValueError('recording identity')
        atomic(recorded,values)
def score():
    fetch=runpy.run_path('fetch-corpus.py')['fetch'];allrows=[]
    from _kara_words import words
    from _kara_reference import align_words
    for n,(lang,ph,stem) in CASES.items():
        folder=Path('private/held')/n
        d=json.loads((Path('private/multilingual')/(n+'-umx')/'clean.json').read_text())
        if d['text_sha']!=sha(folder/'lyrics.txt'):raise ValueError('source mismatch')
        for kind in ('words','lines'):
            if not (folder/(kind+'.csv')).exists():fetch('annotations/'+kind+'/'+stem+'.csv',folder/(kind+'.csv'))
        with (folder/'words.csv').open() as f:truth=[(float(r['word_start']),float(r['word_end'])) for r in csv.DictReader(f)]
        with (folder/'lines.csv').open() as f:ll=list(csv.DictReader(f))
        ref=[];timed={}
        for r in ll:
            timed[len(ref)]=float(r['start_time'])
            ref.extend(tuple(words(w)) for w in r['lyrics_line'].split())
        hyp=[tuple(words(w)) for w in d['words']]
        if len(ref)!=len(truth):raise ValueError('gold words')
        if hyp==ref:ix=list(range(len(hyp)))
        else:
            matches,_,_=align_words(hyp,ref);ix=[matches.get(i) for i in range(len(hyp))]
        rows=[corrected(r) for r in d['rows']]
        catalog=next(r for r in csv.DictReader(open('../../kara-Samsung/.runtime/omega-ii/ctc-heldout/catalogue.csv')) if r['Filepath']==stem+'.mp3')
        allrows.append(dict(case=n,language=lang,style=catalog['Genre'],license=catalog['LicenseType'],model='Huang UMX one-hop',
              source_sha=sha(folder/'audio.mp3'),manual_sha=sha(folder/'words.csv'),lines_sha=sha(folder/'lines.csv'),text_sha=sha(folder/'lyrics.txt'),exact_text=hyp==ref,**metrics(rows,ix,truth,timed)))
    write_table('held-notes',allrows)
if __name__=='__main__':{'prepare':prep,'score':score}[sys.argv[1]]()
