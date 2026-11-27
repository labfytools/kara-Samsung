"""Extract the pinned pure-Python ONNX ASR wheel, including filterbank assets."""
import hashlib,zipfile
from pathlib import Path
from urllib.request import urlopen
from common import atomic,sha
URL='https://files.pythonhosted.org/packages/6a/60/2fa469a2ee674c35ab48821a1039762ae7b9d0b88188ac1012e779477f76/onnx_asr-0.12.0-py3-none-any.whl'
DIGEST='5e7ceca454609819ea7833f61e2302e0c8f6ece4f8a78b66c5daba53cb51de4a'
d=Path('private/onnx-asr');d.mkdir(parents=True,exist_ok=True)
wheel=d/URL.rsplit('/',1)[1]
if not wheel.exists():
    with urlopen(URL,timeout=30) as stream:payload=stream.read(20*1024**2+1)
    if hashlib.sha256(payload).hexdigest()!=DIGEST:raise ValueError('wheel identity')
    wheel.write_bytes(payload)
if sha(wheel)!=DIGEST:raise ValueError('wheel identity')
with zipfile.ZipFile(wheel) as z:
    for entry in z.infolist():
        name=Path(entry.filename)
        if name.is_absolute() or '..' in name.parts:raise ValueError('invalid wheel')
        if name.parts[0]=='onnx_asr' or 'LICENSE' in name.name:z.extract(entry,d)
atomic(d/'origin.json',dict(package='onnx-asr',version='0.12.0',source=URL,sha256=DIGEST,license='MIT'))
