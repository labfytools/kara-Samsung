"""End-to-end lockbox: acquire annotations only after all CLI predictions are sealed."""
import csv,json,math,os,runpy,subprocess,sys
from pathlib import Path
from common import sha,atomic
from score import metrics
from evidence import write_table
from lrc import validate
from _kara_words import words
from _kara_reference import align_words

plan=json.loads(Path('sealed-design.json').read_text())
origin=runpy.run_path('fetch-corpus.py')
folder=Path('private/sealed')
def prepare():
    for n,(lang,stem) in plan['recordings'].items():
        dst=folder/n;dst.mkdir(parents=True,exist_ok=True)
        manifest=dst/'inputs.json'
        if manifest.exists():
            assert all(sha(dst/k)==v for k,v in json.loads(manifest.read_text()).items());continue
        origin['fetch']('subsets/'+lang+'/mp3/'+stem+'.mp3',dst/'audio.mp3')
        origin['fetch']('lyrics/'+stem+'.txt',dst/'lyrics.txt')
        atomic(manifest,{k:sha(dst/k) for k in ('audio.mp3','lyrics.txt')})

def run():
    seal=folder/'predicted.json'
    if seal.exists():
        # The first prospective seal is immutable. A replay verifies its files
        # even if later experiments have introduced a new candidate revision.
        record=json.loads(seal.read_text())
        if record['design']!=sha('sealed-design.json') or set(record['predictions'])!={n+'-'+m for n in plan['recordings'] for m in plan['methods']}:
            raise ValueError('sealed design mismatch')
        for entry in record['predictions'].values():
            receipt=Path('private/jobs')/entry['job']/'complete.json'
            if sha(receipt)!=entry['receipt_sha'] or not all(sha(receipt.parent/k)==v for k,v in json.loads(receipt.read_text())['files'].items()):
                raise ValueError('invalid sealed result')
        return
    if any(folder.glob('*/*.csv')):raise ValueError('annotations already present before first prediction seal')
    receipts={}
    for n,(lang,stem) in plan['recordings'].items():
        dst=folder/n;assert all(sha(dst/k)==v for k,v in json.loads((dst/'inputs.json').read_text()).items())
        for method in plan['methods']:
            path=subprocess.check_output([sys.executable,'candidate.py',str(dst/'audio.mp3'),'--lyrics',str(dst/'lyrics.txt'),'--language',lang,
                     '--method',method,'--word-ends',plan['end']],text=True).strip()
            done=Path(path)/'complete.json';d=json.loads(done.read_text())
            if not all(sha(done.parent/k)==v for k,v in d['files'].items()):raise ValueError('incomplete candidate')
            receipts[n+'-'+method]=dict(job=done.parent.name,receipt_sha=sha(done))
    seal=folder/'predicted.json';result=dict(design=sha('sealed-design.json'),predictions=receipts)
    if seal.exists() and json.loads(seal.read_text())!=result:raise ValueError('sealed predictions differ')
    atomic(seal,result);print('4 prédictions scellées',flush=True)

def evaluate():
    seal=folder/'predicted.json';record=json.loads(seal.read_text());jobs=record['predictions']
    expected={n+'-'+m for n in plan['recordings'] for m in plan['methods']}
    if set(jobs)!=expected or record['design']!=sha('sealed-design.json'):raise ValueError('all four predictions required')
    for value in jobs.values():
        if sha(Path('private/jobs')/value['job']/'complete.json')!=value['receipt_sha']:raise ValueError('invalid seal')
    out=[];summary={}
    resource_receipts=[json.loads(p.read_text()) for p in Path('private/resources').glob('*.json')]

    for n,(lang,stem) in plan['recordings'].items():
        dst=folder/n
        for field in ('words','lines'):
            p=dst/(field+'.csv')
            if not p.exists():origin['fetch']('annotations/'+field+'/'+stem+'.csv',p)
        with (dst/'lines.csv').open() as f:ll=list(csv.DictReader(f))
        with (dst/'words.csv').open() as f:truth=[(float(r['word_start']),float(r['word_end'])) for r in csv.DictReader(f)]
        rtxt=[tuple(words(w)) for line in ll for w in line['lyrics_line'].split()];ref_lines={};k=0
        for line in ll:ref_lines[k]=float(line['start_time']);k+=len(line['lyrics_line'].split())
        if len(rtxt)!=len(truth):raise ValueError('annotation length')
        summary[n]=dict(language=lang,stem=stem,hashes={p.name:sha(p) for p in dst.iterdir() if p.is_file()},reference_lines=len(ll))
        for method in plan['methods']:
            job=jobs[n+'-'+method];d=Path('private/jobs')/job['job']
            draft=json.loads((d/'draft.json').read_text());rows=[r for line in draft['lines'] for r in line['words']]
            hyp=[tuple(words(r['text'])) for r in rows]
            idx=list(range(len(truth))) if hyp==rtxt else [None]*len(rows)
            if hyp!=rtxt:
                pairs,_,_=align_words(hyp,rtxt)
                for i,j in pairs.items():idx[i]=j
            predicted=[r['observation'] for r in rows];plain=d/'lines.draft.lrc'
            display=validate(plain.read_text(),False) if plain.exists() else []
            if plain.exists() and display!=validate((d/'words.draft.lrc').read_text(),True):raise ValueError('LRC roundtrip')
            from free_study import count_pairs
            exact=count_pairs([(tuple(words(l['lyrics_line'])),float(l['start_time'])) for l in ll],[(tuple(words(t)),s) for s,t in display],.5)
            # Only exact job-stamped stems, ASR and decisions count here.
            # Record guarded compute separately from wall time waiting in the queue.
            prefix=job['job']
            scopes=[r for r in resource_receipts if any(arg==prefix or Path(arg).name.startswith(prefix+'-') for arg in r['experiment'])]
            if not scopes:raise ValueError('missing job resource record')
            cost=dict(guarded_compute_s=round(sum(q['elapsed'] for q in scopes),3),
                peak_scope_mib=round(max(q['scope_peak_bytes'] for q in scopes)/1024**2,1),
                peak_cpu=max(q['peaks']['cpu'] for q in scopes),peak_gpu=max(q['peaks']['gpu'] for q in scopes),
                guards=sum(q['code']==2 for q in scopes))
            out.append(dict(case=n,method=method,language=lang,job=prefix,receipt_sha256=job['receipt_sha'],**cost,matched_source_units=sum(i is not None for i in idx),exact_word_sequence=hyp==rtxt,
                exported=len(display),exported_line500=exact,wall_seconds=json.loads((d/'complete.json').read_text())['wall_seconds'],
                **metrics(predicted,idx,truth,ref_lines)))
    write_table('sealed',out)
    atomic(Path('results/sealed-corpus.json'),dict(revision=origin['REV'],predictions_sha=sha(seal),recordings=summary))
if __name__=='__main__':{'prepare':prepare,'run':run,'score':evaluate}[sys.argv[1]]()
