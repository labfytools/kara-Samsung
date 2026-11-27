"""Measure conditional timing errors and downstream effects of a known input edit."""
import json,math,sys
from pathlib import Path
import numpy as np
from common import atomic
from evidence import write_table
from preliminary import gold
from verifier_study import corrected

def diagnose(names):
    from policy import difficult
    out=[];routes=[]
    for name in names:
        truth,lines=gold(name);base=None
        line_of=np.searchsorted(list(lines),np.arange(len(truth)),side='right')-1
        for kind in ('umx','demucs'):
            file=Path('private/multilingual')/(name+'-'+kind)/'clean.json'
            if not file.exists():continue
            rows=[corrected(r) for r in json.loads(file.read_text())['rows']]
            err=np.array([(r['start']-a)*1000 if r and math.isfinite(a) else np.nan for r,(a,b) in zip(rows,truth)])
            good=np.abs(err)<=300;bad=np.where(np.isfinite(err)&~good)[0]
            chains=np.split(bad,np.where(np.diff(bad)!=1)[0]+1) if len(bad) else []
            margin=np.array([r['margin'] if r else np.nan for r in rows])
            def median(x):return round(float(np.nanmedian(x)),2) if len(x) and np.isfinite(x).any() else None
            out.append(dict(case=name,method=kind,total=sum(math.isfinite(a) for a,b in truth),at300=int(good.sum()),
                early_over_1s=int(sum(err< -1000)),late_over_1s=int(sum(err>1000)),lines_touched=len(set(line_of[bad])),
                longest_consecutive_error_run=max(map(len,chains),default=0),margin_within300=median(margin[good]),margin_outside300=median(margin[bad]),
                rescued_vs_umx=int(np.sum(~base&good)) if base is not None else None,lost_vs_umx=int(np.sum(base&~good)) if base is not None else None))
            if kind=='umx':base=good
        src=Path('private/decisions')/name/'clean.json';weak=Path('private/multilingual')/(name+'-umx')/'clean.json'
        if src.is_file() and weak.is_file():
            chosen=json.loads(src.read_text())['rows'];cheap=json.loads(weak.read_text())['rows']
            edges=[*lines,len(chosen)];modes=[]
            for i,j in zip(edges,edges[1:]):
                selected={r['source'] for r in chosen[i:j] if r}
                if len(selected)>1:raise ValueError('route changed inside line')
                modes.append(next(iter(selected),'unknown'))
            hits=sum(r is not None and math.isfinite(t) and abs(r['start']-t)<=.300000001 for r,(t,e) in zip(chosen,truth,strict=True))
            routes.append(dict(case=name,lines=len(lines),annotated=sum(math.isfinite(t) for t,e in truth),demucs_requested=difficult(cheap),
                selected_demucs_lines=modes.count('demucs'),selected_umx_lines=modes.count('umx'),unknown_lines=modes.count('unknown'),
                policy_at300=hits,one_hop_umx_at300=int(base.sum()) if base is not None else None,
                one_hop_demucs_at300=next((r['at300'] for r in reversed(out) if r['case']==name and r['method']=='demucs'),None)))
    write_table('alignment-diagnosis',out)
    if routes:write_table('separation-routing',routes)

def propagation(names):
    out=[]
    for n in names:
        folder=Path('private/decisions')/n;clean=json.loads((folder/'clean.json').read_text())['rows']
        truth,_=gold(n)
        for case in ('insert','extra_section','repeat','omit','tail'):
            d=json.loads((folder/(case+'.json')).read_text());idx=d['index'];missing=set(range(len(clean)))-set(idx)
            fake=[j for j,i in enumerate(idx) if i is None]
            boundary=max(missing) if missing else (max((i for i in idx[:fake[-1]+1] if i is not None),default=-1) if fake else None)
            if boundary is None:continue
            for mode in ('proposal','supported'):
                def visible(r):return r is not None and (mode=='proposal' or r['lexical'] or r['acoustic'])
                for group,lower,upper in [('suivants_1_2',1,2),('suivants_3_10',3,10),('suivants_apres_10',11,len(clean)+1)]:
                    total=old=new=moved=lost=rescue=both=0
                    for r,i in zip(d['rows'],idx):
                        if i is None or not lower<=i-boundary<=upper or not math.isfinite(truth[i][0]):continue
                        total+=1;a=visible(clean[i]);b=visible(r)
                        old_ok=a and abs(clean[i]['start']-truth[i][0])<=.30
                        new_ok=b and abs(r['start']-truth[i][0])<=.30
                        old+=old_ok;new+=new_ok;lost+=old_ok and not new_ok;rescue+=new_ok and not old_ok
                        both+=a and b;moved+=a and b and abs(clean[i]['start']-r['start'])>.30
                    out.append(dict(case=n,control=case,method=mode,zone=group,annotated=total,clean_at300=old,edited_at300=new,
                        clean_hits_lost=lost,new_hits=rescue,aligned_both=both,shift_over300=moved))
    write_table('downstream-edits',out)
if __name__=='__main__':
    if sys.argv[1]=='diagnose':diagnose(sys.argv[2:])
    else:propagation(sys.argv[2:])
