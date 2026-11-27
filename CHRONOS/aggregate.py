"""Pool counts and individual errors over the registered final recordings."""
import json,math
from collections import defaultdict
from pathlib import Path
import numpy as np
from common import atomic
from evidence import write_table
from preliminary import gold

def q(x,p):
    return round(float(np.percentile(x,p)),1) if len(x) else None

def main():
    plan=json.loads(Path('protocol.json').read_text())
    catalog=json.loads(Path('results/catalogue.json').read_text())
    lrc={r['case']:r for r in json.loads(Path('results/lrc-coverage.json').read_text())}
    confidence=defaultdict(list);groups=defaultdict(list);negative=defaultdict(list);bycase=[]
    for n in plan['final']:
        rows=json.loads(Path('results/qualification',n+'.json').read_text())
        d=json.loads(Path('private/decisions',n,'clean.json').read_text())
        truth,lines=gold(n);genre=catalog[n]['Genre'];lang=catalog[n]['Language']
        for r in rows:
            if r['control']!='clean':
                negative[r['method'],r['control']].append(r)
                continue
            method=r['method']
            if method in ('umx_raw','demucs_raw'):
                suffix='umx' if method=='umx_raw' else 'demucs'
                pred=json.loads(Path('private/multilingual',n+'-'+suffix,'clean.json').read_text())['rows']
            elif method=='supported':pred=[x if x and (x['lexical'] or x['acoustic']) else None for x in d['rows']]
            elif method=='lexical_only':pred=[x if x and x['lexical'] else None for x in d['rows']]
            elif method=='proposal':pred=d['rows']
            else:raise ValueError(method)
            starts=[abs(x['start']-a)*1000 for x,(a,b) in zip(pred,truth,strict=True) if x and math.isfinite(a)]
            ends=[abs(x['end']-b)*1000 for x,(a,b) in zip(pred,truth,strict=True) if x and math.isfinite(a) and math.isfinite(b)]
            for label,style in [(lang,genre),('toutes','tous'),(lang,'tous')]:
                groups[label,style,method].append((r,starts,ends))
            bycase.append(dict(language=lang,genre=genre,title=catalog[n]['Title'],**r,
                exported_lines=lrc[n]['exported_lines'] if method=='supported' else None,
                exported_lines_at500=lrc[n]['exported_lines_at500'] if method=='supported' else None))
        for x,(start,end) in zip(d['rows'],truth):
            if not math.isfinite(start):continue
            marker='aucun' if not x else {0:'aucun',1:'acoustique',2:'lexical',3:'les deux'}[int(x['acoustic'])+2*int(x['lexical'])]
            confidence[marker].append(abs(x['start']-start)*1000 if x else float('inf'))
    summary=[]
    for (lang,genre,method),records in sorted(groups.items()):
        m=[r for r,_,_ in records];starts=[v for _,e,_ in records for v in e];ends=[v for _,_,e in records for v in e]
        totals={k:sum(r[k] for r in m) for k in ['total','aligned','unlocated','at100','at300','at500','at1000','lines','line500','disorder']}
        summary.append(dict(language=lang,genre=genre,method=method,songs=len(m),**totals,median=q(starts,50),p95=q(starts,95),
            end_median=q(ends,50),end_p95=q(ends,95),worst_song_at300=round(min(r['at300']/r['total'] for r in m),4)))
    corrupt=[]
    for (method,control),data in sorted(negative.items()):
        ag={k:sum(r[k] for r in data) for k in ['fake','false_accepted','correctly_rejected','neighbor_total','neighbor_at300','unlocated','missing_from_text','refused_present']}
        corrupt.append(dict(method=method,control=control,songs=len(data),**ag,false_accept_rate=round(ag['false_accepted']/ag['fake'],5) if ag['fake'] else None))
    write_table('per-recording',bycase);write_table('by-genre-language',summary);write_table('negative-controls',corrupt)
    write_table('evidence-bands',[dict(evidence=k,total=len(e),at100=sum(v<=100 for v in e),at300=sum(v<=300 for v in e),at500=sum(v<=500 for v in e)) for k,e in sorted(confidence.items())])
if __name__=='__main__':main()
