from pathlib import Path
import subprocess
q=next(Path('../../kara-Samsung/.runtime').glob('parole-chant-approfondi.*/quantize'))
subprocess.run([str(q),'private/heart/medium.bin','private/heart/q5.tmp','q5_0'],check=True)
Path('private/heart/q5.tmp').replace('private/heart/q5.bin')
