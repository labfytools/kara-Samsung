"""Read the temporary native-player trace without publishing paths, logs, or user configuration."""
import json
import re
import sys
from pathlib import Path
from common import atomic, sha


def main(mode, directory):
    trace = (directory / 'trace').read_text(errors='replace').splitlines()
    # Count successful opens separately from probes for absent files and
    # reject runs that never read our synthetic audio.
    def successes(suffix):
        return sum('openat' in l and 'probe.' + suffix + '"' in l and re.search(r'= \d+\s*$', l) is not None for l in trace)
    audio = successes('flac')
    playback = (directory / 'playback').read_text().strip()
    position = float((directory / 'position').read_text().strip())
    if audio == 0 or playback != 'Playing' or position < 4.2:
        raise ValueError('native playback not observed')
    result = dict(format=mode, source_lrc_sha256=sha('examples/format/' + mode + '.draft.lrc'),
                  binary_sha256=sha(Path.home() / 'Tools/Strawberry/usr/bin/strawberry'),
                  version=(Path.home() / 'Tools/Strawberry/VERSION').read_text().strip(),
                  title='CHRONOS-Probe', status=playback, position_s=position,
                  audio_file_opens=audio, sidecar_file_opens=successes('lrc'),
                  sidecar_path_mentions=sum('probe.lrc' in l for l in trace), trace_sha256=sha(directory / 'trace'),
                  observed='lecture locale démarrée sur un bus privé avec Qt offscreen et un puits audio virtuel')
    atomic(Path('results/native-player-' + mode + '.json'), result)


if __name__ == '__main__':
    main(sys.argv[1], Path(sys.argv[2]))
