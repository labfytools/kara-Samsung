"""Verify just the inputs admitted to CHRONOS and record read-only production state."""
import datetime,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
from common import sha,atomic
from recording_identity import pcm_identity
def read(p):return json.loads(Path(p).read_text())
def git(*args):
    return subprocess.check_output(['git','-C','../../kara-Samsung',*args])
def production():
    return dict(head=git('rev-parse','HEAD').decode().strip(),branch=git('branch','--show-current').decode().strip(),
         changes=len(git('status','--short').splitlines()),status_sha256=hashlib.sha256(git('status','--porcelain=v1','-z')).hexdigest(),
         diff_sha256=hashlib.sha256(git('diff','--binary')).hexdigest(),index_diff_sha256=hashlib.sha256(git('diff','--cached','--binary')).hexdigest(),
         worktrees=len(git('worktree','list').splitlines()))
def main(mode):
    private=Path('private');result=production();ref=private/'production-witness.json'
    if mode=='witness':
        if not ref.exists():atomic(ref,result)
        return
    checked={};fail=[];case_count=0
    for name in ('corpus','external','second-corpus','joint-corpus','phrase-corpus'):
        for n,c in read('results/'+name+'.json').items():
            files=c['hashes'];directory=Path(c['folder'])
            for file,digest in files.items():
                if sha(directory/file)!=digest:fail.append(n+'/'+file)
            checked[n]=len(files);case_count+=1
    for info in Path('private/csd').glob('*/origin.json'):
        files=read(info)['hashes']
        for f,h in files.items():
            if sha(info.parent/f)!=h:fail.append(info.parent.name+'/'+f)
        checked[info.parent.name]=len(files)
    for family in ('sealed','held'):
        for rec in Path('private',family).glob('*/inputs.json'):
            for f,h in read(rec).items():
                if sha(rec.parent/f)!=h:fail.append(rec.parent.name+'/'+f)
            extra={}
            if family=='sealed' and Path('results/sealed-corpus.json').exists():
                extra=read('results/sealed-corpus.json')['recordings'][rec.parent.name]['hashes']
            if family=='held' and Path('results/held-notes.json').exists():
                row=next(r for r in read('results/held-notes.json') if r['case']==rec.parent.name)
                extra={'words.csv':row['manual_sha']}
                if 'lines_sha' in row:extra['lines.csv']=row['lines_sha']
            for f,h in extra.items():
                if sha(rec.parent/f)!=h:fail.append(rec.parent.name+'/'+f)
            checked[rec.parent.name]=len(set(read(rec))|set(extra))
    if Path('nus-design.json').exists():
        nus=read('nus-design.json')
        for n,singer in nus['recordings'].items():
            source=Path('private/nus')/n
            for ext in ('wav','txt'):
                path=source/('source.'+ext)
                key=nus['files']['corpus/'+singer+'/sing/01.'+ext]
                if not path.is_file():fail.append(n+'/missing '+ext);continue
                if key['sha256']:
                    if sha(path)!=key['sha256']:fail.append(n+'/'+ext)
                else:
                    buf=path.read_bytes()
                    if hashlib.sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()!=key['git_blob']:fail.append(n+'/'+ext)
            checked[n]=2
    editions={}
    for label in ('short','long'):
        job=Path((private/(label+'-job.log')).read_text().strip().splitlines()[-1]).name
        match=re.search(r'unmix\.py '+re.escape(job)+r' (/home/Partage/Music/[^\n]+)',(private/'live.log').read_text())
        if not match:raise ValueError('recording path missing in own receipt')
        audio=Path(match[1]);origin=read(private/'edition-input'/(label+'.json'))
        if sha(audio)!=origin['recording_sha']:fail.append(label)
        editions[label]=dict(file_sha256=sha(audio),pcm=pcm_identity(audio))
    units={s:subprocess.check_output(['systemctl','--user','is-active',s],text=True).strip() for s in ('kara.service','hyprwhspr.service')}
    mem={k:v for k,v in (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines()) if k in ('MemTotal','SwapTotal','MemAvailable')}
    cpu=next(line.split(':',1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('model name'))
    flags=next(line.split(':',1)[1].split() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('flags'))
    locations={'production':'../../kara-Samsung','runtime':'../../kara-Samsung/.runtime','library':'/home/Partage/Music',
               'models':Path.home()/'.local/share/kara/models','research_state':Path.home()/'.local/state/kara','experiment':'.'}
    hardware=dict(cpu=cpu,threads=os.cpu_count(),features=[f for f in ('avx2','avx512f','avx512bw','fma') if f in flags],
                  gpu=[s for s in subprocess.check_output(['lspci'],text=True).splitlines() if 'VGA compatible' in s],
                  ac_online=Path('/sys/class/power_supply/ACAD/online').read_text().strip()=='1')
    rec=dict(paths={k:dict(resolved=str(Path(v).resolve()),exists=Path(v).is_dir()) for k,v in locations.items()},
       hardware=hardware,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),production=result,unchanged_since_witness=result==read(ref),
       accepted_input_files=sum(checked.values())+len(editions),checked_by_recording=checked,failed_identities=fail,library_editions=editions,services=units,
       platform=Path('/etc/os-release').read_text().splitlines()[0],memory_kib={k:int(v.split()[0]) for k,v in mem.items()},
       free_disk_gib=round(shutil.disk_usage('.').free/1024**3,2),witness='empreintes Git relevées en cours de mission; le statut et le HEAD ont aussi été observés avant création du worktree')
    atomic(Path('results/local-audit.json'),rec)
    if fail:raise ValueError('changed reference data')
if __name__=='__main__':main(sys.argv[1])
