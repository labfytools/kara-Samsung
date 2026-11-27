# Proposition d’intégration dans Kara

## Condition d’entrée

Le laboratoire produit des brouillons privés. L’intégration demande une décision distincte du propriétaire de Kara et une qualification par usage. Le défilement de lignes et l’évaluation de la justesse vocale demandent des validations différentes. Un chant tenu exige une fin fiable et une région vocale pertinente avant de pouvoir servir de référence de notation.

## Lecture et identité

1. Partir du fichier choisi et de sa durée décodée. Indexer l’analyse par l’empreinte de l’enregistrement, du texte brut, de sa source, de sa langue, de la version de chaque modèle et de la politique d’acceptation.
2. Traiter chaque source de paroles comme une proposition éditoriale. Conserver le texte et les lignes d’origine même lorsqu’un passage reste incertain. Associer les variantes et leurs justifications à une édition précise.
3. Réutiliser le mécanisme de préparation, de priorité à la partie et de cache de Kara. L’admission doit interrompre les traitements lourds lors d’une préparation interactive ou d’une partie. La séparation de voix est temporaire. Les reçus, les émissions et les identités suffisent à reprendre un calcul.
4. Alimenter le lecteur existant avec les débuts de lignes vérifiés. Pour le surlignage par mot et le futur moteur de chant, lire les intervalles et décisions du JSON. Le lecteur actuel de Kara élimine les balises de mots lors du décodage LRC. Un mot absent ou refusé garde sa place dans le texte et une observation nulle.
5. Conserver le rôle du parcours Wav2Vec2 phonétique déjà qualifié pour le rap. Une éventuelle sélection automatique doit utiliser les indices acoustiques du passage et sa stabilité. Une étiquette globale de genre ne décrit pas une alternance de rap, refrain chanté et instrumental.
6. Avant publication, tester chaque configuration sur d’autres artistes et éditions avec les seuils de la mission, les fins pour la notation, les faux acceptés par type et les lignes entières réellement exportables. Inclure des passages à chœurs et des versions live annotés. Un fichier de brouillon peut être proposé à la révision humaine pendant cette qualification.

## Compatibilité contrôlée

Les brouillons standards et Enhanced LRC sont relus avec le véritable parseur du worktree Kara. Le composant `bin/paroles-strawberry` synchronise les lignes sur la position de lecture de Strawberry par MPRIS. Les balises Enhanced sont éliminées au niveau de `parse_lrc`. Un appel direct de `read_lrc` du programme installé dans le worktree a rendu les mêmes couples (début, texte) pour le LRC standard et Enhanced. Les marques mot à mot de l’interface proviennent de la référence préparée ou d’un calibrage mémorisé. [Reçu du test de lecture](results/player-compatibility.json)

Un essai audio dans une salle et un test visuel de l’application finale restent à effectuer après accord. [Parseur Kara](../bin/_paroles_lrc.py) · [Lecteur Kara](../bin/paroles-strawberry)

La version installée de Strawberry est 1.2.31. L’inspection du tag officiel montre que le fournisseur LRCLIB exploite les paroles en texte clair et que l’affichage intégré utilise du texte. Sur le binaire installé, deux lectures d’un FLAC synthétique avec un LRC voisin, standard puis Enhanced, ont progressé au-delà des deux repères de 1,02 et 4,04 secondes. Le traçage des ouvertures du processus et de ses enfants compte huit ou neuf ouvertures audio et aucune consultation du chemin du LRC. Le test utilisait un bus privé, Qt hors écran et un puits GStreamer virtuel synchronisé. [Exécution standard](results/native-player-lines.json) · [Exécution Enhanced](results/native-player-words.json). L’export confirmé concerne le lecteur Kara associé à Strawberry. [Source Strawberry 1.2.31](https://github.com/strawberrymusicplayer/strawberry/tree/19d8c0b8ce5bae37e73c41b3552d3502217b3175)

## Distribution et retour arrière

Garder le choix des poids explicite avant toute distribution, en particulier les conditions de TIFA et des corpus audio. Livrer séparément les références et leurs licences lorsque leur diffusion est autorisée. Créer les sorties avec exclusion de collision, puis publier un manifeste complet en dernier. Une éventuelle activation dans Kara devra être réversible au niveau du préparateur, et laisser disponibles tous les LRC précédents.

Pour une première interface de révision, présenter le texte source intégral, les lignes affichables et les motifs de refus. Une comparaison de sources peut demander un examen du passage qui les distingue. Le moteur de notation a besoin d’une référence intégrant la fin audible et les passages sans voix. Le banc distingue la probabilité d’un phonème sur une trame, la vraisemblance d’un mot sous le décodeur et les taux mesurés sur un morceau annoté. Aucun de ces indices bruts ne constitue une probabilité calibrée de justesse du joueur.
