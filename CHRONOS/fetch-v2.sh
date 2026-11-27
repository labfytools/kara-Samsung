#!/bin/bash
set -eu
cd "$(dirname "$0")"
dir=private/whisper-v2
mkdir -p "$dir"
if [[ ! -f $dir/large-v2.bin ]]; then
 curl --fail --location --max-time 360 --retry 1 'https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-large-v2-q5_0.bin' -o "$dir/large-v2.part"
 echo "3a214837221e4530dbc1fe8d734f302af393eb30bd0ed046042ebf4baf70f6f2  $dir/large-v2.part" | sha256sum -c -
 mv "$dir/large-v2.part" "$dir/large-v2.bin"
fi
echo "3a214837221e4530dbc1fe8d734f302af393eb30bd0ed046042ebf4baf70f6f2  $dir/large-v2.bin" | sha256sum -c -
wroot="$HOME/.local/share/hyprwhspr/pywhispercpp-src"
sed 's/WHISPER_AHEADS_LARGE_V3_TURBO/WHISPER_AHEADS_LARGE_V2/' ../native/src/_kara_dtw.c > "$dir/adapter.c"
cc -std=c17 -O2 -Wall -Wextra -Werror -I "$wroot/whisper.cpp/include" -I "$wroot/whisper.cpp/ggml/include" "$dir/adapter.c" -L "$wroot" -Wl,-rpath,"$wroot" -lwhisper -o "$dir/decoder"
