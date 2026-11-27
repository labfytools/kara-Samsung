"""Take the first recording of each of the first three distinct English CSD songs."""
import json,runpy,zipfile
from pathlib import Path
import requests
from common import sha,atomic
def fetch():
    remote=runpy.run_path('fetch-external.py')['Remote']
    meta=requests.get('https://zenodo.org/api/records/4916302',timeout=20).json()
    data=meta['files'][0]
    with zipfile.ZipFile(remote(data['links']['self'],data['size'])) as z:
        for name in ['en001a','en002a','en003a']:
            d=Path('private/csd')/name;d.mkdir(parents=True,exist_ok=True)
            if (d/'origin.json').exists():
                old=json.loads((d/'origin.json').read_text())
                if all(sha(d/f)==v for f,v in old['hashes'].items()) and len(old['hashes'])==4:continue
                raise ValueError('existing CSD evidence differs')
            for kind in ['wav','csv','txt','lyric']:
                files=[i for i in z.infolist() if i.filename.startswith('CSD/english/'+kind+'/') and Path(i.filename).stem==name]
                for info in files:
                    if info.file_size>24*1024**2:raise ValueError('file bound')
                    f=d/(kind+Path(info.filename).suffix)
                    f.write_bytes(z.read(info))
            atomic(d/'origin.json',dict(id=name,doi='10.5281/zenodo.4916302',license=meta['metadata']['license']['id'],
                hashes={f.name:sha(f) for f in d.iterdir() if f.name!='origin.json'}))
if __name__=='__main__':fetch()
