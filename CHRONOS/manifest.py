"""Record local byte identity, source and rights without copying weights or lyrics."""
import csv,json,platform,subprocess,runpy
from pathlib import Path
from common import sha,atomic
def main():
    h=Path.home();base=Path('../../kara-Samsung/.runtime');models=h/'.local/share/kara/models'
    pk=models/'tifa-cpp-v0.2.0-f16/tifa-cli-linux-x64-full'
    items=[]
    def record(name,source,rev,license,paths,backend):
        items.append(dict(name=name,source=source,revision=rev,license=license,backend=backend,
            files=[dict(name=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in paths]))
    record('Huang multilingual baseline','https://github.com/jhuang448/LyricsAlignment-Multilingual','ca1a3923d6c8bf7d20eefa1080f3f104a6173d38','MIT du dépôt; aucune licence séparée identifiée pour le checkpoint', [Path('private/huang')/k for k in ['checkpoint_Baseline','model.py','utils.py','LICENSE']],'torch CPU')
    record('Schulze-Forster lyrics-aligner','https://github.com/schufo/lyrics-aligner','72be8a14b9126c201e0b8920513764c44ccd3f9e','MIT du dépôt', [Path('private/schufo')/k for k in ['model_parameters.pth','model.py','phoneme2idx.pickle','LICENSE']],'torch CPU')
    record('CMUdict','https://github.com/cmusphinx/cmudict','74790861f652b15e4ac49015a90074ad62a27690','BSD de CMUdict',[Path('private/schufo/cmu-cmudict.dict'),Path('private/schufo/cmu-LICENSE')],'dictionnaire')
    record('Wav2Vec2 singing caractères','https://huggingface.co/mikezzb/wav2vec2-base-singing','b78973e50eff425b5d00acae97103fd89e7fabe3','Apache-2.0; vocabulaire lyrics-sync e3b845e9dd401772ac8d80fc606e5d7d58b5811a',sorted(Path('private/model').glob('*')),'torch CPU')
    record('UMX-HQ voix ONNX','https://zenodo.org/records/3370489','conversion locale héritée, origine du binaire définie par SHA-256','MIT des poids UMX-HQ; export local à vérifier avant distribution',[base/'omega-ii/umx/vocals.onnx'],'ONNX Runtime CPU')
    record('htdemucs','https://github.com/facebookresearch/demucs','955717e8-8726e21a','MIT du projet, poids locaux du modèle publié', [h/'.cache/torch/hub/checkpoints/955717e8-8726e21a.th'],'torch CPU')
    record('Wav2Vec2 phonèmes 392','https://huggingface.co/onnx-community/wav2vec2-lv-60-espeak-cv-ft-ONNX','c69750f5043e5e1f8a71ab95dd3b98338c280c92','Apache-2.0',sorted((models/'wav2vec2-phoneme-int8').iterdir()),'ONNX Runtime CPU')
    record('Turbo Q5_0','https://huggingface.co/ggerganov/whisper.cpp','reçu local Q5_0 de Kara','MIT', [base/'preparation-perf/models/ggml-large-v3-turbo-q5_0.bin',h/'.cache/kara/native/turbo-1dd3cda59e52f667597c633d'],'whisper.cpp 1.8.2 Vulkan')
    record('Whisper large-v2 Q5_0','https://huggingface.co/ggerganov/whisper.cpp','5359861c739e955e79d9a303bcbc70fb988958b1','MIT',[Path('private/whisper-v2/large-v2.bin'),Path('private/whisper-v2/decoder')],'whisper.cpp 1.8.2 Vulkan')
    record('HeartTranscriptor','https://huggingface.co/HeartMuLa/HeartTranscriptor-oss','ee842de9aeec454236badef2205dea47a1fd8410','Apache-2.0', [models/'HeartTranscriptor-oss-pinned/model.safetensors',Path('private/heart/medium.bin'),Path('private/heart/q5.bin'),Path('private/heart/decoder')],'Q5_0 whisper.cpp 1.8.2 Vulkan, F16 conversion CPU')
    record('TIFA F16 GGUF','https://github.com/KakaruHayate/tifa.cpp/releases/tag/v0.2.0','v0.2.0','poids CC BY-NC-SA 4.0; tifa.cpp MPL-2.0; dictionnaire CMU distinct',[pk/'models/tifa.gguf',pk/'tifa',pk/'LICENSE',pk.parent/'ds_cmudict-07b.txt'],'Vulkan')
    rev='8f23f0c03c8761650bdb5b40aaf3e40d2c15f1ce'
    record('Parakeet TDT v3 INT8','https://huggingface.co/istupakov/parakeet-tdt-0.6b-v3-onnx',rev,'CC BY 4.0',sorted((h/'.cache/huggingface/hub/models--istupakov--parakeet-tdt-0.6b-v3-onnx/snapshots'/rev).iterdir()),'ONNX Runtime CPU')
    atomic(Path('results/models.json'),items)
    runtimes={}
    for label,py in [('system','/usr/bin/python'),('torch',base/'kara-data/demucs-venv/bin/python'),('onnx',base/'omega-ii/ctc/venv/bin/python')]:
        program="import importlib.metadata as m,json,sys; pkgs={'numpy','torchaudio','torch','onnxruntime','librosa','demucs','transformers','scipy','phonemizer','soundfile'}; print(json.dumps({'python':sys.version.split()[0],**{d.metadata['Name']:d.version for d in m.distributions() if d.metadata['Name'].lower() in pkgs}}))"
        runtimes[label]=json.loads(subprocess.check_output([str(py),'-c',program]))
    runtimes.update(system= dict(runtimes['system'],kernel=platform.release()),onnx_asr=json.loads(Path('private/onnx-asr/origin.json').read_text()),ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],host_cpu='AMD Ryzen 7 8845HS',gpu='AMD Radeon 780M')
    atomic(Path('results/runtimes.json'),runtimes)
    cat=list(csv.DictReader((base/'omega-ii/ctc-heldout/catalogue.csv').open()))
    ids=runpy.run_path('fetch-corpus.py')['CASES'];ids.update(embers='Avercage_-_Embers',crowd='JASON_MILLER_-_CROWD_PLEASER',seculaire='Séculaire_feat._Nÿme_-_saru')
    ids.update({k:v['stem'] for k,v in json.loads(Path('results/second-corpus.json').read_text()).items()})
    tracks={name:next(r for r in cat if r['Filepath']==stem+'.mp3') for name,stem in ids.items()}
    atomic(Path('results/catalogue.json'),tracks)
if __name__=='__main__':main()
