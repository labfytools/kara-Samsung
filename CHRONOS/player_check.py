"""Exercise the Strawberry overlay's actual file reader without starting a player or GTK window."""
import runpy
from pathlib import Path
from common import sha,atomic

def main():
    reader=Path('../bin/paroles-strawberry')
    impl=runpy.run_path(str(reader),run_name='chronos_player_probe')
    folder=Path('examples/format');a=impl['read_lrc'](folder/'lines.draft.lrc');b=impl['read_lrc'](folder/'words.draft.lrc')
    if not a or a!=b or any(len(v)!=2 for v in a):raise ValueError('Kara reader compatibility')
    install=Path.home()/'Tools/Strawberry/VERSION'
    atomic(Path('results/player-compatibility.json'),dict(program='bin/paroles-strawberry',sha256=sha(reader),
           parser_sha256=sha('../bin/_paroles_lrc.py'),call='read_lrc',standard_lines=len(a),enhanced_lines=len(b),
           line_text_and_time_identical=a==b,standalone_word_timing_returned=False,native_strawberry_version=install.read_text().strip(),gui_tested=False))
if __name__=='__main__':main()
