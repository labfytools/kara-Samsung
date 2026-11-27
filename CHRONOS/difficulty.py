"""Stratify the blind scores by single-editor public performance descriptors."""
import csv,json,subprocess
from pathlib import Path
from common import atomic,sha
from evidence import write_table
from collections import defaultdict
def main():
    rev='ff20b5bbcc427acabeb5201192e48e5167c57888'
    root=Path('private/conditions');root.mkdir(exist_ok=True);file=root/'buckets.csv'
    if not file.exists():
        url='https://huggingface.co/datasets/Alcadramin/signalign-bench/resolve/'+rev+'/buckets.csv'
        subprocess.run(['curl','-fLsS','--max-time','30',url,'-o',str(file)],check=True)
    if sha(file)!='dec55af985f9dcc7ccf00bebcf0d0a46946017f66909fc257f2240cd6b5e395e':raise ValueError('expert label revision')
    buckets={r['id']:r['difficulty'] for r in csv.DictReader(file.open())}
    catalog=json.loads(Path('results/catalogue.json').read_text())
    labels={n:buckets.get(Path(r['Filepath']).stem,'unknown') for n,r in catalog.items()}
    atomic(Path('results/condition-source.json'),dict(author='alca / Alcadramin',source='https://huggingface.co/datasets/Alcadramin/signalign-bench',
        revision=rev,sha256=sha(file),license='CC BY 4.0 for the original difficulty buckets',labels=labels))
    data=json.loads(Path('results/comparisons.json').read_text());groups=defaultdict(list)
    for r in data:
        if r['cohort'] in ('A-final','B-final','C-final','P-final'):
            groups[r['cohort'],r['method'],r['language'],labels.get(r['case'],'unknown')].append(r)
    out=[]
    for (split,method,lang,bucket),rows in sorted(groups.items()):
        out.append(dict(cohort=split,method=method,language=lang,condition=bucket,songs=len(rows),cases=','.join(r['case'] for r in rows),
             **{k:sum(r[k] for r in rows) for k in ('total','aligned','at100','at300','at500','at1000','lines','line500','negative_total','negative_accepted')}))
    write_table('by-vocal-condition',out)
if __name__=='__main__':main()
