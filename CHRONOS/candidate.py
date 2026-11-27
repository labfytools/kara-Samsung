"""CHRONOS experimental CLI. All outputs stay inside CHRONOS/private."""
import argparse,ast,hashlib,json,os,subprocess,sys,wave,uuid
from pathlib import Path
from common import atomic,sha

def launch(*args):
    subprocess.run(['./retry-resource',*(str(x) for x in args)],check=True)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('recording',type=Path)
    ap.add_argument('--lyrics',type=Path)
    ap.add_argument('--language',choices=('en','fr','auto'),default='auto')
    args=ap.parse_args()
    audio=args.recording.resolve(strict=True)
    text=args.lyrics.resolve(strict=True) if args.lyrics else None
    if not audio.is_file() or text and not text.is_file():raise ValueError('regular input files required')
    os.chdir(Path(__file__).resolve().parent);os.umask(0o077)
    sys.path.insert(0,str(Path('../bin').resolve()))
    from lexical import observed
    from lrc import export
    from policy import decide,difficult
    from counterfactual import scores
    import numpy as np
    src=sha(audio)
    source_text=sha(text) if text else None
    contents=None
    if text:
        if text.stat().st_size>64000:raise ValueError('lyrics size')
        contents=text.read_text(encoding='utf-8-sig')
        lines=[l.strip() for l in contents.splitlines() if l.strip()]
        tokenized=[l.split() for l in lines]
        if not lines or any(c in contents for c in '<>[]') or sum(map(len,tokenized))>3000:
            raise ValueError('plain untimed lyrics required')
    language=args.language
    if language=='auto' and contents:
        from _kara_words import detect_language,words
        language=detect_language(words(contents)) or 'auto'
    tags={}
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration:format_tags=artist,title,album','-of','json',str(audio)],timeout=30))['format']
    duration=float(probe.get('duration',0))
    for k,v in probe.get('tags',{}).items():
        if k.lower() in ('artist','title','album'):tags[k.lower()]=v
    # Jobs are scoped to exact input and implementation. A completed private
    # result is immutable; interrupted work resumes from verified stage caches.
    files=['candidate.py','protocol.json','asr.py','unmix.py','multilingual.py','separate.py','counterfactual.py','policy.py','lexical.py','lrc.py','huang.sha256','results/models.json']
    identity=[src,source_text,args.language,*(sha(f) for f in files)]
    job='job-'+hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:32]
    output=Path('private/jobs');output.mkdir(parents=True,exist_ok=True)
    import fcntl
    lock=(output/(job+'.lock')).open('a')
    fcntl.flock(lock,fcntl.LOCK_EX)
    done=output/job/'complete.json'
    if done.exists():
        receipt=json.loads(done.read_text())
        if identity!=receipt['identity'] or any(sha(output/job/file)!=val for file,val in receipt['files'].items()):
            raise ValueError('invalid immutable result')
        print((output/job).resolve());return
    staging=output/(job+'.'+uuid.uuid4().hex+'.tmp')
    def publish():
        if sha(audio)!=src or text and sha(text)!=source_text:raise ValueError('inputs changed during processing')
        if text:(staging/'source.txt').write_bytes(text.read_bytes())
        atomic(staging/'complete.json',dict(identity=identity,files={p.name:sha(p) for p in staging.iterdir()}))
        staging.rename(output/job)
    def measure(script,*a):
        launch('./run',script,*a)
    try:
        provenance=dict(recording_sha256=src,policy_sha256=sha('protocol.json'),model_manifest_sha256=sha('results/models.json'),
                        language=language,language_request=args.language,duration=duration,tags=tags)
        if text:provenance.update(lyrics_sha256=source_text,lyrics_source=str(text))
        def abstain(reason):
            if text:export(staging,lines,[None]*sum(map(len,tokenized)),provenance)
            else:staging.mkdir()
            atomic(staging/'abstention.json',dict(reason=reason,provenance=provenance))
            publish();print((output/job).resolve())
        if not .2<duration<600:
            abstain('durée hors du domaine expérimental');return
        if text and language not in ('en','fr'):
            abstain('langue incertaine ou hors du domaine évalué');return
        py=Path('../../kara-Samsung/.runtime/omega-ii/ctc/venv/bin/python')
        os.environ['PYTHONPATH']=str(Path('../bin').resolve())
        launch('./guarded',py,'-Bu','unmix.py',job,audio)
        voice=Path('private/umx')/job/'vocals.wav'
        with wave.open(str(voice),'rb') as wav:
            audible=False
            while data:=wav.readframes(44100):
                samples=np.frombuffer(data,dtype='<i2')
                if samples.min()<-1 or samples.max()>1:audible=True;break
        if not audible:
            abstain('aucun signal vocal au-dessus du plancher numérique de la piste séparée');return
        measure('asr.py',job,voice,language,'turbo')
        rec=json.loads((Path('private/asr')/(job+'-turbo.json')).read_text())
        heard=observed(rec)
        if not text:
            staging.mkdir()
            atomic(staging/'asr.draft.json',dict(status='unverified_free_transcription',provenance=provenance,observations=heard,
                windows=[dict(start=v['start'],end=v['end'],text=v['text']) for v in rec['raw']]))
            publish();print((output/job).resolve());return
        lang='fr-fr' if language=='fr' else 'en-us'
        measure('multilingual.py',job+'-umx',voice,text,lang,'clean')
        def load(kind):return json.loads((Path('private/multilingual')/(job+'-'+kind)/'clean.json').read_text())['rows']
        cheap=load('umx');deep=None
        if difficult(cheap):
            measure('separate.py',job,audio)
            measure('multilingual.py',job+'-demucs',Path('private/stems')/job/'vocals.wav',text,lang,'clean')
            deep=load('demucs')
        code=ast.parse(Path('private/huang/utils.py').read_text())
        ph=next(ast.literal_eval(n.value) for n in code.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='phone_dict')
        contrasts={kind:scores(np.load(Path('private/huang-cache')/(job+'-'+kind+'.npy')),rows,{p:i for i,p in enumerate(ph)},768/22050) for kind,rows in [('umx',cheap),('demucs',deep)] if rows is not None}
        proposals=decide(tokenized,cheap,deep,heard,contrasts)
        accepted=[v if v and (v['lexical'] or v['acoustic']) else None for v in proposals]
        export(staging,lines,accepted,provenance)
        atomic(staging/'proposals.json',dict(status='unqualified_forced_candidates',rows=proposals))
        publish();print((output/job).resolve())
    except subprocess.CalledProcessError as exc:
        # The completed artifact remains unpublished. The next invocation on
        # the same content reuses valid per-stage receipts and audio chunks.
        atomic(output/(job+'.attempt.json'),dict(identity=identity,status='deferred' if exc.returncode==2 else 'engine_error',code=exc.returncode))
        raise
    finally:
        # Remove only generated audio owned by a successfully published job.
        for root in ['private/umx','private/stems']:
            owned=Path(root)/job
            if done.exists() and owned.exists():
                for fragment in owned.iterdir():
                    if fragment.suffix in {'.wav','.pcm','.part'} or fragment.name=='vocals.tmp':fragment.unlink()
if __name__=='__main__':main()
