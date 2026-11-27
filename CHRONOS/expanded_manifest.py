"""Audit source files, read-only runtime metadata, and recording licenses for later cohorts."""
import ast,csv,importlib.metadata as md,json,os,shutil,subprocess
from pathlib import Path
from common import atomic,sha

def main():
    base=Path('../../kara-Samsung/.runtime');state=Path.home()/'.local/state/kara'
    roots=[next(state.glob('phoneme-ctc-test.*/site')),state/'qwen-aligner-multipass.lmEaNZPn/site']
    libraries={}
    needed={'accelerate','espeakng-loader','phonemizer','scipy','soundfile','safetensors','tokenizers','transformers','librosa'}
    for site in roots:
        for pkg in md.distributions(path=[str(site)]):
            name=pkg.metadata['Name'].lower().replace('_','-')
            if name in needed:libraries.setdefault(name,[]).append(dict(version=pkg.version,source='site existant de '+site.parent.name.split('.')[0]))
    native=Path.home()/'.local/share/hyprwhspr/pywhispercpp-src'
    weights=Path('private/demucs-ft/04573f0d-f3cf25b2.th')
    heart=Path.home()/'.local/share/kara/models/HeartTranscriptor-oss-pinned'
    extra=dict(sites=libraries,demucs_ft=dict(source='https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/'+weights.name,
          published_sha_prefix='f3cf25b2',sha256=sha(weights),bytes=weights.stat().st_size,
          role='quatrième modèle de htdemucs_ft, poids 1.0 sur la voix',license='MIT du dépôt Demucs. Vérifier séparément les droits du binaire avant distribution.'),
          heart_configuration={p.name:sha(p) for p in sorted(heart.glob('*')) if p.is_file() and p.suffix!='.safetensors'},
          native_runtime={p.name:sha(p) for p in [native/'libwhisper.so',native/'whisper.cpp/include/whisper.h',native/'whisper.cpp/models/convert-h5-to-ggml.py',Path('private/teacher.so')]},
          tools={name:subprocess.check_output(cmd,text=True).splitlines()[0] for name,cmd in [('compiler',['cc','--version']),('vulkan',['pacman','-Q','vulkan-radeon'])]})
    hfa_plan=Path('hfa-design.json')
    if hfa_plan.exists():
        plan=json.loads(hfa_plan.read_text())
        files={n:sha(Path('private/hfa/hubert')/n) for n in plan['encoder_files']}
        if files!=plan['encoder_files'] or sha('private/hfa/hfa.ckpt')!=plan['head_sha']:raise ValueError('HuBERT head or encoder integrity')
        extra['singalign']=dict(head=plan['head'],head_revision=plan['head_rev'],head_sha=plan['head_sha'],encoder_revision=plan['encoder_rev'],
                 encoder_files=files,toolkit=plan['toolkit'],toolkit_revision=plan['revision'],license=plan['license'])
    installed=Path.home()/'Tools/Strawberry'
    extra['tools']['strawberry']=(installed/'VERSION').read_text().strip()
    extra['native_runtime']['strawberry']=sha(installed/'usr/bin/strawberry')
    atomic(Path('results/model-extensions.json'),extra)
    catalogue={r['Filepath']:r for r in csv.DictReader((base/'omega-ii/ctc-heldout/catalogue.csv').open())}
    public=json.loads(Path('results/catalogue.json').read_text())
    for corpus in ('second','joint','phrase'):
        new=json.loads(Path('results',corpus+'-corpus.json').read_text())
        for name,meta in new.items():public[name]=catalogue[meta['stem']+'.mp3']
    selected=json.loads(Path('sealed-design.json').read_text())['recordings']
    # Parse only the literal registration, without importing a scoring module.
    register=ast.parse(Path('held-study.py').read_text())
    held=next(ast.literal_eval(node.value) for node in register.body if isinstance(node,ast.Assign)
              and any(isinstance(target,ast.Name) and target.id=='CASES' for target in node.targets))
    for name,entry in {**selected,**held}.items():
        public[name]=catalogue[entry[-1]+'.mp3']
    artists=[r['Artist'].casefold() for r in public.values()]
    if len(artists)!=len(set(artists)):raise ValueError('non-disjoint artist')
    atomic(Path('results/catalogue.json'),public)
if __name__=='__main__':main()
