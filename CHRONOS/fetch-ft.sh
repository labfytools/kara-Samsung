#!/bin/bash
set -eu
cd "$(dirname "$0")"
dir=private/demucs-ft; name=04573f0d-f3cf25b2.th
mkdir -p "$dir"
hash=f3cf25b222c4eed7cd49dd8b2c9597d50c18bd154090f7b919cfa5f93cf22c49
if [[ ! -f "$dir/$name" ]]; then
 curl -fLsS --max-time 120 "https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/$name" -o "$dir/model.part"
 [[ "$(sha256sum "$dir/model.part" | cut -d' ' -f1)" == "$hash" ]]
 mv "$dir/model.part" "$dir/$name"
fi
[[ "$(sha256sum "$dir/$name" | cut -d' ' -f1)" == "$hash" ]]
