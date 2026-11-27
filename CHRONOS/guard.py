"""Bound one local experiment and keep its resource receipt even after refusal."""
import datetime,os,signal,shutil,subprocess,sys,time
from pathlib import Path
from common import atomic
MIB=1024**2
HW={p.joinpath('name').read_text().strip():p for p in Path('/sys/class/hwmon').glob('hwmon*')}
LAST_PLAYBACK_CHECK=-10.
def kara_lock_active():
    # Read the kernel lock table without opening or acquiring the production
    # lock. A queued Kara client must never wait for a CHRONOS-owned lock.
    runtime=Path(os.environ['XDG_RUNTIME_DIR'])
    watched=set()
    for name in ('kara-model.lock','kara-hyprwhspr.service','kara-hyprwhspr.gate'):
        try:st=(runtime/name).stat()
        except FileNotFoundError:continue
        watched.add((os.major(st.st_dev),os.minor(st.st_dev),st.st_ino))
    for line in Path('/proc/locks').read_text().splitlines():
        fields=line.split()
        if len(fields)<6 or fields[1]!='FLOCK':continue
        a,b,ino=fields[5].split(':')
        if (int(a,16),int(b,16),int(ino)) in watched:return True
    return False

ACTIVE={'_kara_prepare.py','_kara_stems.py','_kara_voice.py','_kara_voice_session.py','_parole_transcribe.py'}
def snapshot(scope):
    temp=lambda name:int((HW[name]/'temp1_input').read_text())/1000
    available=int(next(s for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:')).split()[1])/1024
    pressure={row.split()[0]:float(row.split()[1].split('=')[1]) for row in Path('/proc/pressure/memory').read_text().splitlines()}
    return dict(cpu=temp('k10temp'),gpu=temp('amdgpu'),available_mib=available,
        psi=pressure['some'],psi_full=pressure['full'],
        scope_mib=int((scope/'memory.current').read_text())/MIB)
def reason(s):
    global LAST_PLAYBACK_CHECK
    if s['cpu']>=95 or s['gpu']>=92:return 'température'
    if s['available_mib']<1536 or max(s['psi'],s['psi_full'])>=1:return 'pression mémoire'
    if Path('/sys/class/power_supply/ACAD/online').read_text().strip()!='1':return 'secteur absent'
    if shutil.disk_usage('.').free<20*1024**3:return 'réserve disque'
    if any('open' not in p.read_text() for p in Path('/proc/acpi/button/lid').glob('*/state')):return 'capot'
    if time.monotonic()-LAST_PLAYBACK_CHECK>=1:
        LAST_PLAYBACK_CHECK=time.monotonic()
        if kara_lock_active():return 'priorité verrou Kara'
        try:
            playback=subprocess.run(['playerctl','--player=strawberry','status'],capture_output=True,timeout=.45)
        except (OSError,subprocess.TimeoutExpired):
            return 'statut lecteur indisponible'
        if playback.stdout.strip()==b'Playing':return 'priorité lecture Strawberry'
    for p in Path('/proc').iterdir():
        if not p.name.isdecimal():continue
        try:
            if p.stat().st_uid==os.getuid() and any(os.path.basename(arg.decode(errors='replace')) in ACTIVE for arg in (p/'cmdline').read_bytes().split(b'\0')):return 'priorité Kara'
        except OSError:pass
    return None
def main():
    scope=Path('/sys/fs/cgroup')/Path('/proc/self/cgroup').read_text().strip().split('::')[1].lstrip('/')
    if not 0<int((scope/'memory.max').read_text())<=8*1024**3:raise RuntimeError('MemoryMax')
    start=time.time()
    deadline=os.environ.get('CHRONOS_DEADLINE')
    folder=Path('private/resources');folder.mkdir(exist_ok=True)
    receipt=folder/(str(time.time_ns())+'.json')
    peaks=dict(cpu=0.,gpu=0.,scope_mib=0.,psi=0.,psi_full=0.);free=1e9
    pending=None;code=2;child=None
    def interrupt(sig,frame):raise InterruptedError(signal.Signals(sig).name)
    signal.signal(signal.SIGTERM,interrupt)
    try:
        while True:
            s=snapshot(scope);why=reason(s)
            for k in peaks:peaks[k]=max(peaks[k],s[k])
            free=min(free,s['available_mib'])
            if deadline and time.time()>=float(deadline):why='budget'
            if Path('private/done').exists():why='session close'
            if why:
                pending=why;break
            if child is None:
                child=subprocess.Popen(sys.argv[1:],start_new_session=True)
            elif child.poll() is not None:
                code=child.returncode;break
            time.sleep(.4)
    except BaseException as e:
        pending=repr(e)
    finally:
        if child and child.poll() is None:
            os.killpg(child.pid,signal.SIGTERM)
            try:child.wait(4)
            except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
        # Already queued experiments share the production policy's 30-second
        # pressure retry interval. They release no user lock and launch no
        # model while a recently observed pressure event is settling.
        if pending=='pression mémoire':
            atomic(Path('private/resource-hold.json'),dict(until=time.time()+30,reason=pending))
        atomic(receipt,dict(experiment=sys.argv[2:],start=start,elapsed=time.time()-start,code=code,
            reason=pending,peaks=peaks,min_available_mib=free,scope_peak_bytes=int((scope/'memory.peak').read_text())))
        print('Mesure',sys.argv[2:4],code,pending,peaks,flush=True)
    return code
if __name__=='__main__':sys.exit(main())
