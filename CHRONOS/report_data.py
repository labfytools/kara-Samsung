"""Summarize counts, never average track percentages or medians of medians."""
import collections,json
from pathlib import Path
from common import atomic
from evidence import write_table
def read(n):return json.loads(Path('results',n+'.json').read_text())
def group(records):
    result={}
    for r in records:
        key=(r['cohort'],r['method']);state=result.setdefault(key,collections.Counter())
        state['tracks']+=1
        for field in ('total','aligned','unlocated','at100','at300','at500','at1000','lines','line500','negative_total','negative_accepted','disorder'):
            state[field]+=r[field]
        if r['complete_lines'] is not None:
            state['tracks_with_lrc_measure']+=1;state['complete_lines']+=r['complete_lines'];state['complete_at500']+=r['complete_at500']
    return [dict(cohort=k[0],method=k[1],**s) for k,s in result.items()]

def main():
    data=read('comparisons');rr=[r for r in data if r['cohort'] in ('A-final','A-transfert','B-final','B-comparaison','C-final','P-final','MUSDB-externe')]
    write_table('cohort-summary',group(rr))
    timings={}
    for r in read('resources'):
        if r['code']==0 and r.get('execution')=='calcul acoustique observé':
            timings.setdefault(r['stage'],[]).append(r['elapsed_s'])
    from statistics import median
    atomic(Path('results/processing-typical.json'),{k:dict(scopes=len(v),median_seconds=round(median(v),2),min_s=min(v),max_s=max(v)) for k,v in timings.items()})
if __name__=='__main__':main()
