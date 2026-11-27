"""Content identity and crash-safe publication for local experimental receipts."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def atomic(path,obj):
    # A completed receipt is always valid JSON, even if another process is
    # writing its own revision. Directory fsync makes the rename durable.
    path=Path(path)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,prefix='.'+path.name+'.',delete=False) as target:
        try:
            json.dump(obj,target,allow_nan=False,ensure_ascii=False)
            target.flush()
            os.fsync(target.fileno())
            target.close()
            os.replace(target.name,path)
            fd=os.open(path.parent,os.O_DIRECTORY|os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
        finally:
            Path(target.name).unlink(missing_ok=True)
