from pathlib import Path
import json,sys
import numpy as np
from common import atomic
from duration import boundaries
from multilingual import ROOT,phonemizer,verify
verify();sys.path.insert(0,str(ROOT.resolve()))
from utils import phone2int
for name in sys.argv[1:]:
    base,kind=name.split('-')
    ph=phonemizer('fr-fr' if base=='seculaire' else 'en-us')
    d=json.load(open(f'private/multilingual/{name}/clean.json'))
    lp=np.load(f'private/huang-cache/{name}.npy')
    views={int(f.stem):np.load(f) for f in Path('private/augment',name).glob('*.npy')}
    out=Path('private/aug-results')/name;out.mkdir(parents=True,exist_ok=True)
    for group in [(-3,),(3,),(-3,0,3),(-5,-3,0,3,5)]:
        if any(k and k not in views for k in group):continue
        cube=np.stack([lp if k==0 else views[k] for k in group])
        for variant,x in [('product',cube.mean(axis=0)),('mixture',np.logaddexp.reduce(cube,axis=0)-np.log(len(cube)))]:
            rows=boundaries(x,[ph(w) for w in d['words']],phone2int[' '],0.)
            atomic(out/(variant+'_'.join(map(str,group))+'.json'),dict(rows=rows,index=d['index']))
