"""Extract local CTC emissions. This stage accepts audio only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import torch
from transformers import Wav2Vec2ForCTC
from _kara_ctc import CORE, window_grid

MODEL = Path('private/model')
WEIGHTS = '750a6754d5dc0262695479a5f0d9526534ec3e743c6a7483400ad95d41fe2f82'


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def extract(model, audio):
    # A bounded decode protects against oversized or malformed inputs.
    duration = float(subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'format=duration','-of','csv=p=0',str(audio)]))
    if not 0 < duration < 600:
        raise ValueError('duration outside experimental envelope')
    raw = subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',
        str(audio),'-t','600','-ac','1','-ar','16000','-f','f32le','-'],timeout=90)
    signal = np.frombuffer(raw,dtype='<f4')
    key = digest(audio)
    folder = Path('private/cache') / key
    folder.mkdir(parents=True,exist_ok=True)
    config = [WEIGHTS,digest(MODEL/'config.json'),digest(__file__),digest(Path(sys.modules['_kara_ctc'].__file__)),torch.__version__]
    chunks = []
    for left in range(0,len(signal),CORE):
        path = folder / f'{left}.npy'
        receipt = path.with_suffix('.json')
        if receipt.exists() and path.exists() and json.loads(receipt.read_text()) == [config,digest(path)]:
            chunks.append(np.load(path,allow_pickle=False))
            continue
        start,end,mask = window_grid(len(signal),left)
        x = signal[start:end]
        x = (x - x.mean()) / np.sqrt(x.var()+1e-7)
        with torch.inference_mode():
            lp = model(torch.from_numpy(x)[None]).logits[0].log_softmax(-1).numpy()[mask]
        assert lp.shape==(mask.sum(),32) and np.isfinite(lp).all()
        with path.with_suffix('.tmp').open('wb') as f:
            np.save(f,lp)
        path.with_suffix('.tmp').replace(path)
        receipt.with_suffix('.pending').write_text(json.dumps([config,digest(path)]))
        receipt.with_suffix('.pending').replace(receipt)
        chunks.append(lp)
        print(time.strftime('%T'),audio.parent.name,left//CORE+1,'/',(len(signal)+CORE-1)//CORE,flush=True)
    target=folder/'all.npy'
    with target.with_suffix('.tmp').open('wb') as f:
        np.save(f,np.concatenate(chunks))
    target.with_suffix('.tmp').replace(target)


if __name__=='__main__':
    if digest(MODEL/'pytorch_model.bin') != WEIGHTS:
        raise ValueError('model hash')
    model, info = Wav2Vec2ForCTC.from_pretrained(MODEL,local_files_only=True,weights_only=True,output_loading_info=True)
    if info['missing_keys'] or info['mismatched_keys']:
        raise ValueError(info)
    model.eval()
    for arg in sys.argv[1:]:
        extract(model,Path(arg))
