"""Score sparse no-text outputs only after their content-hashed acoustic prediction exists."""
import json,math,sys
from pathlib import Path
import numpy as np
from common import sha
from preliminary import gold
from evidence import write_table
from _kara_words import words
from _kara_reference import align_words

def count_pairs(truth,pred,radius):
    # Optimize one-to-one lexical matches under the requested tolerance.
    # Each reference unit and each emitted observation may count only once.
    matrix=np.zeros(len(pred)+1,dtype=int)
    by={}
    for j,(w,t) in enumerate(pred,1):by.setdefault(w,[]).append((j,t))
    for w,t in truth:
        row=matrix.copy()
        for j,p in by.get(w,()):
            if abs(p-t)<=radius+1e-8:row[j]=max(row[j],1+matrix[j-1])
        matrix=np.maximum.accumulate(row)
    return int(matrix[-1])

def study(n):
    path=Path('private/free')/(n+'.json');d=json.loads(path.read_text())
    if d['policy']!=sha('free-protocol.json'):raise ValueError('free policy changed')
    lines=(Path('private/inputs')/n/'lyrics.txt').read_text().splitlines()
    ws=[tuple(words(w)) for l in lines for w in l.split()]
    ts,ls=gold(n);truth=[(w,a) for w,(a,b) in zip(ws,ts,strict=True) if w and math.isfinite(a)]
    groups=d['groups'];matches={}
    for group in groups:
        surface=tuple(v for r in group for v in words(r['text']))
        for i,line in enumerate(lines):
            if tuple(words(line))==surface:matches.setdefault(i,[]).append(group[0]['start'])
    idx=list(ls);exact=sum(any(abs(t-ls[idx[i]])<=.5 for t in vv) for i,vv in matches.items() if math.isfinite(ls[idx[i]]))
    records=[]
    for stage,rows in [('proposals',d['rows']),('draft',[r for g in groups for r in g])]:
        hyp=[(tuple(words(r['text'])),r['start']) for r in rows]
        pairs,opt,_=align_words([w for w,t in truth],[w for w,t in hyp])
        errors=[abs(truth[i][1]-hyp[j][1])*1000 for i,j in pairs.items()]
        counts={f'at{x}':count_pairs(truth,hyp,x/1000) for x in [100,300,500,1000]}
        records.append(dict(case=n,stage=stage,reference_words=len(truth),emitted=len(hyp),**counts,
            lexical_lcs=opt,unmatched_at_any_time=len(hyp)-opt,unmatched_within_1s=len(hyp)-counts['at1000'],
            unique_lexical_pairs=len(pairs),unique_median_ms=round(float(np.median(errors)),1) if errors else None,
            unique_p95_ms=round(float(np.percentile(errors,95)),1) if errors else None,
            fragments=len(groups) if stage=='draft' else None,reference_lines=len(lines),exact_lines_at500=exact if stage=='draft' else None,
            disorder=sum(b['start']<a['end'] for a,b in zip(rows,rows[1:]))))
    write_table('free-'+n,records)
if __name__=='__main__':
    for n in sys.argv[1:]:study(n)
