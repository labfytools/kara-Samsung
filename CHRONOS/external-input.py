"""Untimed MUSDB test input. Synthetic blocks of eight never become line truth."""
import csv,json
from pathlib import Path
from common import sha,atomic

def metadata():
    manifest={}
    for root in sorted(Path('private/external').glob('musdb*')):
        origin=json.loads((root/'origin.json').read_text())
        if sha(root/'audio.wav')!=origin['audio_sha'] or sha(root/'annotation.csv')!=origin['reference_sha']:
            raise ValueError('MUSDB integrity')
        words=[row[1].strip().replace('‘', "'").replace('’', "'") for row in csv.reader((root/'annotation.csv').open(encoding='gb18030'))]
        if not all(w and len(w.split())==1 for w in words):raise ValueError('unexpected lexical units')
        out=Path('private/inputs')/root.name;out.mkdir(parents=True,exist_ok=True)
        (out/'lyrics.txt').write_text('\n'.join(' '.join(words[i:i+8]) for i in range(0,len(words),8)))
        manifest[root.name]=dict(folder=str(root),audio_file='audio.wav',split='external',origin=origin,
                                 hashes={'audio.wav':origin['audio_sha'],'annotation.csv':origin['reference_sha']},
                                 reference='word_onsets_only',words=len(words))
    atomic(Path('results/external.json'),manifest)
if __name__=='__main__':metadata()
