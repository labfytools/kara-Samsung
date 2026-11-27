#!/bin/bash
set -eu
mkdir -p private/schufo
u=https://raw.githubusercontent.com/schufo/lyrics-aligner/72be8a14b9126c201e0b8920513764c44ccd3f9e
for f in model.py align.py model_parameters.pth files/phoneme2idx.pickle LICENSE; do python fetch_verified.py "$u/$f" "private/schufo/${f##*/}" schufo.sha256; done
u=https://raw.githubusercontent.com/cmusphinx/cmudict/74790861f652b15e4ac49015a90074ad62a27690
for f in cmudict.dict LICENSE; do python fetch_verified.py "$u/$f" "private/schufo/cmu-$f" schufo.sha256; done
sha256sum -c schufo.sha256
