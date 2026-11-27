"""Validate each published comparison while preserving the list of missing experiments."""
from collections import defaultdict
import json
from pathlib import Path
from common import atomic, sha
from verify_campaign import validate_counts


def main():
    def read(name):
        return json.loads(Path('results',name+'.json').read_text())
    comparison=read('comparisons')
    controls=read('all-controls')
    grouped=defaultdict(list)
    for row in controls:
        grouped[row['cohort'],row['case'],row['method']].append(row)
    seen=set()
    for row in comparison:
        key=(row['cohort'],row['case'],row['method'])
        group=grouped[key]
        validate_counts(row)
        if key in seen or len(group)!=11 or len({r['control'] for r in group})!=11:
            raise ValueError('ambiguous or incomplete comparison')
        if sum(r['false_accepted'] for r in group)!=row['negative_accepted']:
            raise ValueError('false acceptance mismatch')
        seen.add(key)
    if set(grouped)!=seen:raise ValueError('unpaired control group')
    completion=read('cohort-completion')
    atomic(Path('results/available-verification.json'),dict(
        measured_comparisons=len(seen),verified_negative_rows=len(controls),pending={k:v['pending'] for k,v in completion.items() if v['pending']},
        sha256={n:sha('results/'+n+'.json') for n in ('comparisons','all-controls','cohort-completion')},
        scope='mesures effectivement présentes uniquement'))


if __name__=='__main__':main()
