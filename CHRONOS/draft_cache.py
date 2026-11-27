"""Publish content-keyed measurement examples once and verify their source on every reuse."""
import fcntl,hashlib,json,os,tempfile
from pathlib import Path
from common import atomic,sha
from lrc import export

def example(path,lines,rows,provenance):
    locks=Path('private/draft-locks');locks.mkdir(exist_ok=True)
    name=hashlib.sha256(str(path.resolve()).encode()).hexdigest()
    with (locks/name).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if path.exists():
            data=json.loads((path/'draft.json').read_text())
            if data['provenance']!=provenance:raise ValueError('example source mismatch')
            receipt=path/'files.json'
            if receipt.exists() and any(sha(path/k)!=v for k,v in json.loads(receipt.read_text()).items()):
                raise ValueError('example content mismatch')
            return
        with tempfile.TemporaryDirectory(dir=path.parent) as work:
            staging=Path(work)/'draft';export(staging,lines,rows,provenance)
            files={p.name:sha(p) for p in staging.iterdir()}
            for file in staging.iterdir():
                with file.open('rb') as f:os.fsync(f.fileno())
            atomic(staging/'files.json',files);staging.rename(path)
            fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
