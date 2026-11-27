import json,sys
from pathlib import Path
from common import atomic,sha
from verifier_study import corrected
from preliminary import gold
from score import metrics
from evidence import write_table

def results(n):
    out=[]
    for tier in ('umx','demucs','ft'):
        f=Path('private/multilingual')/(n+'-'+tier)/'clean.json';d=json.loads(f.read_text())
        if sha(Path('private/inputs')/n/'lyrics.txt')!=d['text_sha']:raise ValueError('evaluation text changed')
        out.append(dict(case=n,method=tier,**metrics([corrected(r) for r in d['rows']],d['index'],*gold(n))))
    write_table('separator-'+n,out);return out
def freeze():
    gains={n:(r:=results(n))[2]['at300']-r[1]['at300'] for n in ['embers','hila']}
    rec=dict(gains=gains,promoted=min(gains.values())>=-2 and max(gains.values())>0,design=sha('ft-design.json'))
    atomic(Path('results/separator-selection.json'),rec);print(rec)
if __name__=='__main__':
    if sys.argv[1]=='fit':freeze()
    else:
        for n in sys.argv[1:]:results(n)
