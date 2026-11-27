# Carnet d’expériences

## Séquence et séparation des données

L’audit a précédé les écritures dans le worktree expérimental. Les trois références historiques ont été vérifiées contre les empreintes des enregistrements et des fichiers d’annotations. Le premier lot a établi le calcul des erreurs et l’export. Le premier candidat a été figé dans le commit `133a102`, avant le dépouillement des onze artistes du lot final. Les résultats relatifs à *Embers* ont guidé le développement et ceux de HILA ont servi au réglage.

Le second protocole porte sur la validation lexicale. La liste de six artistes supplémentaires a été enregistrée avant le dépouillement de leurs résultats. Deux servent au développement et au réglage, les quatre autres fournissent une nouvelle validation. *Peyote* et le premier titre MUSDB avaient déjà livré des mesures quand cette seconde étude a commencé. Chaque rapport conserve son périmètre de validation. [Premier protocole](protocol.json) · [Deuxième groupe](second-cohort.json) · [Règle de sélection](verifier-design.json)

## Registre

| Expérience | Prédiction et mesure | Reproduction ou preuve |
|---|---|---|
| Correspondance directe mix et texte | Encodeurs audio et texte, chemin monotone. Mesure du début de chaque mot et de sa ligne sur deux chansons entières. | `campaign embers hila`, `direct.py`, `score.py`, `results/embers.csv`, `results/hila.csv` |
| CTC chant sur caractères | Émissions par fenêtres, cache lié à l’audio, alignement par caractères anglais. Comparaison mix et voix. | `acoustic.py`, `trials.py`, mêmes tableaux de développement |
| CTC chant multilingue | Comparaison mix, voix UMX et voix Demucs. Passe additionnelle avec la voix de démonstration des auteurs pour vérifier l’implémentation. | `develop`, `umx-run`, `multilingual.py`, `results/exploratory.csv` |
| Contraintes de durée | Pénaliser les blancs internes d’un mot afin d’éviter que le chemin s’étire sur une section instrumentale. | `duration.py`, familles `duration` du tableau exploratoire |
| Fusion phonétique | Combiner au niveau des états acoustiques les émissions de chant et celles d’un modèle de parole. Les symboles disponibles dans un seul inventaire gardent leur provenance. | `phonetic.py`, `fusion.py` |
| Transposition et affinement | Rééchantillonner à plusieurs vitesses et hauteurs, reporter les trames sur l’horloge originale, comparer mélange de distributions et produit. Tester séparément le raffinement local. | `augment.py`, `compare-views.py`, `refine.py` |
| Refrains et phrases | DTW acoustique sur occurrences répétées et chemin temporel partiel qui tolère les lignes non trouvées. | `repeats.py`, `retrieval.py`, `results/retrieval.json` |
| TIFA local | Fenêtres de lignes sélectionnées par les indices de chant. Aucune borne manuelle transmise à TIFA dans cet essai. | `tifa_local.py embers` sous `./run`, tableau exploratoire |
| Régression historique | Décodage phonétique indépendant sur UMX et Demucs. Comparaison aux reçus historiques forcés et à omission uniforme. | `legacy.py`, `phonetic.py`, `results/historical.csv`, `results/exploratory.csv` |
| Alignement et abstention | Proposition acoustique, choix de source par ligne, soutien acoustique ou transcription libre. Les témoins forcés et les mots soutenus sont examinés séparément. | `qualify-audio`, `evaluate.py`, `results/qualification/` |
| Reconnaissance libre | Compter les éditions lexicales après la normalisation de Kara. Comparer Turbo, large-v2, Heart et Parakeet. Conserver distincts le WER et les vrais repères temporels. | `asr.py`, `parakeet.py`, `alt-recognize`, `recognize-views`, `asr-study.py` |
| Vérification audio/silence | Évaluer le texte attendu sous les mêmes états textuels sur la voix et sur le silence. Les mots vrais et les témoins modifiés sont scorés dans leur contexte. | `build-teacher`, `teacher.py`, `verifier_study.py`, `verifier-design.json` |
| Masquage local | Masquer trois motifs alternés sur l’horloge audio. Comparer le motif qui masque le plus des phonèmes proposés avec celui qui en masque le moins. La règle de promotion est définie avant la comparaison de réglage. | `occlusion.py`, `occlusion_fit.py`, `occlusion-design.json` |
| Réalignement après suspicion | Grouper un passage faiblement expliqué en un état acoustique inconnu. Mesurer les mots voisins et les dommages sur le texte correct. | `partial_realign.py`, `results/partial-embers.json`, `results/partial-hila.json` |
| Source entière étrangère | Présenter toutes les paroles d’une autre chanson de même langue. Les unités absentes du vocabulaire de la transcription de référence forment un sous-ensemble négatif identifiable. | `other_source.py`, `results/foreign-*.json` |
| Fin audible et syllabe | Suivre l’énergie et la périodicité sur la voix séparée, en conservant les débuts. En a cappella, mesurer séparément les relations entre séquence de syllabes et positions de notes. | `endtime.py`, `end-study.py`, `syllables.py`, `results/ends-*.json`, `results/syllables-*.json` |
| Éditions réelles et contrôlées | Ajuster l’horloge entre deux enregistrements, puis tester des coupes et changements de vitesse connus. Rechercher des horloges locales lors d’un réordonnancement, d’une répétition ou d’un ajout étranger. | `editions.py`, `edition-test.py`, `edition_pieces.py`, `piece-test.py`, `results/editions-*.json`, `results/pieces-embers.json` |
| LRC en conditions d’usage | Compter les lignes complètes que le lecteur affiche après arrondi au centième. Relire à la fois la version standard et celle à balises par mot. | `candidate.py`, `export-evidence.py`, `lrc.py`, exemples privés et fixture de format |

## Contrôles et interprétation

Les variantes couvrent des substitutions rares et fréquentes, des voisins orthographiques ou phonétiques, des homophones de langue, une ligne inventée, un refrain répété, une omission, une fin supplémentaire et une section ajoutée au milieu. Les variantes utilisent la séquence de mots et les retours à la ligne, jamais les temps manuels. Les indices reliant une variante à sa référence servent à évaluer les suppressions, les insertions et les voisins immédiats. Le protocole distingue un faux accepté, un mot présent refusé, un mot absent du texte soumis et un mot reconnu avec un repère temporel erroné.

Un homophone de même réalisation peut être impossible à distinguer par le signal seul. Sa substitution est une erreur vis-à-vis du texte éditorial de référence. Les faux positifs mesurés portent sur la distribution construite pour cet essai. La fréquence de paroles erronées dans la bibliothèque privée est inconnue.

La médiane et le 95e percentile décrivent les observations réellement produites. Les proportions aux tolérances ont pour dénominateur tous les mots annotés de la chanson. Un refus ne peut donc augmenter la couverture utile. Un contrôle de paroles manquantes conserve le mot retiré dans ce dénominateur. Les groupes additionnent les compteurs et regroupent les erreurs individuelles avant de prendre un percentile. Les tableaux par piste permettent de voir les échecs masqués par un groupe de plusieurs titres.

## Reproduction ciblée

Les scripts Python de calcul sur Torch s’exécutent avec le lanceur `./run`. Les scripts de mesure seuls peuvent être exécutés avec `PYTHONPATH=../bin OPENBLAS_NUM_THREADS=1`. L’évaluateur du premier protocole vérifie l’enregistrement, le texte, l’identité de la voix et, pour le score, les références de temps. Les sorties destinées au calcul se trouvent dans `private/`. Les reçus détaillent l’heure, le backend, les capteurs et les reports.

```bash
./run teacher.py embers heart en full
./run teacher.py hila heart en full
./second-audio countryfr jazzfr
PYTHONPATH=../bin OPENBLAS_NUM_THREADS=1 python verifier_study.py fit
./second-audio blues metal metalfr indiefr
PYTHONPATH=../bin OPENBLAS_NUM_THREADS=1 python verifier_study.py blues metal metalfr indiefr
PYTHONPATH=../bin OPENBLAS_NUM_THREADS=1 python evidence.py
```

Le dernier script rassemble les reçus et les mesures des prototypes. Les temps d’inférence communs à plusieurs variantes ne doivent pas être comptés douze fois. Une mesure d’accord entre modèles ne tient lieu de vérité terrain dans aucun tableau.

## Cohortes et accès aux annotations

| Groupe | Rôle et taille | Accès du moteur |
|---|---|---|
| Embers et HILA | Développement et réglage historiques du premier candidat | Audio et texte non minuté |
| A | 11 nouveaux artistes, premier protocole figé | Texte extrait des lignes officielles sans coordonnées |
| Country FR et jazz FR | 2 artistes supplémentaires de développement/réglage pour les vérificateurs | Audio et texte non minuté |
| B | 4 nouveaux artistes du test de présence HeartTranscriptor | Audio et texte non minuté |
| C | 6 autres artistes pour le classifieur, la transcription libre et les horloges | Audio, texte pour les voies conditionnelles. Aucun texte pour la transcription libre |
| P | 4 autres artistes, recherche locale CTC des phrases | Texte et séquence des lignes |
| CLI scellé | 2 autres artistes, anglais et français | MP3 et fichier texte officiel. Téléchargement des deux jeux d’annotations après scellement des quatre sorties |
| MUSDB18 et CSD | 2 chansons de MUSDB18 et 3 titres d’une même chanteuse pour CSD | Références lexicales pour MUSDB, syllabes de la partition pour CSD |
| Notes tenues | 2 pistes supplémentaires, allemand et espagnol | Audio et fichier texte officiel. Annotations acquises après les prédictions |

Une première version du tableau de suivi a calculé automatiquement la densité et le plus long intervalle non annoté sur les cohortes A, B, C et P. Cette opération est intervenue après le gel des méthodes A, B2 et du classifieur, et avant la sélection finale des seuils d’horloge et de recherche des phrases. Aucun de ces descripteurs n’a été consulté pour choisir un seuil ou transmis à un moteur. Ce calcul a ensuite été retiré du suivi partiel. La procédure des deux titres scellés offre une garantie plus forte, puisque leurs fichiers de temps étaient physiquement absents avant la prédiction. Pour les autres cohortes, les fonctions de réglage n’ouvrent que les quatre titres autorisés. L’extraction du texte conserve les sauts de ligne éditoriaux. Pour les contrôles du banc, la description de l’édition sert à reconstruire ces sauts de ligne, puis à mesurer refus et faux acceptés.

## Expériences complémentaires reproductibles

- `./clock-audio` puis `clock_study.py` comparent Wav2Vec2 phonétique et Huang sur les mêmes voix et mesurent le choix automatique par ligne. Les seuils admis doivent préserver les deux références historiques de rap et les deux chansons mélodiques de développement. [Plan](clock-design.json)
- `./free-audio` puis `free_study.py` mesurent la transcription sans paroles de référence, jusque dans les fragments affichables. [Plan](free-protocol.json)
- `./phrase-audio` puis `phrase_study.py` cherchent des occurrences distinctes sur toute la chanson, autorisent les sauts et réalignent les mots à l’intérieur du chemin retenu. Le seuil des insertions est choisi sur quatre artistes avant les quatre artistes P. [Plan](phrase-design.json)
- `./mix-study`, `./ft-study` et `ft_score.py` évaluent le mix direct, UMX, Demucs et sa variante spécialisée pour les voix. `signal-study.py` calcule aussi les erreurs des fins après extension sur une activité vocale continue.
- `./repeatability-study` recalcule sur HILA le stem, la matrice des émissions et une transcription libre. La relecture d’un résultat de CLI déjà scellé teste séparément l’idempotence.
- `./parity-study` compare FP32 CPU contre F16 et Q5 GPU pour trois extraits et huit histoires de tokens par extrait, sur les mêmes caractéristiques acoustiques, puis sur PCM natif. Cette expérience évalue des choix de tokens locaux. La qualité musicale et le WER sur chansons entières se mesurent séparément.
- `./reproduce sealed` produit et vérifie le scellement. `./consolidate primary` puis `./consolidate all` dépouillent les reçus de la campagne complète. `qualification_report.py` fabrique les tableaux lisibles à partir des résultats machine.

Ces séparations portent sur nos réglages locaux. Jamendo et MUSDB sont aussi des benchmarks publics utilisés dans la littérature. Une disjonction complète entre les données d’apprentissage de chaque grand modèle amont et ces enregistrements n’a pas été démontrée. Les résultats restent descriptifs par artiste lorsque la strate ne comprend qu’un morceau.

### Repères phonétiques manuels

`./manual-phones` prépare les deux interprétations NUS-48E retenues par numéro de chanson. Le programme projette la suite des phonèmes ARPAbet dans l’inventaire de chaque modèle. Les positions et la quantité de silences manuels sont retirées avant inférence. La disponibilité de la prononciation correcte constitue un oracle **symbolique**. Le score phonétique ne représente donc pas un système complet partant du texte orthographique. Les deux titres partagent une chanson et deux interprètes. [Sélection et identités](nus-design.json)

`./hfa-study` utilise la tête anglaise SingAlign sur le mix vocal UMX. Le décodeur local reçoit des émissions calculées sur 16 s avec contexte de 2 s de chaque côté, puis traite la chanson complète. Il compare la branche CTC et le décodeur de trames et frontières. Un mot absent du dictionnaire CMU garde une place sans repère. Les contrôles séparés couvrent substitution, homophone, refrain répété et omission. Cette tête possède sa propre règle de sélection fixée avant les premiers résultats. [Plan et versions](hfa-design.json)

### Comparaison des textes concurrents

`./rank-sources` teste la préférence par formes propres sur onze enregistrements, onze altérations par enregistrement et une chanson étrangère de la même langue. Cette étude rétrospective exige une preuve positive sur les passages distinctifs et peut s’abstenir même lorsqu’un des textes est effectivement meilleur. Les comptes de choix corrects, fausses préférences et abstentions utilisent toutes les paires du contrôle. [Règle](source-rank-design.json)

Le dépouillement des indices A utilise les deux indicateurs déjà présents dans la politique figée. Pour chaque enregistrement et chaque combinaison, il compte les mots réels bien localisés à ±300 et ±500 ms ainsi que les mots introduits qui ont reçu cette combinaison. Le nombre de faux mots par variante est fixé par construction. Il ne représente pas leur fréquence dans une bibliothèque. Cette analyse descriptive a été ajoutée après les premiers résultats du groupe A. [Observations par piste](results/confidence-observations.csv)

Le premier banc reconstruit les lignes du stimulus à partir de la liste de mots modifiée. Deux lignes ajoutées à la fin ou au milieu y formaient une seule séquence contiguë. Le contrôle complémentaire `negative_lines.py` matérialise les véritables retours à la ligne du texte soumis avant le choix acoustique. Il conserve les émissions et les mots des quatre éditions artificielles, réexécute la sélection de lignes et relit chaque export avec le lecteur standard et Enhanced. La liste des lignes introduites intervient au dépouillement. [Lignes étrangères effectivement exportées](results/negative-line-exports.csv)

Le test `./reproduce native-reader` démarre le binaire installé de Strawberry dans des espaces privés de montage, processus, réseau et D-Bus. Deux lectures synthétiques franchissent les deux repères LRC. Les mesures portent sur les ouvertures de fichiers et la position MPRIS. Le test ne mesure pas le rendu visuel sur l’écran de l’utilisateur. `./reproduce native-tests` contrôle les bornes et les étiquettes CTC répétées avec AddressSanitizer et UndefinedBehaviorSanitizer.

Le treillis rapide de recherche de phrases conserve la meilleure origine par état malgré une limite de durée. Quand cette origine expire, un second chemin plus récent a parfois déjà été perdu. `phrase_limit_check.py` compare des fins régulièrement espacées à une recomposition exacte sur la fenêtre admissible, sans annotation temporelle. Sur 1 344 positions d’Embers, il retrouve 20 scores finis perdus et en améliore 196 autres. La variante `./run phrase_exact.py embers en-us` résout des blocs sur une fenêtre temporairement élargie puis recalcule les fins dont l’origine optimale enfreint la limite. Ses scores ont été vérifiés contre 172 recompositions exhaustives sur une fixture. Les expériences mélodiques reprennent les coupures de score prédéfinies. [Audit des écarts](results/phrase-duration-audit.json)
