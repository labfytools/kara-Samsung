"""Build shareable receipts from local experiments without lyrics or system paths."""
import bisect,csv,datetime,fcntl,json,os,re,sys,tempfile
from pathlib import Path
from common import atomic,sha
from score import metrics
from preliminary import gold

def write_table(name,rows,family=None):
    if not rows:raise ValueError('empty '+name)
    folder=Path('results');locks=Path('private/table-locks');locks.mkdir(exist_ok=True)
    if Path(name).name!=name:raise ValueError('table name must be local')
    if family not in (None,'qualification','verifier'):raise ValueError('unknown results family')
    if family:
        folder=folder/family;folder.mkdir(exist_ok=True)
    key=name if not family else family+'--'+name
    dest=folder/(name+'.csv')
    # Publishers serialize by table. An observer that sees the new JSON
    # receipt can already read the corresponding durable CSV. A killed writer
    # leaves the previous JSON canonical and a replay reconstructs the CSV.
    with (locks/(key+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with tempfile.NamedTemporaryFile(mode='w',dir=folder,prefix='.'+name+'.',newline='',delete=False) as stream:
            tmp=Path(stream.name)
            try:
                fields=list(dict.fromkeys(k for r in rows for k in r))
                writer=csv.DictWriter(stream,fieldnames=fields,lineterminator='\n')
                writer.writeheader();writer.writerows(rows)
                stream.flush();os.fsync(stream.fileno());stream.close()
                os.replace(tmp,dest)
                atomic(folder/(name+'.json'),rows)
            finally:tmp.unlink(missing_ok=True)

def historical():
    root=next((Path.home()/'.local/state/kara').glob('phoneme-optimal.*/rap-benchmark.json')).parent
    out=[]
    for tag,case in [('rap','crowd'),('fr','seculaire'),('rock','embers')]:
        f=root/(tag+'-benchmark.json');d=json.loads(f.read_text())
        if not d['complete']:raise ValueError('historical receipt incomplete')
        for mode,v in d['variants'].items():
            out.append(dict(case=case,method=mode,receipt_sha256=sha(f),source='historical',**v,artificial=d['false_words']))
    write_table('historical',out)

def explore():
    out=[]
    def collect(case,method,f,control='clean'):
        d=json.loads(f.read_text())
        if not isinstance(d,dict) or 'rows' not in d:return
        truth,lines=gold(case)
        rows=d['rows'];ids=d.get('index',list(range(len(rows))))
        if d.get('complete') is False:return
        m=metrics(rows,ids,truth,lines)
        out.append(dict(case=case,method=method,control=control,record_sha256=sha(f),**m,
                        inference_s=d.get('inference_s'),decode_s=d.get('decode_s'),elapsed_s=d.get('elapsed_s',d.get('seconds')),
                        max_rss_kib=d.get('maxrss_kib')))
    for case in ['embers','hila','crowd','seculaire']:
        for tag in [case,case+'-vocal',case+'-umx',case+'-demucs']:
            for f in sorted((Path('private/multilingual')/tag).glob('*.json')):collect(case,'Huang '+tag,f,f.stem)
        for tag in [case,case+'-demucs']:
            for f in sorted((Path('private/legacy')/tag).glob('*.json')):collect(case,'speech phoneme '+tag,f,f.stem)
        for family in ['duration','fusion','refined']:
            base=Path('private')/family/case
            for f in sorted(base.rglob('*.json')):collect(case,family+' '+str(f.parent.relative_to(base)),f,f.stem)
        for tag in [case+'-umx',case+'-demucs']:
            for f in sorted((Path('private/aug-results')/tag).glob('*.json')):collect(case,'pitch '+tag+' '+f.stem,f)
            f=Path('private/repeats')/(tag+'.json')
            if f.exists():collect(case,'repeat DTW '+tag,f)
        f=Path('private/tifa')/(case+'.json')
        if f.exists():collect(case,'TIFA on inferred windows',f)
    write_table('exploratory',out)

def execution_log():
    # The exclusive compute lock makes each command's output contiguous. Use
    # the receipt timestamp and exact arguments before attributing a GPU pass.
    headers=[];blocks=[]
    for line in Path('private/live.log').read_text().splitlines():
        match=re.match(r'^(\d{4}-\d{2}-\d{2}T\S+) · (.+)$',line)
        if match:
            try:t=datetime.datetime.fromisoformat(match[1]).timestamp()
            except ValueError:continue
            headers.append(t);blocks.append((match[2],[]))
        elif blocks:blocks[-1][1].append(line)
    def evidence(start,args):
        i=bisect.bisect_right(headers,start+.01)-1
        for ix in range(i,max(-1,i-3),-1):
            cmd,lines=blocks[ix]
            if headers[ix]<=start+.01 and start-headers[ix]<10 and cmd.endswith(' '.join(args)):return lines
        return None
    return evidence

def resources():
    data=[];root=Path('private/resources');trace=execution_log()
    for f in sorted(root.glob('*.json')):
        d=json.loads(f.read_text());args=d['experiment']
        ix=next((i for i,v in enumerate(args) if v.endswith('.py')),None)
        script=Path(args[ix]).stem if ix is not None else 'other'
        label=args[ix+1] if ix is not None and len(args)>ix+1 else ''
        op=args[-1] if script=='asr' else ''
        if script=='hfa_study' and label in ('predict','negatives','score') and len(args)>ix+2:
            op,label=label,args[ix+2]
        if script=='end-study' and label=='frozen' and len(args)>ix+2:
            op,label=label,args[ix+2]
        if '/' in label:label='artefact local'
        backend={'asr':'whisper.cpp Vulkan','teacher':'whisper.cpp Vulkan','occlusion':'whisper.cpp Vulkan','tifa_local':'tifa.cpp Vulkan',
                 'unmix':'ONNX CPU','phonetic':'ONNX CPU','parakeet':'ONNX CPU','separate':'torch CPU','multilingual':'torch CPU',
                 'augment':'torch CPU','syllables':'torch CPU'}.get(script,'CPU')
        if script=='decoder_parity':backend='Transformers FP32 CPU' if label=='reference' else 'whisper.cpp Vulkan'
        if script in ('phrases','free_path','speech_clock','nus_study','hfa_study'):backend='torch CPU et calcul local'
        if script=='asr':
            source=Path('private/asr')/(label+'-'+op+'.json')
            receipt=json.loads(source.read_text()) if source.exists() else {}
            observed=receipt.get('identity',{}).get('backend_observed')
            assurance=observed or 'aucun reçu complet'
        elif script in ('teacher','occlusion','decoder_parity','tifa_local'):
            assurance='initialisation Vulkan contrôlée lors du calcul natif' if backend!='Transformers FP32 CPU' else 'tenseurs FP32 CPU'
        else:assurance='CPU sélectionné par le programme'
        lines=trace(d['start'],args)
        work='calcul CPU ou étape de dépouillement'
        if script in ('asr','teacher','occlusion','separate','unmix','phonetic'):
            prefixes={'asr':'ASR ','teacher':'teacher ','occlusion':'Occlusion ','separate':'Demucs ','unmix':'{"phase":"unmix"}','phonetic':label+' phonetic '}
            if lines is None:work='trace de ce scope indisponible'
            elif any(l.startswith(prefixes[script]) for l in lines):work='calcul acoustique observé'
            else:work='aucune nouvelle fenêtre acoustique observée'
            if d['code']==0 and work=='aucune nouvelle fenêtre acoustique observée':
                assurance='parcours terminé, aucun nouveau calcul de fenêtre attesté'
        if script=='multilingual' and lines is not None:
            # The decoder prints a historical inference time on warm reads.
            # A matrix written within this exact scope attests fresh features.
            matrix=Path('private/huang-cache')/(label+'.npy')
            if matrix.is_file() and d['start']<=matrix.stat().st_mtime<=d['start']+d['elapsed']+.01:
                work='calcul acoustique observé'
            else:
                work='pas de nouvelle matrice attestée pour ce scope'
        why=d.get('reason')
        data.append(dict(receipt=f.name,sha256=sha(f),stage=script,case=label,variant=op,
            attestation=assurance if d['code']==0 else 'tentative interrompue ou en erreur',
            execution=work,started=datetime.datetime.fromtimestamp(d['start'],datetime.timezone.utc).isoformat(),elapsed_s=round(d['elapsed'],3),
            code=d['code'],protection=why,backend=backend if d['code']==0 else 'tentative '+backend,
            scope_peak_mib=round(d['scope_peak_bytes']/1024**2,1),cpu_peak_c=d['peaks']['cpu'],gpu_peak_c=d['peaks']['gpu'],
            minimum_available_mib=round(d['min_available_mib'],1),peak_psi_avg10=d['peaks']['psi'],peak_psi_full_avg10=d['peaks'].get('psi_full')))
    write_table('resources',data)
if __name__=='__main__':
    for name in sys.argv[1:] or ['historical','explore','resources']:
        {'historical':historical,'explore':explore,'resources':resources}[name]()
