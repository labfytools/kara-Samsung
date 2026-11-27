"""Aggregate real scope receipts without counting cached variants as separate inferences."""
import collections,json
from pathlib import Path
from evidence import write_table
from common import sha,atomic
def main():
    rows=json.loads(Path('results/resources.json').read_text())
    catalogue=json.loads(Path('results/catalogue.json').read_text());names=sorted([*catalogue,'musdb1','musdb2','en001a','en002a','en003a','nus-adiz','nus-samf'],key=lambda s:-len(s))
    jobs={p.parent.name:json.loads(p.read_text()) for p in Path('private/jobs').glob('*/complete.json')}
    groups=collections.defaultdict(list);stages=collections.defaultdict(list)
    for r in rows:
        label=r['case'];case=next((j for j in jobs if label.startswith(j)),None)
        if case is None:case=next((n for n in names if label==n or label.startswith(n+'-')),None)
        if case:groups[case].append(r)
        stages[r['stage']].append(r)
    def summarize(rr):
        return dict(scopes=len(rr),successes=sum(r['code']==0 for r in rr),errors=sum(r['code'] not in (0,2) for r in rr),
            deferrals=sum(r['code']==2 for r in rr),compute_scope_s=round(sum(r['elapsed_s'] for r in rr),2),
            completed_scope_s=round(sum(r['elapsed_s'] for r in rr if r['code']==0),2),max_scope_mib=max(r['scope_peak_mib'] for r in rr),
            max_cpu_c=max(r['cpu_peak_c'] for r in rr),max_gpu_c=max(r['gpu_peak_c'] for r in rr),min_system_available_mib=min(r['minimum_available_mib'] for r in rr),
            max_psi_some_avg10=max(r['peak_psi_avg10'] for r in rr),backends=', '.join(sorted({r['backend'] for r in rr if r['code']==0})))
    write_table('resources-by-case',[dict(case=case,job_wall_s=jobs.get(case,{}).get('wall_seconds'),**summarize(rr)) for case,rr in sorted(groups.items())])
    write_table('resources-by-stage',[dict(stage=k,**summarize(v)) for k,v in sorted(stages.items())])
    atomic(Path('results/resources-summary.json'),dict(**summarize(rows),source=sha('results/resources.json'),
        protections=dict(collections.Counter(r['protection'] for r in rows if r['protection'])),
        note='Durée des scopes mesurés, y compris relectures et contrôles pour une chanson. Ne compte ni la file d’attente ni les périodes de rédaction. La durée murale du candidat couvre aussi son attente.'))
if __name__=='__main__':main()
