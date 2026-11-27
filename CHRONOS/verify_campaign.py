"""Check completed measurements and recording splits, without running an acoustic model."""
import collections
import json
from pathlib import Path
from common import atomic,sha

def read(path):
    return json.loads(Path(path).read_text())

def require(ok, message):
    if not ok:raise ValueError(message)

def validate_counts(r):
    limits=[r['at100'],r['at300'],r['at500'],r['at1000'],r['aligned'],r['total']]
    require(limits==sorted(limits) and limits[0]>=0,'word counts '+str(limits))
    require(r['aligned']+r['unlocated']==r['total'],'reference denominator')
    require(0<=r['line500']<=r['lines'],'line counts')
    require(0<=r['false_accepted']<=r['fake'],'negative denominator')
    require(r['input_refused']+r['input_accepted']==r['input_words'],'input denominator')
    if r['complete_lines'] is not None:
        require(0<=r['complete_at500']<=r['complete_lines']<=r['lines'],'export counts')
        require(r['disorder']==0,'nonmonotone display candidate')

def main():
    rows=read('results/comparisons.json')
    controls=read('results/all-controls.json')
    expected=[
        ('A-final',read('protocol.json')['final'],{'supported','proposal','lexical_only','umx_raw','demucs_raw'}),
        ('B-final',read('second-cohort.json')['new_validation'],{'teacher','forced'}),
        ('C-final',read('joint-design.json')['new_validation'],{'teacher','joint','forced'}),
        ('P-final',read('phrase-design.json')['new_validation'],{'forced','-20'})]
    ids=[n for _,cohort,_ in expected for n in cohort]
    sealed=read('sealed-design.json')['recordings']
    ids+=list(sealed)
    catalog=read('results/catalogue.json')
    require(len({catalog[n]['Artist'].casefold() for n in ids})==len(ids),'reserved artist repeated')
    groups=collections.defaultdict(list)
    for r in controls:groups[r['cohort'],r['case'],r['method']].append(r)
    for row in rows:
        validate_counts(row)
        subset=groups[row['cohort'],row['case'],row['method']]
        require(len({r['control'] for r in subset})==len(subset)==11,'adversarial controls')
        require(sum(r['false_accepted'] for r in subset)==row['negative_accepted'],'aggregated negatives')
    for cohort,names,methods in expected:
        for n in names:
            actual={r['method'] for r in rows if r['case']==n and r['cohort']==cohort}
            require(methods<=actual,'missing '+cohort+' '+n+' '+str(methods-actual))
    signed=read('results/sealed.json')
    require({(r['case'],r['method']) for r in signed}=={(n,m) for n in sealed for m in ('support','teacher')},'sealed cases')
    for r in signed:
        validate_counts(dict(r,complete_lines=r['exported'],complete_at500=r['exported_line500']))
    audit=read('results/local-audit.json')
    require(not audit['failed_identities'],'recording changed')
    outputs=['comparisons','all-controls','per-recording','by-genre-language','negative-controls','evidence-bands',
             'by-vocal-condition','recording-conditions','downstream-edits','ends-pooled','mix-comparison','sealed','held-notes']
    for source in outputs:require(len(read('results/'+source+'.json'))>0,'empty '+source)
    atomic(Path('results/verification.json'),dict(registered_artists=len(ids),clean_rows=len(rows),adversarial_rows=len(controls),
        checks='cardinalités, indépendance des artistes réservés, 11 contrôles par méthode, ordre, dénominateurs, export, empreintes',
        sha256={s:sha('results/'+s+'.json') for s in outputs}))
if __name__=='__main__':main()
