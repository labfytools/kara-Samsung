"""Explicitly open a new three-hour-bounded experiment after a previous one closed."""
import datetime,fcntl,json,os,sys,time
from pathlib import Path
from common import atomic
def main():
    os.chdir(Path(__file__).resolve().parent)
    private=Path('private');private.mkdir(mode=0o700,exist_ok=True)
    lock=(private/'compute.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise SystemExit('calcul CHRONOS actif')
    deadline=private/'deadline';done=private/'done'
    if deadline.exists() and int(deadline.read_text())>time.time() and not done.exists():
        raise SystemExit('session déjà ouverte')
    minutes=int(sys.argv[1]) if len(sys.argv)>1 else 180
    if not 1<=minutes<=180:raise ValueError('budget de 1 à 180 minutes')
    stamp=time.time();new=int(stamp+minutes*60)
    journal=private/'sessions';journal.mkdir(exist_ok=True)
    atomic(journal/(str(time.time_ns())+'.json'),dict(start=stamp,deadline=new))
    tmp=private/'deadline.new';tmp.write_text(str(new));tmp.replace(deadline)
    with (private/'live.log').open('a') as stream:
        stream.write(datetime.datetime.now().astimezone().isoformat(timespec='seconds')+'\n')
    done.unlink(missing_ok=True)
    print('Journal',str((private/'live.log').resolve()),'fin',datetime.datetime.fromtimestamp(new).isoformat())
if __name__=='__main__':main()
