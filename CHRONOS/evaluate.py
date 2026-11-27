"""Compare frozen proposals with held-out annotations only after prediction."""
import ast,csv,json,math,sys,time
from pathlib import Path
import numpy as np
from common import atomic,sha
from preliminary import gold
from policy import decide
from lexical import observed
from score import metrics
from counterfactual import scores

def identity():
    tree=ast.parse(Path('private/huang/utils.py').read_text())
    arr=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='phone_dict')
    return {s:i for i,s in enumerate(arr)}

def line_shape(original,words,index):
    # Corruptions retain original line boundaries where possible. New
    # inserted runs form their own provisional line. No times are consulted.
    line_ids=[i for i,l in enumerate(original) for w in l]
    groups=[];last=None
    for j,(w,i) in enumerate(zip(words,index)):
        if i is not None:line=line_ids[i]
        else:
            # Equal-length substitutions inherit the original line.
            line=line_ids[j] if len(words)==len(line_ids) else -1
        if not groups or line!=last:groups.append([])
        groups[-1].append(w);last=line
    return groups

def record(name):
    external=name.startswith('musdb')
    manifest=json.loads(Path('results/external.json' if external else 'results/corpus.json').read_text())
    if name not in manifest and not external:manifest=json.loads(Path('results/second-corpus.json').read_text())
    cfg=manifest[name]
    filename=cfg.get('audio_file','audio.mp3')
    source=Path(cfg['folder'])/filename
    if sha(source)!=cfg['hashes'][filename]:raise ValueError('recording changed')
    cue=Path('private/asr')/(name+'-turbo.json')
    h=json.loads(cue.read_text())
    def stem_identity(branch):
        home=Path('private',branch,name)
        receipt=json.loads((home/'stem.json').read_text())['identity']
        if receipt[0]!=cfg['hashes'][filename]:raise ValueError('stem recording mismatch')
        wave=home/'vocals.wav'
        if wave.exists() and sha(wave)!=receipt[-1]:raise ValueError('stem integrity')
        return receipt[-1]
    if not h['complete'] or h['source']!=stem_identity('umx'):raise ValueError('ASR evidence missing or stale')
    heard=observed(h);reference=Path('private/inputs')/name/'lyrics.txt'
    original=[l.split() for l in reference.read_text().splitlines()]
    models={};inventory=identity()
    for kind in ['umx','demucs']:
        folder=Path('private/multilingual')/(name+'-'+kind)
        if not folder.exists():continue
        stem_hash=stem_identity('umx' if kind=='umx' else 'stems')
        models[kind]=(folder,np.load(Path('private/huang-cache')/(name+'-'+kind+'.npy')),stem_hash)
    records=[];details={}
    for f in sorted(models['umx'][0].glob('*.json')):
        case=f.stem;views={};contrast={};w=None
        for mode,(folder,lp,stem_hash) in models.items():
            other=folder/f.name
            if not other.exists():continue
            data=json.loads(other.read_text())
            if data['text_sha']!=sha(reference) or data['audio_sha']!=stem_hash:raise ValueError('text or stem identity')
            if w is not None and (w!=data['words'] or index!=data['index']):raise ValueError('inconsistent variant')
            w=data['words'];index=data['index'];views[mode]=data['rows']
            contrast[mode]=scores(lp,views[mode],inventory,768/22050)
        lines=line_shape(original,w,index)
        pred=decide(lines,views['umx'],views.get('demucs'),heard,contrast)
        opts={'umx_raw':views['umx'],'proposal':pred,'supported':[v if v and (v['lexical'] or v['acoustic']) else None for v in pred],
              'lexical_only':[v if v and v['lexical'] else None for v in pred]}
        if 'demucs' in views:opts['demucs_raw']=views['demucs']
        # Store the frozen decision for audit before opening scoring truth.
        private=Path('private/decisions')/name;private.mkdir(parents=True,exist_ok=True)
        atomic(private/f.name,dict(rows=pred,index=index,words=w,source_sha=cfg['hashes'][filename],policy=sha('protocol.json')))
        details[case]=(opts,index)
    if external:
        reference_file=Path(cfg['folder'])/'annotation.csv'
        if sha(reference_file)!=cfg['hashes']['annotation.csv']:raise ValueError('reference identity')
        with reference_file.open(encoding='gb18030') as stream:
            truth=[(float(row[0]),math.nan) for row in csv.reader(stream)]
        line_starts=[]
    else:
        for filename in ('manual.csv','lines.csv'):
            if sha(Path(cfg['folder'])/filename)!=cfg['hashes'][filename]:raise ValueError('reference identity')
        truth,line_starts=gold(name)
    for case,(opts,index) in details.items():
        mapped=[i for i in index if i is not None]
        neighbors=set()
        for j,i in enumerate(index):
            if i is None:
                neighbors.update(q for q in index[max(0,j-1):j+2] if q is not None)
        missing=set(range(len(truth)))-set(mapped)
        for i in missing:
            neighbors.update({i-1,i+1}&set(mapped))
        for mode,rows in opts.items():
            m=metrics(rows,index,truth,line_starts)
            neighbor_total=sum(i in neighbors and math.isfinite(truth[i][0]) for i in mapped)
            neighbor_correct=sum(i in neighbors and r is not None and abs(r['start']-truth[i][0])<=.30 for r,i in zip(rows,index) if i is not None)
            records.append(dict(case=name,split=cfg['split'],control=case,method=mode,**m,
              neighbor_total=neighbor_total,neighbor_at300=neighbor_correct,correctly_rejected=m['fake']-m['false_accepted']))
    folder=Path('results/qualification');folder.mkdir(exist_ok=True)
    atomic(folder/(name+'.json'),records)
    out=folder/(name+'.csv')
    with out.with_suffix('.tmp').open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=records[0],lineterminator='\n')
        writer.writeheader();writer.writerows(records)
    out.with_suffix('.tmp').replace(out)
    return [v for v in records if v['control']=='clean' and v['method']=='supported'][0]
if __name__=='__main__':
    for n in sys.argv[1:]:
        result=record(n)
        print(n,'soutenus',result['at300'],'/',result['total'],'±300 ms',flush=True)
