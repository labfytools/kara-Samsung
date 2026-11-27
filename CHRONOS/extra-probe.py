from pathlib import Path
import json,sys,time
import numpy as np
from extras import additional
from multilingual import decode,phonemizer,ROOT,verify
from common import atomic
for name in sys.argv[1:]:
    verify();sys.path.insert(0,str(ROOT.resolve()))
    fr=name in ('seculaire','reggaefr','popfr','confession','rockfr')
    lp=np.load(Path('private/huang-cache')/(name+'-umx.npy'))
    p=Path('private/multilingual')/(name+'-umx')
    clean=json.loads((p/'clean.json').read_text())
    lines=[l.split() for l in (Path('private/inputs')/name/'lyrics.txt').read_text().splitlines()]
    ph=phonemizer('fr-fr' if fr else 'en-us')
    for key,w,ids in additional(lines,fr):
        tic=time.monotonic()
        atomic(p/(key+'.json'),dict(words=w,index=ids,rows=decode(lp,w,ph),audio_sha=clean['audio_sha'],text_sha=clean['text_sha'],decode_started=tic))
