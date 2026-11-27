#!/bin/bash
set -eu
mkdir -p private/model
url=https://huggingface.co/mikezzb/wav2vec2-base-singing/resolve/b78973e50eff425b5d00acae97103fd89e7fabe3
for f in config.json preprocessor_config.json pytorch_model.bin; do curl -fsSL --retry 2 --max-time 360 "$url/$f" -o private/model/$f; done
echo '750a6754d5dc0262695479a5f0d9526534ec3e743c6a7483400ad95d41fe2f82  private/model/pytorch_model.bin' | sha256sum -c -
curl -fsSL https://raw.githubusercontent.com/mikezzb/lyrics-sync/e3b845e9dd401772ac8d80fc606e5d7d58b5811a/vocab.json -o private/model/vocab.json
sha256sum -c singing.sha256
