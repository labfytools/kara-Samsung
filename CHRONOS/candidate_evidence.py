"""Model identities and word-level evidence for the private experimental CLI."""
from pathlib import Path
import json
from common import sha

def verify_files(selected):
    models={entry['name']:entry for entry in json.loads(Path('results/models.json').read_text())}
    identities={}
    for model,paths in selected.items():
        manifest={f['name']:f['sha256'] for f in models[model]['files']}
        for path in paths:
            actual=sha(path)
            if actual!=manifest[path.name]:raise ValueError('model or executable differs from manifest: '+path.name)
            identities[model+'/'+path.name]=actual
    return identities

def dependencies(method,text,deep=False):
    runtime=Path('../../kara-Samsung/.runtime')
    home=Path.home()
    if deep:return {'htdemucs':[home/'.cache/torch/hub/checkpoints/955717e8-8726e21a.th']}
    models={'UMX-HQ voix ONNX':[runtime/'omega-ii/umx/vocals.onnx']}
    if not text or method=='support':
        models['Turbo Q5_0']=[runtime/'preparation-perf/models/ggml-large-v3-turbo-q5_0.bin',home/'.cache/kara/native/turbo-1dd3cda59e52f667597c633d']
    if text:
        models['Huang multilingual baseline']=[Path('private/huang')/file for file in ('model.py','utils.py','checkpoint_Baseline')]
        if method=='teacher':models['HeartTranscriptor']=[Path('private/heart/q5.bin')]
    return models

def teacher_decisions(rows,checks,choice):
    from verifier_study import corrected
    proposed=[];supported=[]
    for r,check in zip(rows,checks,strict=True):
        row=corrected(r)
        if row is not None:
            ok=bool(check and check['logp']>=choice['logp'] and check['information']>=choice['information'])
            row=dict(row,source='umx',teacher=check,supported=ok)
        proposed.append(row)
        supported.append(row if row and row['supported'] else None)
    return proposed,supported

def adjust_ends(proposals,supported,audio):
    from endtime import extend,vocal_features
    drop,hang=json.loads(Path('end-protocol.json').read_text())['setting']
    # Apply the endpoint limit against all original neighbors, including
    # refused words. A gap in the display cannot extend a previous word.
    extended=extend(proposals,vocal_features(audio),drop,hang)
    revised=[dict(row,pulse_end=old['end']) if row else None for row,old in zip(extended,proposals,strict=True)]
    return revised,[row if base else None for row,base in zip(revised,supported,strict=True)]

def finalize(job,method,ends,text,voice):
    """All numeric work stays inside a guarded scope; no reference times enter."""
    import ast,numpy as np
    from common import atomic
    from lexical import observed
    from policy import decide,difficult
    from counterfactual import scores
    lines=[l.split() for l in text.read_text(encoding='utf-8-sig').splitlines() if l.strip()]
    def load(kind):
        d=json.loads((Path('private/multilingual')/(job+'-'+kind)/'clean.json').read_text())
        if d['text_sha']!=sha(text) or d['words']!=sum(lines,[]):raise ValueError('candidate word identity')
        return d['rows']
    cheap=load('umx')
    if method=='teacher':
        checks=json.loads((Path('private/teacher')/(job+'-heart')/'full.json').read_text())['rows']['clean']
        choice=json.loads(Path('verifier-protocol.json').read_text())['choice']
        proposals,accepted=teacher_decisions(cheap,checks,choice)
    else:
        rec=json.loads((Path('private/asr')/(job+'-turbo.json')).read_text())
        if sha(voice)!=rec['source']:raise ValueError('candidate ASR source')
        deep=load('demucs') if difficult(cheap) else None
        code=ast.parse(Path('private/huang/utils.py').read_text())
        ph=next(ast.literal_eval(n.value) for n in code.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='phone_dict')
        inventory={p:i for i,p in enumerate(ph)}
        contrasts={k:scores(np.load(Path('private/huang-cache')/(job+'-'+k+'.npy')),rows,inventory,768/22050)
                   for k,rows in [('umx',cheap),('demucs',deep)] if rows is not None}
        proposals=decide(lines,cheap,deep,observed(rec),contrasts)
        accepted=[r if r and (r['lexical'] or r['acoustic']) else None for r in proposals]
    if ends=='vocal':proposals,accepted=adjust_ends(proposals,accepted,voice)
    path=Path('private/candidate-decisions');path.mkdir(exist_ok=True)
    atomic(path/(job+'.json'),dict(proposals=proposals,accepted=accepted,source=sha(text)))
if __name__=='__main__':
    import sys
    finalize(*sys.argv[1:4],Path(sys.argv[4]),Path(sys.argv[5]))
