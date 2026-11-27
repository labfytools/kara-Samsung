"""Transcribe only numerical measurements and digests from earlier local Qwen runs."""
import csv,hashlib,json,os,re
from pathlib import Path
from common import sha,atomic
from evidence import write_table

def main():
    root=Path.home()/'.local/state/kara';observations=[]
    for d in sorted(root.glob('qwen-aligner-*')):
        p=d/'results.json'
        if not p.is_file():continue
        family=d.name.rsplit('.',1)[0]
        for entry in json.loads(p.read_text()):
            def visit(obj,name):
                if isinstance(obj,dict):
                    if {'total','within_300ms'}<=obj.keys():
                        observations.append(dict(family=family,case=entry['case'],variant=name,total=obj['total'],
                            aligned=obj.get('accepted'),at300=obj['within_300ms'],median_ms=obj.get('median_ms'),
                            oracle='known' in name.lower() or 'oracle' in name.lower(),source=sha(p)))
                    else:
                        for key,v in obj.items():visit(v,name+'/'+key)
                elif isinstance(obj,list):
                    for i,v in enumerate(obj):visit(v,name+'/'+str(i))
            visit(entry,'')
    write_table('earlier-qwen-aligner',observations)
    asr=[]
    for log in sorted(root.glob('qwen-1.7b-*/live.log')):
        for case,q,n,t,m,seconds,backend in re.findall(r'^(.+?) Qwen: (\d+) erreurs / (\d+) Turbo: (\d+) erreurs / (\d+) temps: ([.\d]+) s backend (\S+)',log.read_text(errors='replace'),re.M):
            if n!=m:raise ValueError('inconsistent reference')
            asr.append(dict(excerpt=case,units=int(n),qwen_errors=int(q),turbo_errors=int(t),seconds=float(seconds),backend=backend,source=sha(log)))
    write_table('earlier-qwen-asr',asr)
    models=Path.home()/'.local/share/kara/models';files=[models/'Qwen3-ASR-1.7B-Q5_K_M.gguf',*sorted((models/'Qwen3-ForcedAligner-0.6B').glob('*'))]
    weights=[]
    for p in files:
        if p.is_file() and p.suffix in ('.gguf','.safetensors','.json'):
            h=hashlib.sha256()
            with p.open('rb') as f:
                while data:=f.read(2**20):h.update(data)
                os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)
            weights.append(dict(name=p.name,bytes=p.stat().st_size,sha256=h.hexdigest()))
    atomic(Path('results/earlier-qwen-models.json'),dict(weights=weights,status='Fichiers présents et historique local vérifié. Aucune nouvelle inférence Qwen pendant CHRONOS.'))
if __name__=='__main__':main()
