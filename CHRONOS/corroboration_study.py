"""Measure independent ground truth for each evidence combination and each corruption."""
import hashlib,json,math,sys
from pathlib import Path
from common import sha
from corroborate import decision,draft
from evidence import write_table
from score import metrics
from preliminary import gold
from overview import display
from lrc import validate
MODES=['supported_pair','lexical_pair']
def read(p):return json.loads(Path(p).read_text())
def experiment(names):
    out=[]
    for n in names:
        truth,lines=gold(n)
        a=Path('private/decisions',n);b=Path('private/verifier',n)
        for file in sorted(a.glob('*.json')):
            other=b/file.name;left=read(file);right=read(other)
            if left['index']!=right['index'] or left['policy']!=sha('protocol.json') or right['policy']!=sha('verifier-protocol.json'):raise ValueError('prediction identity')
            for mode in MODES:
                rows=[decision(x,y,mode) for x,y in zip(left['rows'],right['rows'],strict=True)]
                m=metrics(rows,left['index'],truth,lines);count=hit=None
                if file.stem=='clean':
                    sig=hashlib.sha256((sha(file)+sha(other)+sha('corroborate.py')).encode()).hexdigest()
                    count,hit=display(n,mode,rows,sig)
                out.append(dict(case=n,control=file.stem,method=mode,complete_lines=count,complete_at500=hit,**m))
    write_table('corroboration',out)

def sealed():
    import csv
    from _kara_reference import align_words
    from _kara_words import words
    seal=read('private/sealed/predicted.json');out=[]
    for n in read('sealed-design.json')['recordings']:
        jobs=[]
        for m in ('support','teacher'):
            h=seal['predictions'][n+'-'+m];p=Path('private/jobs')/h['job']
            if sha(p/'complete.json')!=h['receipt_sha']:raise ValueError('sealed sources')
            jobs.append(p)
        g=Path('private/sealed')/n
        with (g/'words.csv').open() as f:truth=[(float(r['word_start']),float(r['word_end'])) for r in csv.DictReader(f)]
        with (g/'lines.csv').open() as f:ll=list(csv.DictReader(f))
        target=[];lines={}
        for line in ll:
            lines[len(target)]=float(line['start_time']);target.extend(tuple(words(t)) for t in line['lyrics_line'].split())
        if len(target)!=len(truth):raise ValueError('invalid manual units')
        for mode in MODES:
            p=draft(*jobs,mode);data=read(p/'draft.json')
            tokens=[r for l in data['lines'] for r in l['words']];hyp=[tuple(words(t['text'])) for t in tokens]
            pairs=align_words(hyp,target)[0] if hyp!=target else dict(enumerate(range(len(hyp))))
            m=metrics([t['observation'] for t in tokens],[pairs.get(i) for i in range(len(tokens))],truth,lines)
            display_rows=validate((p/'lines.draft.lrc').read_text(),False) if (p/'lines.draft.lrc').exists() else []
            from free_study import count_pairs
            hits=count_pairs([(tuple(words(l['lyrics_line'])),float(l['start_time'])) for l in ll],[(tuple(words(t)),s) for s,t in display_rows],.5)
            out.append(dict(case=n,method=mode,complete_lines=len(display_rows),complete_at500=hits,job=p.name,**m))
    write_table('corroboration-sealed',out)
if __name__=='__main__':
    if sys.argv[1]=='sealed':sealed()
    else:experiment(sys.argv[1:])
