"""Audit the existing evidence labels. Reference times enter the evaluator only."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path

from common import sha
from evidence import write_table

LABELS = ('aucun', 'phonétique', 'transcription', 'transcription et phonétique')


def evidence_label(row):
    if row is None:
        return 'sans proposition'
    return LABELS[2 * int(row['lexical']) + int(row['acoustic'])]


def study(cohorts):
    from preliminary import gold
    policy = sha('protocol.json')
    results = []
    for cohort, names in cohorts.items():
        for case in names:
            truth, _ = gold(case)
            folder = Path('private/decisions') / case
            counts = defaultdict(Counter)
            for file in sorted(folder.glob('*.json')):
                data = json.loads(file.read_text())
                if data['policy'] != policy:
                    raise ValueError('unexpected evidence policy')
                for row, index in zip(data['rows'], data['index'], strict=True):
                    # Synthetic edits change the prevalence. Measure artificial
                    # tokens on their own and never fit a presence posterior.
                    if file.stem != 'clean' and index is not None:
                        continue
                    counter = counts[evidence_label(row)]
                    if index is None:
                        counter['negative_words'] += 1
                    elif math.isfinite(truth[index][0]):
                        counter['real_words'] += 1
                        if row is not None:
                            delta = abs(row['start'] - truth[index][0])
                            counter['at300'] += int(delta <= 0.30000001)
                            counter['at500'] += int(delta <= 0.50000001)
            if sum(c['real_words'] for c in counts.values()) != sum(math.isfinite(a) for a, _ in truth):
                raise ValueError(f'incomplete clean prediction for {case}')
            for label, counter in counts.items():
                results.append(dict(cohort=cohort, case=case, evidence=label, policy_sha256=policy,
                                    **{k: counter[k] for k in ('real_words', 'at300', 'at500', 'negative_words')}))
    write_table('confidence-observations', results)
    summary = {}
    for item in results:
        key = (item['cohort'], item['evidence'])
        state = summary.setdefault(key, Counter())
        state['songs_with_label'] += 1
        for field in ('real_words', 'at300', 'at500', 'negative_words'):
            state[field] += item[field]
    write_table('confidence-bands', [dict(cohort=k[0], evidence=k[1], policy_sha256=policy, **v) for k, v in summary.items()])


def explain(path):
    # Verify the immutable job before relating an observation to development
    # counts. The command only reads the draft and writes JSON to stdout.
    path = Path(path)
    receipt = json.loads((path / 'complete.json').read_text())
    if sha(path / 'draft.json') != receipt['files']['draft.json']:
        raise ValueError('draft hash mismatch')
    draft = json.loads((path / 'draft.json').read_text())
    if receipt['identity'][3] != 'support' or receipt['identity'][1] is None:
        raise ValueError('this evidence table describes method support with supplied lyrics')
    rows = json.loads(Path('results/confidence-bands.json').read_text())
    dev = {r['evidence']: r for r in rows if r['cohort'] == 'développement et réglage'}
    policy = draft['provenance'].get('policy_sha256')
    if not dev or policy != sha('protocol.json') or any(r['policy_sha256'] != policy for r in dev.values()):
        raise ValueError('evidence labels belong to a different policy')
    print(json.dumps(dict(recording=receipt['identity'][0], source_draft=sha(path / 'draft.json'),
        observations=sha('results/confidence-bands.json'), reference_counts=dev,
        lines=[[dict(word=w['text'], evidence=evidence_label(w['observation']) if w['observation'] else 'abstention')
                for w in line['words']] for line in draft['lines']]), ensure_ascii=False))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('draft', nargs='?', help='expliquer un brouillon A du CLI')
    args = p.parse_args()
    if args.draft:
        explain(args.draft)
    else:
        a = json.loads(Path('protocol.json').read_text())['final']
        b = json.loads(Path('second-cohort.json').read_text())['new_validation']
        study({'développement et réglage': ['embers', 'hila'], 'A-final': a, 'B-transfert': list(b)})
