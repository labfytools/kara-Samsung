"""Read CHRONOS development evidence; never select on a final split."""
import csv,json,sys
from pathlib import Path
import numpy as np
from score import metrics
from lexical import observed,support

def gold(name):
    case=json.load(open('results/corpus.json'))[name]
    path=Path(case['folder'])
    with (path/'manual.csv').open() as f:
        truth=[(float(r['word_start']),float(r['word_end'])) for r in csv.DictReader(f)]
    lines=(Path('private/inputs')/name/'lyrics.txt').read_text().splitlines()
    return truth,list(np.cumsum([0]+[len(l.split()) for l in lines[:-1]]))
def sweep():
    rows=[]
    for name in ['embers','hila']:
        truth,lines=gold(name)
        for f in (Path('private/multilingual')/(name+'-umx')).glob('*.json'):
            d=json.loads(f.read_text())
            v=json.loads((Path('private/verification')/name/f.name).read_text())
            rec=Path('private/asr')/(name+'-turbo.json')
            h=json.loads(rec.read_text()) if rec.exists() else {}
            flags=support(d['words'],d['rows'],observed(h)) if h.get('complete') else [False]*len(v)
            for im in [-1.,-.5,0.,.5,1.,2.]:
                for marg in [-3.,-2.,-1.,0.]:
                    pred=[r if r and ((b and b['impostor']>=im and r['margin']>=marg) or a) else None for r,b,a in zip(d['rows'],v,flags)]
                    m=metrics(pred,d['index'],truth,lines)
                    rows.append(dict(case=name,control=f.stem,im=im,margin=marg,**m))
    for dims in sorted({(r['im'],r['margin']) for r in rows}):
        group=[r for r in rows if (r['im'],r['margin'])==dims]
        print(dims,[(r['case'],r['at300']) for r in group if r['control']=='clean'],sum(r['false_accepted'] for r in group if r['control'] not in ('homophone','local_near')),sum(r['false_accepted'] for r in group if r['control']=='homophone'))
    with open('results/tuning.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
if __name__=='__main__':sweep()
