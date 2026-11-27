import ast,json,sys
from pathlib import Path
import numpy as np
from common import atomic
from counterfactual import scores
tree=ast.parse(Path('private/huang/utils.py').read_text())
phones=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(getattr(x,'id',None)=='phone_dict' for x in n.targets))
for name in sys.argv[1:]:
    path=Path('private/verification')/name;path.mkdir(parents=True,exist_ok=True)
    lp=np.load(Path('private/huang-cache')/(name+'-umx.npy'))
    for f in (Path('private/multilingual')/(name+'-umx')).glob('*.json'):
        d=json.loads(f.read_text())
        atomic(path/f.name,scores(lp,d['rows'],{v:i for i,v in enumerate(phones)},768/22050))
