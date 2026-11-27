"""Audit completeness by protocol, including planned but unevaluated recordings."""
import json
from pathlib import Path

from common import atomic, sha
from evidence import write_table


def read(file):
    return json.loads(Path(file).read_text())


def main():
    catalog = read('results/catalogue.json')
    primary = read('protocol.json')['final']
    second = list(read('second-cohort.json')['new_validation'])
    third = list(read('joint-design.json')['new_validation'])
    phrase = list(read('phrase-design.json')['new_validation'])
    sealed = list(read('sealed-design.json')['recordings'])
    rules = [
        ('A', primary, 'qualification/{}', 'supported'),
        ('B', second, 'verifier/{}', 'teacher'),
        ('A sur B', second, 'qualification/{}', 'supported'),
        ('B sur A', primary, 'verifier/{}', 'teacher'),
        ('C', third, 'joint-{}', 'teacher'),
        ('P', phrase, 'phrases-{}', read('phrase-protocol.json')['threshold']),
        ('CLI A', sealed, 'sealed', 'support'), ('CLI B', sealed, 'sealed', 'teacher'),
        ('C horloges', third, 'clock-{}', 'speech'),
        ('C séparation', third, 'separator-{}', 'ft'),
    ]
    rows = []
    for group, names, pattern, method in rules:
        for case in names:
            target = Path('results', pattern.format(case) + '.json')
            samples = read(target) if target.exists() else []
            matches = [r for r in samples
                if r.get('case') == case and r.get('method') == method and r.get('control', 'clean') == 'clean']
            if len(matches) > 1:
                raise ValueError('multiple clean receipts for ' + case + ' ' + method)
            result = matches[0] if matches else {}
            controls = [r for r in samples if r.get('case')==case and r.get('method')==method
                        and r.get('control','clean')!='clean']
            rows.append(dict(cohort=group, case=case, title=catalog[case]['Title'],
                language=catalog[case]['Language'], genre=catalog[case]['Genre'], method=method,
                status='mesuré' if matches else 'sans mesure complète',
                file=str(target), file_sha256=sha(target) if matches else None,
                artificial=sum(r['fake'] for r in controls) if controls else None,
                false_accepted=sum(r['false_accepted'] for r in controls) if controls else None,
                exported_line500=result.get('exported_line500'),
                **{k:result.get(k) for k in ('total','aligned','unlocated','at100','at300','at500','at1000',
                                             'median','p95','end_median','end_p95','lines','line500','disorder')}))
    write_table('cohort-status', rows)
    counts = {}
    for r in rows:
        d = counts.setdefault(r['cohort'], dict(planned=0, scored=0, pending=[]))
        d['planned'] += 1
        if r['status'] == 'mesuré':
            d['scored'] += 1
        else:
            d['pending'].append(r['case'])
    atomic(Path('results/cohort-completion.json'), counts)


def interim_benchmark():
    from datetime import datetime
    from qualification_report import table
    rows=read('results/cohort-status.json')
    text=['# Mesures de qualification', 'État des reçus vérifiables au '+datetime.now().astimezone().isoformat(timespec='seconds')+'. Les omissions restent explicites. Les statistiques portent sur chaque protocole et sur les enregistrements effectivement mesurés.']
    for cohort in dict.fromkeys(r['cohort'] for r in rows):
        data=[r for r in rows if r['cohort']==cohort]
        text.append('## '+cohort)
        text.append(table(['Enregistrement','Langue','Genre','État','Mots alignés / annotés','±100','±300','±500','±1 s','Début méd. / P95 ms','Fin méd. / P95 ms','Lignes ±500','Faux acceptés / artificiels'],
           [[r['title'],r['language'],r['genre'],r['status'],
             (str(r['aligned'])+'/'+str(r['total'])) if r['total'] is not None else None,
             r['at100'],r['at300'],r['at500'],r['at1000'],
             (str(r['median'])+' / '+str(r['p95'])) if r['median'] is not None else None,
             (str(r['end_median'])+' / '+str(r['end_p95'])) if r['end_median'] is not None else None,
             (str(r['line500'])+'/'+str(r['lines'])) if r['lines'] else None,
             (str(r['false_accepted'])+'/'+str(r['artificial'])) if r['artificial'] else None] for r in data]))
    text.append('Les premières lignes de mots sont évaluées sur l’annotation de lignes. L’export complet et les échecs de présence ont une mesure distincte. [Brouillons réellement relus](results/lrc-coverage.json) · [Mesures par piste](results/cohort-status.csv) · [Temps, mémoire et températures](results/resources.csv) · [Protocoles](EXPERIMENTS.md)')
    dest=Path('BENCHMARKS.md');tmp=dest.with_suffix('.md.tmp');tmp.write_text('\n\n'.join(text)+'\n');tmp.replace(dest)


if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--interim-markdown',action='store_true')
    args=p.parse_args()
    main()
    if args.interim_markdown:
        interim_benchmark()
