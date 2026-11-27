#!/bin/bash
set -eu
mkdir -p private/model
url=https://huggingface.co/mikezzb/wav2vec2-base-singing/resolve/b78973e50eff425b5d00acae97103fd89e7fabe3
for f in config.json preprocessor_config.json pytorch_model.bin; do python fetch_verified.py "$url/$f" "private/model/$f" singing.sha256; done
echo '750a6754d5dc0262695479a5f0d9526534ec3e743c6a7483400ad95d41fe2f82  private/model/pytorch_model.bin' | sha256sum -c -
python fetch_verified.py https://raw.githubusercontent.com/mikezzb/lyrics-sync/e3b845e9dd401772ac8d80fc606e5d7d58b5811a/vocab.json private/model/vocab.json singing.sha256
sha256sum -c singing.sha256
