"""Remove only CHRONOS-generated audio below the four owned staging directories."""
import argparse
import fcntl
import re
import stat
from pathlib import Path
from common import atomic

ROOT=Path(__file__).resolve().parent
def generated():
    # Do not resolve symlinks into unrelated paths, or accept model downloads
    # with ambiguous .part extensions. Every eligible file has a known writer.
    rules={
        'umx':r'[^/]+/(?:\d+\.pcm|vocals\.wav|chunk\.wav|vocals\.tmp)',
        'stems':r'[^/]+/(?:\d+\.pcm|vocals\.wav|vocals\.tmp)',
        'edit':r'(?:embers(?:-cut|-repeat|-reorder|-splice)?|peyote|fire)\.wav',
        'fixture-audio':r'(?:silence\.wav|tagged\.(wav|flac))'}
    for name,pattern in rules.items():
        root=ROOT/'private'/name
        if root.resolve()!=root:raise ValueError('staging directory is a symlink')
        for file in sorted(root.rglob('*')):
            rel=file.relative_to(root).as_posix()
            if re.fullmatch(pattern,rel) and file.resolve()==file and stat.S_ISREG(file.lstat().st_mode):
                yield name,file

def main(remove):
    import collections
    totals=collections.defaultdict(lambda:dict(files=0,bytes=0))
    lock=ROOT/'private/compute.lock'
    with lock.open('a') as guard:
        if remove:
            if not (ROOT/'private/done').is_file():raise ValueError('session must be closed')
            fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for family,path in generated():
            size=path.stat().st_size
            if remove:path.unlink()
            totals[family]['files']+=1;totals[family]['bytes']+=size
        print(dict(totals))
        if remove and totals:
            atomic(ROOT/'results/cleanup.json',dict(removed=totals,scope='audio temporaire généré uniquement',
                files=sum(v['files'] for v in totals.values()),bytes=sum(v['bytes'] for v in totals.values())))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--remove',action='store_true')
    main(parser.parse_args().remove)
