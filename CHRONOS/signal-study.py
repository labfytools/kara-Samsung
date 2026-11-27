"""Pair the same words across separating front ends and compare measured releases."""
import json,sys,math
from pathlib import Path
import numpy as np
from common import atomic,sha
from verifier_study import corrected
from preliminary import gold
from score import metrics
from evidence import write_table
from endtime import vocal_features,extend
def main(kind,names):
    results=[];samples={'pulse':[],'vocal':[]};details={}
    for n in names:
        truth,lines=gold(n);src=Path('private/multilingual')
        if kind=='mix':
            for method in ('mix','umx','demucs'):
                path=src/(n+'-'+method)/'clean.json'
                if not path.exists():continue
                d=json.loads(path.read_text());rows=[corrected(r) for r in d['rows']]
                results.append(dict(case=n,method=method,**metrics(rows,d['index'],truth,lines)))
        else:
            path=src/(n+'-umx')/'clean.json';d=json.loads(path.read_text())
            base=[corrected(r) for r in d['rows']]
            ft=vocal_features(Path('private/umx')/n/'vocals.wav')
            amended=extend(base,ft,*json.loads(Path('end-protocol.json').read_text())['setting'])
            folder=Path('private/end-tiers');folder.mkdir(exist_ok=True)
            atomic(folder/(n+'.json'),dict(rows=amended,source=sha(path),policy=sha('end-protocol.json')))
            for method,rows in [('pulse',base),('vocal',amended)]:
                metrics_for_track=metrics(rows,d['index'],truth,lines)
                results.append(dict(case=n,method=method,**metrics_for_track))
                samples[method].extend((r['end']-b)*1000 for r,(a,b) in zip(rows,truth) if r and math.isfinite(a) and math.isfinite(b))
    if kind=='ends':
        for k,errors in samples.items():
            array=np.array(errors);a=np.abs(array)
            details[k]=dict(scored=len(a),absolute_median_ms=float(np.median(a)),absolute_p95_ms=float(np.percentile(a,95)),
                signed_median_ms=float(np.median(array)),at100=int(sum(a<=100)),at300=int(sum(a<=300)),at500=int(sum(a<=500)))
        atomic(Path('results/ends-pooled.json'),details)
    write_table('mix-comparison' if kind=='mix' else 'ends-comparison',results)
if __name__=='__main__':main(sys.argv[1],sys.argv[2:])
