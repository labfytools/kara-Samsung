"""Fetch one previously pinned artifact into private storage, with create-only publication."""
import os,sys,tempfile
from pathlib import Path
from urllib.request import urlopen
from common import sha
def fetch(url,destination,manifest):
    destination=Path(destination)
    expected={Path(p):h for h,p in (line.split(maxsplit=1) for line in Path(manifest).read_text().splitlines())}[destination]
    if destination.exists():
        if sha(destination)!=expected:raise ValueError('existing artifact differs: '+str(destination))
        return
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent,delete=False) as output:
        part=Path(output.name)
        try:
            with urlopen(url,timeout=60) as response:
                while block:=response.read(1024*1024):
                    output.write(block)
                    if output.tell()>500*1024**2:raise ValueError('artifact exceeds admitted size')
            output.flush();os.fsync(output.fileno());output.close()
            if sha(part)!=expected:raise ValueError('download digest')
            try:os.link(part,destination)
            except FileExistsError:
                if sha(destination)!=expected:raise
        finally:part.unlink(missing_ok=True)
if __name__=='__main__':fetch(*sys.argv[1:])
