# CHRONOS

Laboratoire local de génération de paroles synchronisées pour Kara. La branche expérimentale est `experiment/chronos`. Les sources et tableaux sont sous `CHRONOS/` dans ce worktree. Les pistes, les émissions, les paroles privées et les brouillons réels sont dans `CHRONOS/private/`, exclu de Git.

## Produire un brouillon

Depuis Kitty, sur la machine auditée, lancer les commandes ci-dessous depuis le laboratoire. Une session dispose de son propre budget, limité à 180 minutes. La première commande ouvre une nouvelle session après clôture de la précédente.

```bash
cd ~/Documents/Development/CHRONOS/CHRONOS
python run-session.py 90
OPENBLAS_NUM_THREADS=1 python candidate.py "/chemin/vers/le morceau.flac" --lyrics "/chemin/vers/les paroles.txt" --language fr
```

Le programme imprime le chemin d’un résultat privé. `draft.json` conserve chaque mot et chaque abstention. `proposals.json` garde les hypothèses forcées pour le diagnostic. Les deux fichiers `*.draft.lrc` contiennent uniquement les lignes complètes soutenues. Un résultat peut donc comporter beaucoup d’hypothèses et très peu de lignes affichables. Le choix d’une langue explicite est préférable pour un titre court ou bilingue. Le parcours phonétique couvre l’anglais et le français. Sans texte, omettre `--lyrics`. Le candidat conserve la transcription libre à réviser et peut écrire de courts fragments LRC quand Turbo, HeartTranscriptor et la localisation phonétique fournissent les indices prévus. Pour tester le second vérificateur avec du texte, utiliser `--method teacher --word-ends vocal`. Les dossiers de résultat sont créés sans toucher au répertoire du fichier musical.

Le CLI accepte un fichier musical de plus de 0,2 seconde et de moins de 10 minutes. Le texte fourni doit être en UTF-8, compter au plus 3 000 mots et 64 000 octets et contenir les retours à la ligne souhaités. Les marqueurs éditoriaux entre crochets et les balises demandent une préparation distincte qui conserve la source. Une durée ou une langue hors domaine donne un manifeste d’abstention. Un texte invalide donne une erreur explicite.

Pour valider un brouillon existant ou suivre un calcul, utiliser les commandes suivantes.

```bash
PYTHONPATH=../bin python lrc.py examples/format/words.draft.lrc enhanced
watch -n 5 ./status
tail -F private/live.log
```

Le suivi thermique périodique peut être activé dans un deuxième terminal avec `python -u watch.py >> private/live.log`. Le garde matériel de chaque processus fonctionne indépendamment de cet affichage. Après les travaux, `touch private/done` clôt le suivi de la session.

## Reproduire la qualification

Les scripts ciblent deux worktrees frères, `kara-Samsung/` pour le runtime local préexistant et `CHRONOS/` pour la branche expérimentale issue de `7c1d5d2`. Ils réemploient les deux interprètes Python de Kara, le modèle vocal ONNX, le cache Demucs et le moteur Vulkan déjà installés. Les versions, poids et empreintes sont dans [le manifeste des modèles](results/models.json) et [le relevé des runtimes](results/runtimes.json). Les dépendances du phonémiseur sont disponibles dans le site Python de l’essai phoneme-ctc-test local. Ces dépendances rendent ce laboratoire reproductible sur cette machine. Il ne constitue pas un paquet autonome à installer sur une autre machine.

```bash
bash fetch-phones.sh
bash fetch-direct.sh
bash fetch-model.sh
python fetch-corpus.py
python prepare-inputs.py
python fetch-external.py
python external-input.py
python fetch-csd.py
python second-input.py
./heart-setup
./build-teacher
./fetch-v2.sh
python fetch-tdt.py
./reproduce tests
```

Les téléchargements sont publics et entrent exclusivement dans le répertoire privé. Les scripts de téléchargement de MUSDB et CSD lisent des plages de l’archive distante. Ils contrôlent les membres sélectionnés et n’envoient aucune donnée audio locale.

Pour relancer la première qualification, passer les titres réservés au lanceur. Ce lanceur calcule aussi Demucs sur chaque chanson pour le comparatif scientifique. Le CLI destiné à une chanson isolée ne l’exécute que lorsque sa règle d’admission acoustique le demande.

```bash
./qualify-audio peyote falling fire wrong rnb popen statement rockfr reggaefr popfr confession
./qualify-external
PYTHONPATH=../bin OPENBLAS_NUM_THREADS=1 python evaluate.py peyote falling fire wrong rnb popen statement rockfr reggaefr popfr confession
./run syllables.py en001a en002a en003a
```

Les scripts d’expérience et les critères de sélection figurent dans [le carnet d’expériences](EXPERIMENTS.md). Les seuils initiaux sont figés dans [le protocole](protocol.json). Les mesures publiées, y compris les refus et les comparaisons par langue et genre, sont dans [les benchmarks](BENCHMARKS.md). La [recherche](RESEARCH.md), [l’architecture](ARCHITECTURE.md), [le registre des échecs](FAILURES.md), [le plan d’intégration](INTEGRATION_PLAN.md) et [le rapport final](FINAL_REPORT.md) documentent ce que le moteur peut actuellement faire.

## Reprise et confidentialité

Les traitements lourds d’une session passent par un verrou exclusif et un scope systemd utilisateur. Un refus matériel libère le scope. Les fragments de séparation et les fenêtres ASR terminées possèdent des reçus d’identité. Les recherches de paramètres et le dépouillement réemploient les émissions locales. Les résultats complets sont publiés par renommage et les JSON de contrôle sont écrits de manière atomique. Les entrées, poids ou versions différents produisent une nouvelle identité là où le cache la vérifie. Les prototypes exploratoires sont reproductibles par relance et ne possèdent pas tous la même granularité de reprise.

Les marqueurs d’acceptation sont des indices expérimentaux. Ils ne sont pas des probabilités calibrées. Le moteur ne déplace ni ne réécrit les fichiers musicaux, n’installe aucun service et n’active aucune publication dans Kara.

## Passer d’un résultat à sa preuve

Le tableau de qualification part de l’annotation par enregistrement, puis donne le nombre de mots corrects, le nombre de refus et les lignes réellement affichables. Chaque pourcentage reste accompagné de son dénominateur. Les résultats JSON et CSV sont sous `results/`. Les dossiers de brouillon d’une chanson réelle sont référencés dans [la liste des exemples](results/lrc-coverage.json). L’exemple redistribuable du dépôt utilise un texte créé pour le test. [Provenance de l’exemple](examples/format/draft.json)

Les variantes de recherche supplémentaires se lancent avec `./reproduce phones`, `./reproduce hfa`, `./reproduce sources` et `./reproduce sealed`. Le service de Kara et le dossier musical restent sous le contrôle de l’application de production. L’audit conserve la branche, les empreintes des modifications préexistantes, les capteurs et la vérification des entrées. [Audit local](results/local-audit.json)

Après deux appels du candidat avec `--method support` et `--method teacher` sur le même enregistrement et le même texte, la commande suivante génère un brouillon commun. Le chemin choisi par chaque appel est imprimé sur sa dernière ligne.

```bash
PYTHONPATH=../bin python corroborate.py "$sortie_support" "$sortie_teacher" --mode lexical_pair
```

Pour deux propositions de texte différentes évaluées par le même parcours A, `PYTHONPATH=../bin python source_rank.py "$source_1" "$source_2"` retourne les comptes distinctifs et une préférence pour examen quand les preuves suffisent.

Le lecteur d’indices du parcours A vérifie l’empreinte du brouillon, puis décrit chaque mot et les nombres d’observations de référence associées à son type de preuve. Les contrôles artificiels figurent dans une colonne distincte. Pour examiner le résultat localement, utiliser `PYTHONPATH=../bin python confidence_study.py "$sortie_support"`. [Mesures par type de preuve](results/confidence-bands.csv)

Pour rejouer les mesures complémentaires sur les entrées préparées, `./reproduce clocks` compare les deux horloges, `./reproduce separators` compare les séparateurs avec les stems standard du premier parcours et `./reproduce joins` confronte les deux décisions par mot. Une fois toutes les prédictions disponibles, `./consolidate primary`, `./consolidate all` et `./reproduce receipts` régénèrent les tableaux et leurs contrôles. `PYTHONPATH=../bin python cohort_status.py` liste les pistes déjà mesurées dans [l’état des cohortes](results/cohort-status.csv). Un décompte manquant y conserve son statut explicite.
