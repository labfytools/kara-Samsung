#!/bin/bash
set -eu
u=https://raw.githubusercontent.com/jhuang448/LyricsAlignment-Multilingual/ca1a3923d6c8bf7d20eefa1080f3f104a6173d38
mkdir -p private/huang
for f in model.py utils.py LICENSE checkpoints/checkpoint_Baseline; do python fetch_verified.py "$u/$f" "private/huang/${f##*/}" huang.sha256; done
sha256sum -c huang.sha256
