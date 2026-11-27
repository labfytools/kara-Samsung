"""Translate retained per-recording measurements into tables and test the stated targets."""
import json
from pathlib import Path
from evidence import write_table

def read(name):
    return json.loads((Path('results')/(name+'.json')).read_text())

def rate(n,d):
    return f'{n}/{d} ({100*n/d:.1f} %)' if d else '—'

def frac(r,k,d='total'):
    return rate(r[k],r[d])

def esc(v):
    return str(v if v is not None else '—').replace('|','\\|').replace('\n',' ')

def table(columns,rows):
    return '\n'.join('| '+' | '.join(esc(v) for v in row)+' |' for row in [columns,['---']*len(columns),*rows])

def main():
    parts=[]; add=parts.append
    cmp=read('comparisons')
    targets=[]
    for r in cmp:
        if r['cohort'] not in ('A-final','B-final','C-final','P-final'):continue
        # The brief has no numerical false-positive cutoff. Zero observed is
        # reported separately; it is not a claim about unobserved recordings.
        m=r['median'];lines=r['lines']
        checks=dict(word300=10*r['at300']>=9*r['total'],word500=20*r['at500']>=19*r['total'],
             line500=lines>0 and 20*r['line500']>=19*lines,median100=m is not None and m<=100,
             monotonic=r['disorder']==0,zero_observed_fp=r['negative_total']>0 and r['negative_accepted']==0)
        complete=r['complete_at500']
        targets.append(dict(case=r['case'],cohort=r['cohort'],method=r['method'],language=r['language'],genre=r['genre'],**checks,
              all_timing=all(checks[k] for k in ('word300','word500','line500','median100','monotonic')),
              actual_export95=None if complete is None or not lines else 20*complete>=19*lines))
    write_table('targets',targets)
    add('# Mesures de qualification')
    add('Les seuils de début utilisent tous les mots annotés au dénominateur. Les médianes et P95 portent sur les mots alignés. Une proposition forcée donne une mesure temporelle conditionnelle à la justesse du texte. Un brouillon LRC exige en plus que chaque mot de la ligne soit soutenu. Les colonnes « LRC ±500 » comptent les lignes entières effectivement exportées, relues et correctement placées parmi toutes les lignes annotées.')
    add('## Chanson entière sur les onze artistes réservés')
    add('La première méthode, A, sélectionne UMX-HQ ou Demucs par ligne et recherche un soutien lexical ou phonétique. La proposition est son horloge avant abstention. B2 évalue les phonèmes chantés sur UMX puis vérifie les mots avec HeartTranscriptor en comparant voix et silence. La comparaison B2 sur ce premier groupe est un transfert. Son propre groupe final figure plus bas.')
    rows=[]
    for r in cmp:
        if r['cohort']!='A-final' or r['method']!='supported':continue
        raw=next(v for v in cmp if v['case']==r['case'] and v['method']=='proposal')
        b=next(v for v in cmp if v['case']==r['case'] and v['method']=='teacher')
        rows.append([r['title'],r['language'],r['genre'],r['total'],frac(raw,'at300'),frac(r,'at300'),frac(b,'at300'),
                     frac(r,'complete_at500','lines'),frac(r,'negative_accepted','negative_total'),frac(b,'negative_accepted','negative_total')])
    add(table(['Titre','Langue','Genre','Mots','Proposition ±300','A soutenus ±300','B2 soutenus ±300','A LRC ±500','A faux acceptés','B2 faux acceptés'],rows))
    add('## Répartition par genre et langue')
    groups=[r for r in read('by-genre-language') if r['method']=='supported']
    add(table(['Langue','Genre','Titres','Alignés/annotés','±100','±300','±500','±1 s','Méd./P95 débuts (ms)','Méd./P95 fins (ms)','Premiers mots de lignes ±500'],
        [[r['language'],r['genre'],r['songs'],frac(r,'aligned'),r['at100'],r['at300'],r['at500'],r['at1000'],
          f"{r['median']} / {r['p95']}",f"{r['end_median']} / {r['end_p95']}",frac(r,'line500','lines')] for r in groups]))
    add('Les métadonnées de genre décrivent la piste entière. Les conditions vocales annotées par un éditeur externe et la densité des paroles figurent dans deux fichiers séparés. Les petites strates décrivent les titres mesurés. [Conditions vocales](results/by-vocal-condition.csv) · [Voix superposées, intervalles et densité](results/recording-conditions.csv) · [Toutes les méthodes par genre](results/by-genre-language.csv)')
    add('## Présence sur quatre puis six autres artistes')
    rows=[]
    for r in cmp:
        if r['cohort'] not in ('B-final','C-final') or r['method']!='teacher':continue
        rows.append([r['title'],r['cohort'],r['language'],r['genre'],frac(r,'aligned'),r['at100'],r['at300'],r['at500'],r['at1000'],
                     r['median'],r['p95'],frac(r,'complete_at500','lines'),frac(r,'negative_accepted','negative_total')])
    add(table(['Titre','Groupe','Langue','Genre','Alignés/annotés','±100','±300','±500','±1 s','Méd. ms','P95 ms','LRC ±500','Faux acceptés'],rows))
    add('Les contrôles incluent les substitutions courantes, les proches phonétiques, les homophones, les insertions et omissions de lignes et les répétitions. Un homophone intentionnellement substitué peut être indiscernable dans le signal. Un mot omis du texte compte comme une occasion manquée. Les onze variantes d’une piste partagent l’audio et une grande partie du texte. [Contrôles par titre et méthode](results/all-controls.csv) · [Effets sur les mots suivants](results/downstream-edits.csv) · [Cibles de la mission par titre](results/targets.csv)')
    add('## Deux enregistrements scellés, du MP3 au LRC')
    add('Les quatre résultats du CLI provenaient du MP3 et du fichier de paroles non minutées officiel. Les annotations de mots et de lignes ont été téléchargées après scellement. La colonne de durée indique le temps écoulé, file locale du laboratoire incluse.')
    add(table(['Piste','Parcours','Mots alignés','±100','±300','±500','±1 s','Méd./P95 débuts (ms)','Lignes émises','LRC ±500','Calcul protégé (s)','Écoulé (s)'],
        [[r['case'],r['method'],frac(r,'aligned'),r['at100'],r['at300'],r['at500'],r['at1000'],f"{r['median']} / {r['p95']}",r['exported'],frac(r,'exported_line500','lines'),r['guarded_compute_s'],r['wall_seconds']] for r in read('sealed')]))
    if Path('results/corroboration.json').exists() and Path('results/corroboration-sealed.json').exists():
        add('## Double soutien acoustique et lexical')
        data=read('corroboration')
        cases={r['case'] for r in data}
        new=set(json.loads(Path('second-cohort.json').read_text())['new_validation'])
        summary=[]
        for label,ns in [('A',cases-new),('B',new)]:
            for mode in ['supported_pair','lexical_pair']:
                rr=[r for r in data if r['case'] in ns and r['method']==mode]
                clean=[r for r in rr if r['control']=='clean'];fake=sum(r['fake'] for r in rr)
                hits=sum(r['false_accepted'] for r in rr);total=sum(r['total'] for r in clean)
                summary.append([label,mode,len(clean),rate(sum(r['aligned'] for r in clean),total),rate(sum(r['at300'] for r in clean),total),
                                rate(sum(r['complete_at500'] for r in clean),sum(r['lines'] for r in clean)),rate(hits,fake)])
        add(table(['Groupe','Règle','Titres','Alignés/annotés','±300','LRC ±500','Faux acceptés'],summary))
        add(table(['Titre scellé','Règle','±300','Lignes exportées','LRC ±500'],[[r['case'],r['method'],frac(r,'at300'),r['complete_lines'],frac(r,'complete_at500','lines')] for r in read('corroboration-sealed')]))
        add('La concordance des deux parcours détermine les repères proposés. Leur exactitude est mesurée contre les annotations indépendantes. La variante lexicale exige l’observation libre de A et le soutien de B2. Une ligne avec un seul mot refusé reste en JSON. [Règle et antériorité](corroboration-design.json) · [Tous les contrôles](results/corroboration.csv)')
    add('## Recherche des phrases et transcription sans texte')
    rows=[]
    for r in cmp:
        if r['cohort']=='P-final':rows.append([r['title'],r['language'],r['method'],frac(r,'at300'),frac(r,'line500','lines'),frac(r,'negative_accepted','negative_total')])
    add(table(['Titre','Langue','Seuil ou témoin','Mots ±300','Lignes ±500','Faux acceptés'],rows))
    rows=[]
    for p in sorted(Path('results').glob('free-*.json')):
        for r in json.loads(p.read_text()):
            if r['stage']=='draft':rows.append([r['case'],r['reference_words'],r['emitted'],r['at300'],r['at500'],r['unmatched_at_any_time'],r['fragments'],r['exact_lines_at500']])
    add(table(['Sans texte','Mots de référence','Émis','±300','±500','Sans correspondance lexicale','Fragments émis','Lignes exactes ±500'],rows))
    add('Les fragments de parole libre sont construits à partir des mots observés par deux décodeurs, puis rapprochés du signal. Le nombre de mots exacts et proches dans le temps est mesuré par un appariement ordonné un-à-un. La segmentation d’un fragment diffère souvent du découpage en lignes des auteurs.')
    add('## Reconnaissance libre contre transcription manuelle')
    names=['turbo','heart','v2','parakeet','mix-turbo','mix-heart','demucs-turbo','demucs-heart']
    lines=[]
    for n in ['embers','hila','crowd','seculaire','peyote']:
        d=read('recognition-'+n)['wer'];engines={r['engine']:r for r in d}
        lines.append([n,d[0]['reference_tokens'],*[f"{100*engines[k]['wer']:.1f} %" if k in engines else '—' for k in names]])
    add(table(['Titre','Tokens Kara','Turbo UMX','Heart UMX','v2 UMX','Parakeet UMX','Turbo mix','Heart mix','Turbo Demucs','Heart Demucs'],lines))
    add('Le WER compte substitutions, insertions et suppressions après normalisation. Un meilleur WER sur un titre ne suffit pas à garantir ses temps de mots. Les libellés Turbo et Heart désignent les décodeurs locaux Vulkan et Parakeet le modèle TDT ONNX CPU. [Mesures anglaises et comparaisons par mot](results/recognition-embers.json) · [Mesures françaises](results/recognition-seculaire.json)')
    add('## Fins de mots, MUSDB18, syllabes et notes tenues')
    ends=read('ends-pooled')
    add(table(['Fin','Mots','Médiane absolue (ms)','P95 absolu (ms)','Médiane signée (ms)','Fins ±300'],[[k,r['scored'],round(r['absolute_median_ms'],1),round(r['absolute_p95_ms'],1),round(r['signed_median_ms'],1),rate(r['at300'],r['scored'])] for k,r in ends.items()]))
    rows=[]
    for r in cmp:
        if r['cohort']=='MUSDB-externe' and r['method'] in ('proposal','supported'):rows.append([r['case'],r['method'],'début mot',frac(r,'at300'),frac(r,'at500'),r['median'],r['p95']])
    for n in ('en001a','en002a','en003a'):
        r=read('syllables-'+n);rows.append([n,'Huang','début syllabe/note',frac(r,'at300'),frac(r,'at500'),r['median'],r['p95']])
    for r in read('held-notes'):rows.append([r['case'],'Huang + UMX',r['language']+' · début mot',frac(r,'at300'),frac(r,'at500'),r['median'],r['p95']])
    add(table(['Enregistrement','Parcours','Référence','±300','±500','Médiane ms','P95 ms'],rows))
    add('MUSDB fournit des débuts de mots. Les groupes de huit mots créés pour son entrée expérimentale ne constituent aucune annotation de ligne. CSD fournit des repères de partition pour une chanteuse et trois enregistrements anglais. Une attaque chantée peut s’écarter du début de note. Les deux essais sur des notes tenues en allemand et en espagnol utilisent le texte imposé. La présence de chaque mot et les frontières de phonèmes restent à qualifier dans ces langues.')
    add('## Horloges de parole et de chant')
    if Path('results/clock-complementarity.json').is_file():
        clocks=read('clock-complementarity')
        add(table(['Titre','Mots','Parole ±300','Chant ±300','Seulement parole','Seulement chant','Oracle par ligne ±300','Oracle par mot ±300'],[
            [r['case'],r['annotated'],r['speech_at300'],r['singing_at300'],r['only_speech'],r['only_singing'],r['oracle_line_at300'],r['oracle_word_at300']] for r in clocks]))
    cp=json.loads(Path('clock-protocol.json').read_text())
    add(f"Nombre de seuils satisfaisant le critère de conservation des références de rap et de chant sur les quatre titres de réglage : {cp['eligible']}. Les colonnes oracle utilisent la vérité terrain pour choisir la meilleure horloge. Elles quantifient la complémentarité des erreurs. [Règle de sélection](clock-design.json) · [Grille](results/clock-grid.json)")
    sep=[]
    for file in sorted(Path('results').glob('separator-*.json')):
        if file.stem=='separator-selection':continue
        results=json.loads(file.read_text());rr={r['method']:r for r in results}
        if 'ft' in rr:sep.append([rr['ft']['case'],rr['ft']['total'],rr['umx']['at300'],rr['demucs']['at300'],rr['ft']['at300'],rr['ft']['at500'],rr['ft']['median'],rr['ft']['p95']])
    add(table(['Titre','Mots','UMX ±300','Demucs ±300','Demucs-FT ±300','FT ±500','Méd. FT (ms)','P95 FT (ms)'],sep))
    if Path('results/manual-phones.json').exists():
        add('## Frontières phonétiques manuelles')
        add(table(['Interprétation NUS','Horloge','Phonèmes alignés','±100','±300','±500','±1 s','Début méd./P95 (ms)','Fin méd./P95 (ms)'],
            [[r['case'],r['clock'],frac(r,'aligned'),r['at100'],r['at300'],r['at500'],r['at1000'],f"{r['median']} / {r['p95']}",f"{r['end_median']} / {r['end_p95']}"] for r in read('manual-phones')]))
        add('L’aligneur reçoit la prononciation manuelle sans ses temps et sans indication des silences. Les sorties des deux horloges sont mesurées sur tous les phonèmes lexicaux. [Protocole NUS](nus-design.json)')
    if Path('results/hfa-selection.json').is_file():
        add('## Tête de chant anglaise HuBERT')
        adapted=[]
        for f in sorted(Path('results').glob('hfa-*.json')):
            if f.stem=='hfa-selection' or f.stem.startswith(('hfa-negatives-','hfa-local-')):continue
            for r in json.loads(f.read_text()):
                adapted.append([r['case'],r['method'],frac(r,'aligned'),frac(r,'at300'),frac(r,'at500'),r['median'],r['p95'],r['end_median']])
        add(table(['Enregistrement','Horloge','Unités alignées','±300','±500','Méd. début','P95 début','Méd. fin'],adapted))
        add('Sur NUS, l’unité est le phonème. Les autres lignes représentent des mots. Le nombre d’unités inconnues et les temps figurent dans les fichiers par piste. [Critère de promotion](hfa-design.json) · [Résultat de sélection](results/hfa-selection.json)')
    if Path('results/hfa-local-selection.json').is_file():
        rows=[]
        for file in sorted(Path('results').glob('hfa-local-*.json')):
            if file.stem=='hfa-local-selection':continue
            for r in json.loads(file.read_text()):
                if r['control']=='clean':rows.append([r['case'],r['method'],r['automatic_windows'],frac(r,'at300'),frac(r,'at500'),r['median'],r['end_median']])
        add(table(['Titre','Horloge par ligne','Fenêtres automatiques','±300','±500','Méd. début','Méd. fin'],rows))
        add('Les fenêtres proviennent des émissions Huang sur toute la chanson. [Règle gelée](hfa-local-design.json) · [Sélection](results/hfa-local-selection.json)')
    if Path('results/source-ranking.json').is_file():
        from collections import Counter,defaultdict
        counts=defaultdict(Counter)
        for r in read('source-ranking'):counts[r['control']][r['decision']]+=1
        add('## Reconnaître la meilleure de deux sources de paroles')
        add(table(['Seconde source','Comparaisons','Source correcte préférée','Préférence erronée','Indéterminées'],[
            [k,sum(v.values()),v['correct'],v['false'],v['abstain']] for k,v in counts.items()]))
        add('Les deux sources sont évaluées contre le même audio. Les formes communes ne peuvent départager les sources. Le résultat conserve les deux textes. [Paires mesurées](results/source-ranking.csv)')
    if Path('results/negative-line-exports.json').is_file():
        from collections import Counter,defaultdict
        groups=defaultdict(Counter)
        for r in read('negative-line-exports'):
            for k in ('artificial_lines','artificial_lines_emitted','artificial_words','artificial_words_retained'):
                groups[r['method']][k]+=r[k]
        add('## Lignes artificielles relues dans les fichiers LRC')
        add(table(['Méthode','Lignes artificielles émises','Mots artificiels retenus'],
            [[k,rate(v['artificial_lines_emitted'],v['artificial_lines']),rate(v['artificial_words_retained'],v['artificial_words'])] for k,v in groups.items()]))
        add('Quatre éditions artificielles par piste préservent les coupures naturelles du texte ajouté. Les deux fichiers exportés ont été relus dans chaque cas. [Résultats par titre et variante](results/negative-line-exports.csv)')
    if Path('results/confidence-bands.json').is_file():
        add('## Indices de fiabilité sur les onze artistes')
        add(table(['Indices observés','Mots réels ±300','Mots réels ±500','Mots artificiels avec cet indice'],
            [[r['evidence'],frac(r,'at300','real_words'),frac(r,'at500','real_words'),r['negative_words']]
             for r in read('confidence-bands') if r['cohort']=='A-final']))
        add('Les deux colonnes temporelles portent sur les textes de référence. Le nombre de mots artificiels dépend du plan de corruption. [Bandes et effectifs](results/confidence-bands.csv)')
    add('## Calcul, rejets et reproduction')
    res=read('resources-summary');add(f"Le journal contient {res['scopes']} exécutions protégées, dont {res['successes']} terminées avec succès, {res['deferrals']} reports et {res['errors']} sorties en erreur. Pics échantillonnés de {res['max_cpu_c']} °C CPU et {res['max_gpu_c']} °C GPU. Mémoire maximale du scope {res['max_scope_mib']} Mio, minimum de mémoire disponible système {res['min_system_available_mib']} Mio. Le délai de file et les essais de recherche s’ajoutent au temps de traitement d’une piste isolée. [Reçus par étape](results/resources.csv) · [Par enregistrement](results/resources-by-case.csv) · [Par opération](results/resources-by-stage.csv)")
    add('Les fichiers détaillés donnent aussi les décalages signés, erreurs de fin, taux de refus, incohérences, comptes aux quatre tolérances et effets sur les voisins. Les données sources restent dans le laboratoire privé. [Comparatif complet](results/comparisons.csv) · [Contrôles négatifs](results/all-controls.csv) · [Erreurs locales d’alignement](results/alignment-diagnosis.csv) · [Fins par titre](results/ends-comparison.csv) · [Protocole et reproduction](EXPERIMENTS.md)')
    target=Path('BENCHMARKS.md');tmp=target.with_suffix('.md.tmp');tmp.write_text('\n\n'.join(parts)+'\n');tmp.replace(target)
if __name__=='__main__':main()
