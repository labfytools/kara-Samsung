"""Measure actual false-line exports under the natural line breaks of the edit."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from common import sha
from corroborate import decision
from counterfactual import scores
from evaluate import identity
from evidence import write_table
from lexical import observed
from lrc import export, validate
from policy import decide


def layout(source, control):
    mid = len(source) // 2
    if control == 'repeat':
        point, new = mid + 1, [source[mid]]
    elif control == 'insert':
        point, new = mid + 1, [['silver', 'rivers', 'cross', 'tonight']]
    elif control == 'tail':
        point, new = len(source), source[:2]
    elif control == 'extra_section':
        point, new = len(source) // 3, source[:2]
    else:
        raise ValueError(control)
    return source[:point] + new + source[point:], set(range(point, point + len(new)))


def count_export(lines, artificial, rows):
    from collections import Counter
    counts = Counter()
    cursor = 0
    for i, tokens in enumerate(lines):
        group = rows[cursor:cursor + len(tokens)]
        cursor += len(tokens)
        full = bool(group) and all(r is not None for r in group)
        counts['complete_lines'] += int(full)
        if i in artificial:
            counts['artificial_words'] += len(group)
            counts['artificial_words_retained'] += sum(r is not None for r in group)
            counts['artificial_lines'] += 1
            counts['artificial_lines_emitted'] += int(full)
    text = [' '.join(line) for line in lines]
    with TemporaryDirectory(dir='private') as tmp:
        dest = Path(tmp) / 'draft'
        export(dest, text, rows, {'experiment': 'negative_lines'})
        for name, enhanced in [('lines', False), ('words', True)]:
            path = dest / (name + '.draft.lrc')
            actual = validate(path.read_text(), enhanced) if path.is_file() else []
            if len(actual) != counts['complete_lines']:
                raise ValueError('exported line count mismatch')
    return dict(counts)


def run(names):
    inventory = identity()
    table = []
    for name in names:
        text = Path('private/inputs', name, 'lyrics.txt')
        source = [l.split() for l in text.read_text().splitlines()]
        heard = observed(json.loads(Path('private/asr', name + '-turbo.json').read_text()))
        for control in ('repeat', 'insert', 'tail', 'extra_section'):
            lines, added = layout(source, control)
            tokens = [w for line in lines for w in line]
            views, contrasts = {}, {}
            for kind in ('umx', 'demucs'):
                key = name + '-' + kind
                raw = json.loads(Path('private/multilingual', key, control + '.json').read_text())
                if raw['words'] != tokens or raw['text_sha'] != sha(text):
                    raise ValueError('unaltered flattened acoustic input required')
                lp = np.load(Path('private/huang-cache', key + '.npy'), allow_pickle=False)
                views[kind] = raw['rows']
                contrasts[kind] = scores(lp, raw['rows'], inventory, 768/22050)
            # Only the displayed candidate text enters inference. The edit
            # identity and expected line numbers are reserved for scoring.
            a = decide(lines, views['umx'], views['demucs'], heard, contrasts)
            bdata = json.loads(Path('private/verifier', name, control + '.json').read_text())
            if bdata['policy'] != sha('verifier-protocol.json'):
                raise ValueError('incorrect secondary policy')
            b = bdata['rows']
            supported = [r if r and (r['lexical'] or r['acoustic']) else None for r in a]
            pairs = [decision(x, y, 'lexical_pair') for x, y in zip(a, b, strict=True)]
            for method, rows in [('A', supported), ('B2', b), ('lexical_pair', pairs)]:
                counts = count_export(lines, added, rows)
                table.append(dict(case=name, control=control, method=method, **counts))
    write_table('negative-line-exports', table)


if __name__ == '__main__':
    import sys
    run(sys.argv[1:])
