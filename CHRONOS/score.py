"""Only this stage reads the scoring timestamps. All errors in milliseconds."""
import csv,json,math,sys
from pathlib import Path
import numpy as np

def metrics(rows,index,truth,line_starts):
    pairs=[(j,v,i) for j,(v,i) in enumerate(zip(rows,index,strict=True)) if v is not None and i is not None and math.isfinite(truth[i][0])]
    errors=np.array([abs(v['start']-truth[i][0])*1000 for _,v,i in pairs])
    ee=[abs(v['end']-truth[i][1])*1000 for _,v,i in pairs if math.isfinite(truth[i][1])]
    total=sum(math.isfinite(s) for s,_ in truth)
    def quant(x,q):return round(float(np.percentile(x,q)),1) if len(x) else None
    false=sum(v is not None and i is None for v,i in zip(rows,index))
    expected_in_input=sum(i is not None and math.isfinite(truth[i][0]) for i in index)
    accepted=sum(v is not None for v in rows)
    signed_starts=[(v['start']-truth[i][0])*1000 for _,v,i in pairs]
    signed_ends=[(v['end']-truth[i][1])*1000 for _,v,i in pairs if math.isfinite(truth[i][1])]
    line_truth=line_starts if isinstance(line_starts,dict) else {i:truth[i][0] for i in line_starts}
    lines={i for i,t in line_truth.items() if math.isfinite(t)}
    line_errors=[abs(v['start']-line_truth[i])*1000 for v,i in zip(rows,index) if v and i in lines]
    last=-1;disorder=0
    for v in rows:
        if v:
            disorder+=int(v['start']<last or v['end']<v['start'])
            last=v['end']
    return dict(total=total,aligned=len(errors),unlocated=total-len(errors),coverage=round(len(errors)/total,4),
                **{f'at{t}':int((errors<=t+1e-8).sum()) for t in (100,300,500,1000)},
                median=quant(errors,50),p95=quant(errors,95),end_median=quant(ee,50),end_p95=quant(ee,95),
                lines=len(lines),line500=int(sum(e<=500+1e-8 for e in line_errors)),
                fake=index.count(None),false_accepted=false,disorder=disorder,
                input_words=len(rows),input_accepted=accepted,input_refused=len(rows)-accepted,
                missing_from_text=total-expected_in_input,refused_present=expected_in_input-len(errors),
                start_signed_median=quant(signed_starts,50),end_signed_median=quant(signed_ends,50),
                ends_scored=len(ee),lines_scored=len(line_errors),line_median=quant(line_errors,50),line_p95=quant(line_errors,95),
                **{f'end_at{t}':int(sum(e<=t+1e-8 for e in ee)) for t in (100,300,500,1000)},
                **{f'line_at{t}':int(sum(e<=t+1e-8 for e in line_errors)) for t in (100,300,500,1000)})

def variants(d):
    yield 'direct',d['direct']
    if d['ctc']:
        yield 'singing',d['ctc']
        for distance in (.15,.30,.50):
            yield 'agree'+str(distance),[a if a and b and abs(a['start']-b['start'])<=distance else None for a,b in zip(d['direct'],d['ctc'])]
    for m in [-1,-3,-6,-10]:
        yield 'margin'+str(m),[a if a and a['margin']>=m else None for a in d['direct']]

def evaluate(name):
    case=json.loads(Path('results/corpus.json').read_text())[name]
    p=Path(case['folder'])
    with (p/'manual.csv').open() as f:
        truth=[(float(r['word_start']),float(r['word_end'])) for r in csv.DictReader(f)]
    lines=(Path('private/inputs')/name/'lyrics.txt').read_text().splitlines()
    starts=np.cumsum([0]+[len(l.split()) for l in lines[:-1]])
    output=[]
    for source in sorted((Path('private/predictions')/name).glob('*.json')):
        d=json.loads(source.read_text())
        assert d['audio_sha']==case['hashes']['audio.mp3']
        for mode,rows in variants(d):
            output.append(dict(case=name,split=case['split'],control=source.stem,method=mode,**metrics(rows,d['index'],truth,starts),
                decode_pair_s=round(d['seconds'],3),cumulative_s=round(d['total'],3),process_rss_kib=d['maxrss_kib']))
    with (Path('results')/(name+'.csv.tmp')).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(output[0]),lineterminator='\n');w.writeheader();w.writerows(output)
    (Path('results')/(name+'.csv.tmp')).replace(Path('results')/(name+'.csv'))
    print(name,[(x['method'],x['at300'],x['total'],x['median'],x['line500']) for x in output if x['control']=='clean'])
if __name__=='__main__':
    for n in sys.argv[1:]:evaluate(n)
