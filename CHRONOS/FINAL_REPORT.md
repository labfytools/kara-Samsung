# Rapport final de CHRONOS

## Décision

Le meilleur parcours mesuré pour le chant avec texte connu utilise le modèle phonétique multilingue de Huang sur une voix isolée. Le choix de la séparation change la précision selon l’enregistrement. Wav2Vec2 phonétique avec Demucs conserve les deux références de rap. Pour un texte dont l’édition est incertaine, le candidat produit un brouillon avec abstention et conserve toutes les propositions pour révision. La publication automatique et la notation du chanteur restent désactivées.

## De la proposition à la ligne de karaoké

| Méthode | Pistes mesurées | Alignés / annotés | Mots ±300 | Mots ±500 | Premiers mots de lignes ±500 | Faux acceptés / introduits | Désordres |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A, proposition sur texte correct | 11/11 | 3649/3649 (100.0 %) | 3483/3649 (95.5 %) | 3520/3649 (96.5 %) | 421/455 (92.5 %) | 732/732 (100.0 %) | 0 |
| A, soutien phonétique ou lexical | 11/11 | 2596/3649 (71.1 %) | 2548/3649 (69.8 %) | 2571/3649 (70.5 %) | 304/455 (66.8 %) | 89/732 (12.2 %) | 0 |
| A, soutien lexical seul | 11/11 | 2107/3649 (57.7 %) | 2090/3649 (57.3 %) | 2103/3649 (57.6 %) | 248/455 (54.5 %) | 15/732 (2.0 %) | 0 |
| HeartTranscriptor, quatre artistes B | 4/4 | 345/713 (48.4 %) | 337/713 (47.3 %) | 339/713 (47.5 %) | 26/131 (19.8 %) | 8/241 (3.3 %) | 0 |
| Même vérification, six artistes C | 6/6 | 1007/1790 (56.3 %) | 944/1790 (52.7 %) | 960/1790 (53.6 %) | 87/270 (32.2 %) | 17/367 (4.6 %) | 0 |

La proposition forcée mesure le minutage quand le texte est juste. Le score de présence ajoute une vérification sur les mots attendus. La colonne des débuts de ligne inclut les lignes dont un autre mot manque encore au brouillon. Les variantes synthétiques partagent le même audio et leur fréquence est imposée par le protocole.

## Épreuve indépendante de bout en bout

Les quatre brouillons sont issus des MP3 et fichiers texte officiels. Leurs empreintes ont été scellées avant l’acquisition des deux séries d’annotations de lignes et de mots. Les deux textes correspondent exactement aux suites de mots de référence après normalisation. Le temps de calcul cumule les scopes du traitement. Le temps écoulé inclut la file partagée avec les autres expériences.

| Enregistrement | CLI | Mots ±300 | Mots ±500 | Début méd. / P95 ms | Lignes affichables correctes / toutes | Correctes / émises | Calcul (s) | Écoulé (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Songwriterz — Back In Time | support | 192/238 (80.7 %) | 193/238 (81.1 %) | 29.3 / 104.8 | 21/46 (45.7 %) | 21/21 | 26.67 | 643.05 |
| Songwriterz — Back In Time | teacher | 128/238 (53.8 %) | 128/238 (53.8 %) | 27.7 / 93.1 | 0/46 (0.0 %) | aucune ligne | 48.302 | 1264.358 |
| LAW' — Mère nature | support | 204/254 (80.3 %) | 205/254 (80.7 %) | 61.0 / 99.3 | 11/36 (30.6 %) | 11/11 | 29.572 | 1347.335 |
| LAW' — Mère nature | teacher | 122/254 (48.0 %) | 124/254 (48.8 %) | 57.1 / 97.3 | 0/36 (0.0 %) | aucune ligne | 53.714 | 1065.989 |

Un couple réellement produit et relu est disponible localement. [LRC standard](private/jobs/job-dc2aa05e3c8e3ee6cd086f187bbda8fa/lines.draft.lrc) · [Enhanced LRC](private/jobs/job-dc2aa05e3c8e3ee6cd086f187bbda8fa/words.draft.lrc) · [Provenance et refus](private/jobs/job-dc2aa05e3c8e3ee6cd086f187bbda8fa/draft.json) · [Quatre reçus](results/sealed.csv)

## Langues, genres et chant mélodique

| Langue | Genre déclaré | Pistes | Conditionnel ±300 | Soutenus ±300 | Soutenus ±500 | Faux acceptés |
| --- | --- | --- | --- | --- | --- | --- |
| English | Hip-Hop | 1/1 | 580/581 (99.8 %) | 439/581 (75.6 %) | 439/581 (75.6 %) | 22/151 (14.6 %) |
| English | Pop | 1/1 | 166/175 (94.9 %) | 148/175 (84.6 %) | 149/175 (85.1 %) | 6/70 (8.6 %) |
| English | RNB | 1/1 | 416/440 (94.5 %) | 242/440 (55.0 %) | 250/440 (56.8 %) | 7/55 (12.7 %) |
| English | Reggae | 2/2 | 537/576 (93.2 %) | 397/576 (68.9 %) | 407/576 (70.7 %) | 14/109 (12.8 %) |
| English | Rock | 2/2 | 354/371 (95.4 %) | 286/371 (77.1 %) | 287/371 (77.4 %) | 22/138 (15.9 %) |
| French | Hip-Hop | 1/1 | 319/336 (94.9 %) | 228/336 (67.9 %) | 228/336 (67.9 %) | 4/45 (8.9 %) |
| French | Pop | 1/1 | 259/268 (96.6 %) | 217/268 (81.0 %) | 217/268 (81.0 %) | 3/72 (4.2 %) |
| French | Reggae | 1/1 | 458/505 (90.7 %) | 344/505 (68.1 %) | 345/505 (68.3 %) | 8/50 (16.0 %) |
| French | Rock | 1/1 | 394/397 (99.2 %) | 247/397 (62.2 %) | 249/397 (62.7 %) | 3/42 (7.1 %) |

Sur *Embers* (rock anglais, développement), la voix HTDemucs avec Huang localise 174/189 débuts à ±300 ms. La tête vocale HTDemucs-FT en localise 176/189, avec une médiane de 76,5 ms. La référence historique était de 82/189 pour Wav2Vec2 et 112/189 pour TIFA automatique. Les 122/189 de TIFA guidé par des repères manuels sont un diagnostic avec oracle. La politique A ne conserve que 68/189 débuts bien placés et deux lignes entières sur 42. La qualité de localisation conditionnelle et la qualité du fichier livré ont donc des dénominateurs différents.

Sur les chansons de rap entières, Wav2Vec2 avec Demucs retrouve 518/521 débuts à ±300 ms en anglais et 338/345 en français. Les médianes sont respectivement de 28,9 et 28,2 ms. Aucun seuil de sélection automatique par ligne testé ne conserve à la fois ces deux références et les deux résultats mélodiques de réglage. Sur des chants tenus supplémentaires, Huang-UMX atteint 134/135 à ±300 ms sur le rock allemand et 448/458 sur le titre espagnol étiqueté hip-hop. Ces deux tests imposent le texte. Le CLI de révision est limité au français et à l’anglais.

Une extraction automatique de densité et de silences a touché des annotations secondaires avant le gel de deux variantes exploratoires. Ces descripteurs ne sont entrés ni dans les entrées moteur ni dans leurs seuils. Les deux artistes scellés possèdent la séparation la plus stricte, jusqu’à la date d’acquisition des annotations. [Registre chronologique](EXPERIMENTS.md)

Les morceaux Jamendo se répartissent par artiste entre développement, réglage et groupes réservés. Leurs genres proviennent du catalogue. Les annotations de difficulté décrivent notamment le mélisme, la voix couverte par le mix et le rap. Deux pistes MUSDB fournissent des débuts de mots sans lignes ni fins annotées. Trois pistes CSD de la même chanteuse utilisent la partition comme approximation des syllabes. Deux interprètes du même titre NUS-48E fournissent une référence phonétique manuelle. Sur leurs 283 phonèmes lexicaux, Huang en place 278 à ±300 ms et Wav2Vec2 en place 282. La prononciation est donnée sans minutage. Les voix superposées, la soul et les prises live n’ont pas de qualification généralisable. [Résultats par chanson et condition](BENCHMARKS.md) · [Frontières phonétiques](results/manual-phones.csv)

## Présence réelle, reconnaissance libre et éditions

| Double soutien sur textes altérés et corrects | Pistes | Mots ±300 | LRC ±500 | Mots artificiels acceptés |
| --- | --- | --- | --- | --- |
| supported_pair | 15 | 1711/4362 (39.2 %) | 11/586 (1.9 %) | 7/973 (0.7 %) |
| lexical_pair | 15 | 1459/4362 (33.4 %) | 8/586 (1.4 %) | 2/973 (0.2 %) |

Le contrôle des retours à la ligne conserve les deux lignes du faux refrain. Sur 15 enregistrements, les nombres de lignes artificielles effectivement exportées sont A 1/90 (1.1 %), B2 0/90 (0.0 %), lexical_pair 0/90 (0.0 %). [Contrôle des brouillons](results/negative-line-exports.csv)

Les deux méthodes en accord gardent l’horloge du premier chemin. Le protocole le plus strict exige aussi une observation lexicale libre. Sur les deux chansons scellées, il conserve 83/238 et 92/254 débuts à ±300 ms et n’émet aucune ligne entière. L’accord entre moteurs est un signal de révision. Les nombres de mots corrects proviennent des annotations indépendantes.

Sur 132 paires de sources complètes confrontées au même enregistrement, le comparateur préfère la bonne source 13 fois, exprime 0 préférences erronées et s’abstient 119 fois. Les deux textes sont conservés. [Contrôles de source](results/source-ranking.csv)

Sans texte initial, le rapprochement Turbo–HeartTranscriptor suivi de Huang produit des fragments. Sur HILA, 49 de leurs 50 mots ont le bon début à ±300 ms sur 322 annotés, et aucune des 58 lignes de référence n’est reproduite intégralement à ±500 ms. Sur *Embers*, aucun fragment n’est exporté. Une transcription indépendante qui manque un mot ne justifie jamais sa suppression du texte source.

Sur les deux fichiers privés de *No Sympathy*, 31 fenêtres sur 31 soutiennent une relation affine. Le temps de la version longue vaut environ 1,01790 fois celui de la courte plus 1,799 s dans la région reconnue. Les durées sont de 96,87 et 134,17 s. Sur 31 lignes communes aux textes, 19 débuts concordent à ±500 ms après transfert, un est en conflit et onze restent indéterminés. Parmi les 14 mots des quatre dernières lignes, zéro reçoit un soutien sur la courte et quatre sur la longue. Le fondu et les limites de couverture empêchent de conclure mot par mot à une absence certaine. Les empreintes, les transferts locaux et les contrôles de coupe, de changement de vitesse, de répétition et de réorganisation sont conservés. [Éditions](results/marley-editions.json) · [Comparaison des lignes](results/edition-source-review.json)

## Fins de mots, échecs et reproductibilité

Fin « pulse » sur 3502 mots annotés. Erreur médiane absolue 129.3 ms et P95 4450.0 ms. [Détail des fins](results/ends-comparison.csv)

Fin « vocal » sur 3502 mots annotés. Erreur médiane absolue 66.4 ms et P95 4407.4 ms. [Détail des fins](results/ends-comparison.csv)

Le modèle direct audio–texte, les variantes phonétiques, les fenêtres TIFA et les 56 variantes archivées de Qwen ont été comparés ou réaudités. Le treillis de phrases conserve plusieurs occurrences et accepte les omissions, mais son seuil admissible ne récupère pas de localisation utile au réglage. Le masquage acoustique fait reculer le moins bon titre de réglage de 7,45 points. Le classifieur combiné gagne 4,74 points, sous le seuil préenregistré de cinq. L’adaptateur SingAlign-HuBERT et ses fenêtres automatiques ne passent pas leur critère de promotion sur les deux titres anglais. [Échecs et causes](FAILURES.md) · [Recherche](RESEARCH.md)

Sur Embers, la limite de durée du treillis rapide faisait perdre 20 fins admissibles et sous-évaluait 196 autres scores parmi 1 344 positions sondées. Une variante exacte par blocs a été vérifiée par recomposition exhaustive. Au seuil −7 sur embers, les débuts de lignes à ±500 ms passent de 20 à 20 sur 42. Au seuil −7 sur hila, les débuts de lignes à ±500 ms passent de 29 à 29 sur 58. Cette correction du calcul demande une validation comme vérificateur de présence sur de nouvelles pistes. [Audit numérique](results/phrase-duration-audit.json)

HeartTranscriptor fonctionne localement sur Vulkan. Le premier échec historique de conversion et la perte des segments décodés avaient deux causes distinctes. La conversion F16 a été vérifiée sur les 763 857 920 coefficients. Sur 24 décisions de token contrôlées, le F16 donne 24 choix identiques au FP32, contre 19/24 pour le Q5 sur les mêmes caractéristiques. Sur HILA, une seconde exécution indépendante UMX-Huang donne les mêmes 322 observations et la transcription libre les mêmes 299 repères. [Intégrité](results/heart-integrity.json) · [Répétabilité](results/repeatability.json)

## Machine, lecteurs et licences

Sur le Ryzen 7 8845HS et la Radeon 780M, UMX utilise ONNX CPU, Huang et Demucs utilisent PyTorch CPU, Turbo et HeartTranscriptor utilisent Vulkan. Les 559 scopes contrôlés ont produit 486 réussites, 66 reports et 7 sorties en erreur. Le maximum échantillonné est de 92.5 °C CPU et 79.0 °C GPU. Le pic de mémoire du scope vaut 3313.1 Mio, le minimum disponible système 3692.7 Mio. Le plafond était de 8 Gio par scope. Le temps créneau par créneau, les motifs de protection et les reprises sont disponibles. [Ressources](results/resources-by-stage.csv)

Le lecteur Kara associé à Strawberry accepte les deux fichiers et restitue les mêmes temps de lignes. Il retire les balises de mots au décodage. Le JSON conserve ces repères pour un futur surlignage ou une interface de révision.

Le binaire Strawberry 1.2.31 a lu un FLAC synthétique dans un espace isolé jusqu’à 4.27 et 4.26 s respectivement. Les traces donnent 0 et 0 ouverture du LRC voisin. Cette configuration native ne fournit donc pas le surlignage par mot recherché. Aucune session de lecture de l’utilisateur n’a été sollicitée. [Standard](results/native-player-lines.json) · [Enhanced](results/native-player-words.json)

Le dépôt Huang est sous MIT. Une autorisation distincte de redistribution du checkpoint reste à établir. Les poids TIFA et SingAlign sont sous CC BY-NC-SA 4.0, HeartTranscriptor et Wav2Vec2 phonétique sous Apache-2.0. Les modèles Demucs et l’export UMX-HQ exigent de conserver et vérifier les conditions de la version distribuée. Les droits musicaux et ceux des annotations restent propres à chaque corpus. Les poids, pistes, textes et brouillons de chansons ne sont pas versionnés. [Manifestes](results/models.json) · [Compléments](results/model-extensions.json) · [Corpus et sources](RESEARCH.md)

## Utilisation et intégration proposées

Le CLI local, le contrôle de provenance, le banc de qualification, le validateur des deux formats et le comparateur de sources sont utilisables en laboratoire. Sur une chanson admissible, le CLI crée un nouveau dossier privé et y conserve les mots refusés. Les deux parcours peuvent être comparés dans un brouillon supplémentaire. La première intégration proposée est une interface de révision qui montre le texte entier, les raisons de refus et les lignes réellement exportables. La préparation et les priorités de partie doivent rester celles de Kara. Le moteur de notation attend une qualification distincte des fins de mots, syllabes et phonèmes. [Commande et reproduction](README.md) · [Architecture](ARCHITECTURE.md) · [Plan d’intégration](INTEGRATION_PLAN.md)

Le contrôle d’intégrité a examiné 164 fichiers admis. Échecs d’identité 0. Kara et Hyprwhspr étaient active et active à la clôture. Le témoin Git du worktree de production est identique à celui relevé pendant la mission. Le nettoyage a retiré 1009 fichiers audio temporaires générés par CHRONOS. [Audit](results/local-audit.json) · [Nettoyage](results/cleanup.json)

Les 30 tests CHRONOS et 12 tests ciblés de Kara ont réussi. Les deux noyaux ont passé leur vérification C17 et le noyau des phrases ses contrôles ASan/UBSan. La correction ultérieure à la prédiction scellée concerne la marque UTF-8 et les séparateurs LRC. [Reçu des tests](results/test-verification.json)

Le banc a contrôlé 188 lignes de mesure sur texte propre et 2068 lignes de mesure sur texte altéré. [Vérification](results/verification.json)

Au terme du budget, ces comparaisons restent incomplètes — C horloges (rapfr, country2, pop2fr), C séparation (pop2fr). [État exact des pistes](results/cohort-status.csv)

La vérification intégrale de toutes les extensions ne dispose pas d’un reçu final de réussite. Les tableaux terminés conservent leurs propres identités.

Les essais ont eu lieu sur la branche locale `experiment/chronos` du worktree isolé. Le dépôt de production, les originaux et les LRC préexistants ont été préservés. Aucun déploiement, fusion ou push. Le registre des expériences et le journal Git documentent les lots validés. [Registre complet](EXPERIMENTS.md) · [Historique des évolutions](CHANGELOG.md)
