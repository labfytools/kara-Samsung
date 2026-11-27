"""Fetch fixed evaluation recordings and evidence from a data-only revision."""
import csv, hashlib, json, urllib.request
from pathlib import Path
from urllib.parse import quote

REV='de188c963fd4539bc769b3feb83582e5a9595e36'
ROOT='https://huggingface.co/datasets/jamendolyrics/jamendolyrics/resolve/'+REV+'/'
CASES={'hila':'HILA_-_Give_Me_the_Same','peyote':'Kinematic_-_Peyote','fire':'Ridgway_-_Fire_Inside','falling':'Color_Out_-_Falling_Star','wrong':'Moon_I_Mean_-_Wrong_Concept'}
CASES.update(dict(statement='Wordsmith_-_The_Statement',confession='Confession_-_Quesabe',reggaefr='DON_VALDES_-_Tu_sais_Man',popfr='Pas_que_tes_pas_-_AZUL',rnb='Rxbyn_-_Bad_Side',rockfr='Libre_by_CybeR_AttaCK_-_CyberAttacK',popen='Quentin_Hannappe_-_Keep_On'))
FRENCH={'confession','reggaefr','popfr','rockfr'}
def fetch(path,target):
    tmp=target.with_suffix('.part')
    with urllib.request.urlopen(ROOT+quote(path),timeout=40) as src,tmp.open('wb') as out:
        while block:=src.read(262144):
            out.write(block)
            if out.tell()>32*1024**2: raise ValueError('download bound')
    tmp.replace(target)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
if __name__=='__main__':
    for name,stem in CASES.items():
        d=Path('private/corpus')/name
        d.mkdir(parents=True,exist_ok=True)
        manifest=d/'identity.json'
        if manifest.exists() and all(sha(d/f)==v for f,v in json.loads(manifest.read_text()).items()):
            continue
        language='fr' if name in FRENCH else 'en'
        for folder,ext,file in [('subsets/'+language+'/mp3','.mp3','audio.mp3'),('lyrics','.words.txt','words.words.txt'),('lyrics','.txt','lyrics.txt'),('annotations/words','.csv','manual.csv'),('annotations/lines','.csv','lines.csv')]:
            fetch(folder+'/'+stem+ext,d/file)
        (d/'identity.json').write_text(json.dumps({p.name:sha(p) for p in d.iterdir() if p.name!='identity.json'}))
        print('Corpus reçu',name,flush=True)
