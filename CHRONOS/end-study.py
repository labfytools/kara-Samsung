import json,sys
from pathlib import Path
from common import atomic
from endtime import vocal_features,extend
from preliminary import gold
from score import metrics
from policy import HOP
def run(name,freeze=False):
    f=vocal_features(Path('private/umx')/name/'vocals.wav')
    d=json.load(open('private/multilingual/'+name+'-umx/clean.json'))
    rows=[dict(v,start=max(0,v['start']-HOP),end=max(0,v['end']-HOP)) if v else None for v in d['rows']]
    variants={'base':rows}
    options=[tuple(json.load(open('end-protocol.json'))['setting'])] if freeze else [(drop,hang) for drop in (9,15,21) for hang in (3,7,12)]
    for drop,hang in options:variants[f'{drop}_{hang}']=extend(rows,f,drop,hang)
    truth,lines=gold(name)
    result={k:metrics(rr,d['index'],truth,lines) for k,rr in variants.items()}
    atomic(Path('results')/('ends-'+name+'.json'),result)
    print(name,[(k,v['end_median'],v['end_p95']) for k,v in result.items()],flush=True)
if __name__=='__main__':
    for n in sys.argv[2:]:run(n,sys.argv[1]=='frozen')
