"""CHRONOS experimental CLI. All outputs stay inside CHRONOS/private."""
import argparse,ast,hashlib,json,os,subprocess,sys,shutil,uuid
from pathlib import Path
from common import atomic,sha

def launch(*args):
    subprocess.run([str(x) for x in args],check=True)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('recording',type=Path)
    ap.add_argument('--lyrics',type=Path)
    ap.add_argument('--language',choices=('en','fr'),required=True)
    args=ap.parse_args()
    audio=args.recording.resolve(strict=True)
    text=args.lyrics.resolve(strict=True) if args.lyrics else None
    os.chdir(Path(__file__).resolve().parent);os.umask(0o077)
    sys.path.insert(0,str(Path('../bin').resolve()))
    from lexical import observed
    from lrc import export
    from policy import decide,difficult
    from counterfactual import scores
    import numpy as np
    src=sha(audio);job='job-'+uuid.uuid4().hex
    output=Path('private/jobs');output.mkdir(parents=True,exist_ok=True)
    def measure(script,*a):
        launch('./run',script,*a)
    try:
        py=Path('../../kara-Samsung/.runtime/omega-ii/ctc/venv/bin/python')
        os.environ['PYTHONPATH']=str(Path('../bin').resolve())
        launch('./guarded',py,'-Bu','unmix.py',job,audio)
        voice=Path('private/umx')/job/'vocals.wav'
        measure('asr.py',job,voice,args.language,'turbo')
        heard=observed(json.loads((Path('private/asr')/(job+'-turbo.json')).read_text()))
        provenance=dict(recording_sha256=src,policy_sha256=sha('protocol.json'),language=args.language)
        if not text:
            out=output/job;out.mkdir()
            atomic(out/'asr.draft.json',dict(status='unverified_free_transcription',provenance=provenance,observations=heard))
            print(out.resolve());return
        if text.stat().st_size>64000:raise ValueError('lyrics size')
        contents=text.read_text(encoding='utf-8-sig')
        lines=[line.strip() for line in contents.splitlines() if line.strip()]
        tokenized=[line.split() for line in lines]
        if not lines or any(c in contents for c in '<>[]') or sum(map(len,tokenized))>3000:raise ValueError('plain untimed lyrics required')
        provenance.update(lyrics_sha256=sha(text),lyrics_source=str(text))
        lang='fr-fr' if args.language=='fr' else 'en-us'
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
        export(output/job,lines,accepted,provenance)
        atomic(output/job/'proposals.json',dict(status='unqualified_forced_candidates',rows=proposals))
        print((output/job).resolve())
    finally:
        # Only UUID-named transient audio created by this invocation.
        for root in ['private/umx','private/stems']:
            owned=Path(root)/job
            if owned.exists():shutil.rmtree(owned)
if __name__=='__main__':main()
