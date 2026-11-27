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
    ts,ls=gold(n)
    finite=[(w or ('<unmatchable>',str(i)),a,b) for i,(w,(a,b)) in enumerate(zip(ws,ts,strict=True)) if math.isfinite(a)]
    truth=[(w,a) for w,a,_ in finite];groups=d['groups']
    line_truth=[(tuple(words(line)),t) for line,t in zip(lines,ls.values(),strict=True) if math.isfinite(t)]
    line_pred=[(tuple(v for r in group for v in words(r['text'])),group[0]['start']) for group in groups]
    exact=count_pairs(line_truth,line_pred,.50)
    records=[]
    for stage,rows in [('proposals',d['rows']),('draft',[r for g in groups for r in g])]:
        hyp=[(tuple(words(r['text'])),r['start']) for r in rows]
        pairs,opt,_=align_words([w for w,t in truth],[w for w,t in hyp])
        errors=[abs(truth[i][1]-hyp[j][1])*1000 for i,j in pairs.items()]
        ends=[(rows[j]['end']-finite[i][2])*1000 for i,j in pairs.items() if math.isfinite(finite[i][2])]
        signed=[(hyp[j][1]-truth[i][1])*1000 for i,j in pairs.items()]
        def quant(values,q):return round(float(np.percentile(values,q)),1) if len(values) else None
        counts={f'at{x}':count_pairs(truth,hyp,x/1000) for x in [100,300,500,1000]}
        records.append(dict(case=n,stage=stage,reference_words=len(truth),emitted=len(hyp),**counts,
            lexical_lcs=opt,reference_without_lexical_match=len(truth)-opt,coverage_lexical=round(opt/len(truth),5),
            reference_missed_within_1s=len(truth)-counts['at1000'],unique_end_count=len(ends),
            unique_end_median_ms=quant(np.abs(ends),50),unique_end_p95_ms=quant(np.abs(ends),95),
            unique_signed_start_median_ms=quant(signed,50),unique_signed_end_median_ms=quant(ends,50),
            **{f'unique_end_at{x}':sum(abs(v)<=x+1e-8 for v in ends) for x in (100,300,500,1000)},
            unmatched_at_any_time=len(hyp)-opt,unmatched_within_1s=len(hyp)-counts['at1000'],
            unique_lexical_pairs=len(pairs),unique_median_ms=round(float(np.median(errors)),1) if errors else None,
            unique_p95_ms=round(float(np.percentile(errors,95)),1) if errors else None,
            fragments=len(groups) if stage=='draft' else None,reference_lines=len(lines),exact_lines_at500=exact if stage=='draft' else None,
            disorder=sum(b['start']<a['end'] for a,b in zip(rows,rows[1:]))))
    write_table('free-'+n,records)
if __name__=='__main__':
    for n in sys.argv[1:]:study(n)
