"""Extend CHRONOS by disjoint artists without modifying the frozen first cohort."""
import csv,json,runpy,sys
from pathlib import Path
from common import sha,atomic
fetch=runpy.run_path('fetch-corpus.py')['fetch']
def main():
    cohort=sys.argv[1] if len(sys.argv)>1 else 'second'
    if cohort not in ('second','joint','phrase'):raise ValueError('unknown cohort')
    extra=cohort!='second'
    path=Path(cohort+'-design.json' if extra else 'second-cohort.json');plan=json.loads(path.read_text());manifest={}
    for split in (['new_validation'] if extra else ['development','tuning','new_validation']):
        for name,(lang,stem) in plan[split].items():
            d=(Path('private')/cohort)/name;d.mkdir(parents=True,exist_ok=True)
            for remote,local in [('subsets/'+lang+'/mp3/'+stem+'.mp3','audio.mp3'),('lyrics/'+stem+'.words.txt','words.words.txt'),
                                 ('annotations/words/'+stem+'.csv','manual.csv'),('annotations/lines/'+stem+'.csv','lines.csv')]:
                if not (d/local).exists():fetch(remote,d/local)
            with (d/'lines.csv').open() as inp:lines=[r['lyrics_line'] for r in csv.DictReader(inp)]
            if (d/'words.words.txt').read_text().splitlines()!=[w for l in lines for w in l.split()]:raise ValueError('text units')
            inp=Path('private/inputs')/name;inp.mkdir(parents=True,exist_ok=True)
            (inp/'lyrics.txt').write_text('\n'.join(lines))
            manifest[name]=dict(folder=str(d),split=split,stem=stem,language=lang,hashes={f.name:sha(f) for f in d.iterdir()})
    out=Path('results')/(cohort+'-corpus.json')
    if out.exists() and json.loads(out.read_text())!=manifest:raise ValueError('second corpus manifest changed')
    atomic(out,manifest)
if __name__=='__main__':main()
