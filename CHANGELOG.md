# Journal des changements

## En développement

- Permettre de télécharger un seul titre d’un album YouTube Music et de rechercher son LRC depuis la fenêtre d’import.

- Donner la priorité aux recherches de paroles par artiste, y compris pendant la pause des téléchargements audio.

- Chercher en priorité les LRC dans l’album de l’artiste et essayer les variantes d’écriture du titre.

- Porter le plafond local de LRCLIB à 40 000 requêtes par jour et la cadence maximale à 60 requêtes par minute.

- Envoyer l’identifiant public de Parole pour bénéficier du quota client enregistré de LRCLIB.

- Importer un fichier LRC local depuis les détails d’un morceau en conservant son minutage d’origine.

- Référencer Lyricsify dans les sources de LRC pour la consultation manuelle.

- Ajouter un bouton dans la colonne Titre pour lancer une recherche sur un morceau sans LRC.

- Afficher les recherches de LRC en cours et les réceptions audio au-dessus du journal de maintenance.

- Rétablir le journal en direct sous le bilan des LRC de la session.

- Limiter le panneau de maintenance aux LRC téléchargés pendant la dernière session et aux sources qui les ont fournis.

- Réexaminer les LRC ligne par ligne avec la file persistante et afficher les versions d’origine mot à mot compatibles avec le fichier local.

- Privilégier les LRC d’origine avec des repères mot à mot exploitables et garder le premier LRC à la ligne compatible en repli.

- Porter le plafond local de LRCLIB à 20 000 requêtes par jour et conserver le délai minimal de deux secondes entre requêtes.

- Rechercher les LRC d’origine piste par piste dès leur classement, pendant le téléchargement du reste de l’album. Préserver les LRC fournis et reprendre les recherches interrompues depuis la file persistante.

- Élargir le budget journalier local de LRCLIB, distinguer les envois des reports de quota et remettre en file les LRC reportés après une recherche manuelle.

- Ajouter LRC Lyrics Library, Myaanee et le cache public KuGou à la recherche de LRC. Proposer une vérification manuelle pour les réponses KuGou dont l’édition est incertaine et consulter les variantes LRC d’Unison.

- Rétablir les suggestions d’albums pendant une suspension des téléchargements pour réponses vidéo ambiguës. Afficher le motif quand les suggestions échouent.

- Suspendre l’économiseur d’écran Samsung tant que Kara TV 2.2.3 est au premier plan et le rétablir à la sortie.

- Rechercher les LRC d’origine auprès de lrc.red et d’Unison, en journée et la nuit. Afficher les crédits dans Parole et sur Kara TV 2.2.2.

- Privilégier l’édition de la piste lors de la recherche de LRC. Réutiliser les réponses exactes de LRCLIB, afficher les résultats LRC séparément et indiquer la prochaine échéance des quotas.

- Rendre l’import d’albums accessible depuis la bibliothèque, le raccourci Parole et Ctrl+I. Rouvrir la fenêtre d’import dans l’application existante.

- Archiver le retour micro logiciel, la notation, les moteurs acoustiques et leurs tests. Réserver BlackBox au diagnostic d’affichage et à la lecture des captures.

- Retirer le salon du service Arch Linux. Partager l’affichage Strawberry entre le navigateur local et la Samsung. Garder la file de lecture et les imports dans Parole.

- Afficher les paroles de Strawberry en plein écran sur la Samsung, avec surlignage des mots d’origine, pause, pochette et texte simple. Version Tizen 2.2.0.

- Limiter les tâches nocturnes à la récupération des LRC d’origine manquants. Conserver les quotas, les recherches sans résultat et la progression entre les redémarrages.

- Revenir au karaoké classique avec le mix d’origine, le tour suivant automatique et l’écoute micro préalable. Retirer la notation, la reconnaissance vocale et la préparation acoustique du parcours. Conserver les fonctions de bibliothèque Parole.
- Afficher la lecture Strawberry et sa pochette sur la TV avant et après la partie. Passer au jeu à l’ouverture du salon. Mettre à jour le client Samsung en version 2.1.0 et versionner les ressources JavaScript mobiles.

- Régler séparément la musique et le retour vocal, vérifier la sortie PipeWire et entendre le micro avant le départ. Consigner les niveaux de la chaîne dans BlackBox.

- Ouvrir le salon avec le fichier audio sélectionné, afficher le LRC original et réserver Turbo à la reconnaissance du chanteur. Archiver les traitements de minutage IA et conserver les recherches multisources.

- Compléter les débuts de ligne CHRONOS manquants avec ceux du LRC lorsque le texte correspond.
- Consigner les erreurs et protections de la préparation CHRONOS, Turbo et Demucs dans BlackBox, avec leurs étapes et codes de sortie disponibles.
- Préparer le minutage CHRONOS d’une partie pendant la lecture, réutiliser le LRC et proposer le chant sans note lorsque seule la synchronisation est disponible.
- Générer les paroles manquantes d’un artiste dans la file Parole, proposer une relecture ciblée et permettre le chant expérimental sans note sur le mix original. Conserver la provenance dans CHRONOS et BlackBox.

- Rechercher progressivement les paroles depuis les tags, comparer les réponses ambiguës et afficher le résultat exclusif de chaque titre avec le rendement des fournisseurs.

- Mutualiser les quotas, les recherches concurrentes et le cache par fournisseur de paroles. Ajouter le tableau de bord, les repères au mot LRCLIB et le lecteur facultatif d’une sauvegarde SQLite.

- Autoriser les recherches de paroles d’artiste et d’import pendant la lecture Strawberry. Donner la priorité à la recherche manuelle et permettre l’annulation d’une réponse HTTP en attente.

- Rechercher les paroles et les LRC de tous les albums locaux d’un artiste, avec suivi et annulation depuis Parole.
- Reprendre les recherches différées des albums importés, privilégier les LRC vérifiés et conserver le texte simple dans un fichier séparé.
- Préparer les brouillons CHRONOS des nouveaux textes dans le parcours nocturne, sans lancer Demucs.

- Proposer le défilement expérimental CHRONOS sur la sélection, avec les paroles complètes et l’abstention pour les repères incertains.
- Rejouer des alignements et les comparer sur une capture BlackBox V3, sur la même chronologie que la musique, le microphone et le score.

- Capturer dans BlackBox la référence textuelle et temporelle du tour, avec lecture vérifiée dans Studio.

- Réarmer la préparation nocturne sur secteur stable capot fermé et confirmer les coupures transitoires sans poursuivre les calculs sur batterie.
- Autoriser une durée nocturne illimitée explicitement choisie (`0`), avec les protections énergétiques et matérielles conservées.
- Permettre un plafond thermique nocturne explicite de 95 °C, sans relever les valeurs par défaut.
- Distinguer la pression mémoire partielle et complète pendant les calculs nocturnes, avec une pause globale après interruption.
- Traiter le PSI comme indicateur pour les calculs lourds capot fermé, sans supprimer les réserves de RAM.
- Prioriser le calcul capot fermé sans plafond de charge CPU/GPU/disque et utiliser six threads Demucs.
- Utiliser douze threads Demucs en mode nocturne capot fermé.
- Réserver 20 % de la RAM disponible au système capot fermé, sans seuil d’occupation du swap.
- Appliquer le mode intensif aux préparations nocturnes capot ouvert comme fermé.
- Adapter le budget LRCLIB à sa documentation, écarter les fournisseurs épuisés avant les requêtes et planifier des brouillons locaux en repli.

- Afficher en parallèle les débits et la vérification USB ainsi que l’indexation Android, avec un bilan des temps par phase dans la console.
- Publier les pistes vérifiées pendant les transferts suivants et livrer leur reçu à l’index V2 dès le tri.
- Traiter les pochettes indépendamment des paroles et du minutage, et notifier chaque fichier associé dès sa publication.
- Mettre à jour les contributions du lexique local piste par piste à partir des références vérifiées et des corrections approuvées.
- Lire les tags ordinaires de l’index avec TagLib lorsque le lecteur est disponible, et conserver le repli FFprobe.
- Appliquer le classement manuel au tag d’album des imports concernés et vérifier le PCM avant une correction sauvegardée.

- Réutiliser les versions des paroles et des métadonnées pendant la réconciliation de Parole et éviter les écritures SQLite pour les pistes inchangées.
- Intégrer les publications et enrichissements d’import dans une file durable fusionnée par piste, avec réutilisation des tags vérifiés.
- Actualiser les pages et agrégats de Parole en arrière-plan et conserver les sélections pendant les publications.
- Conserver la même signature Strawberry lors d’une lecture ciblée et d’une réconciliation.
- Surveiller les changements externes par répertoire et réconcilier les notifications perdues en protégeant la lecture et Kara.
- Identifier chaque cycle et flux BlackBox V3, pseudonymiser les joueurs, publier les blocs WAV atomiquement et réserver le micro témoin à une sélection explicite.
- Capturer le PCM reçu avant le filtrage réseau et le mix Kara après les faders, borner la synchronisation réseau par échange d’horloges et exiger l’accord individuel pendant le tour.
- Vérifier les recouvrements par cycle, afficher le prévol et produire un rapport BlackBox avec rejeu chronologique, comparaison de tolérances et export expurgé.
- Conserver les entrées PCM exactes du Turbo préparé avec accord vocal, les tokens natifs et les temps de décodage, puis permettre le rejeu d’un appel vérifié.
- Comparer hors ligne la paire microphone et sortie sur une fenêtre commune avec WebRTC AEC3, Speex et le signal inchangé.
- Associer les reçus de rendu Tizen et les marqueurs humains à leur cycle, et relever la pression mémoire et les ressources avec une cadence adaptable.
- Ouvrir BlackBox Studio dans Parole pour gérer la capture, examiner les sessions, parcourir les formes d’onde et rejouer le score.
- Ajouter les modes Calibration et Benchmark, les annotations versionnées et des perturbations reproductibles appliquées uniquement hors ligne.
- Exposer le crédit mot par mot et recalculer le score final d’un tour à partir de ses décisions et de sa couverture historique.
- Exporter sur demande les pistes du comparatif AEC pour l’écoute locale et associer les réglages de capture au tour.
- Libérer le verrou d’admission du PCM pendant la création et la synchronisation d’une session BlackBox.
- Signaler les fenêtres sans décision, les répétitions observées et les décisions de score incohérentes dans le rapport BlackBox.
- Identifier les sorties et paramètres audio du cycle, puis vérifier leur compatibilité avec un reçu de calibration explicite.
- Comparer le moteur SPA de PipeWire Echo Cancel hors ligne et vérifier les empreintes des trames communes aux candidats.
- Comparer Turbo, CTC et les variantes phonétiques sur le même PCM BlackBox, avec WER sur transcription humaine fournie.
- Diagnostiquer le budget de plusieurs heures, les cas négatifs du score et la reprise d’une capture synthétique interrompue avant l’essai physique.
- Rendre l’accès à BlackBox Studio visible dans les paramètres de maintenance de Parole.

- Réserver la préparation nocturne aux références locales ou déjà obtenues tant que les fournisseurs de références sont indisponibles.
- Répéter un extrait de brouillon trois fois et le ralentir à 80 % en préservant la hauteur, avec arrêt sur reprise de Kara ou de Strawberry.
- Retirer la provenance vérifiée lorsqu’un audio ou sa référence change de version.
- Préparer les titres munis d’un texte local sans lancer de recherche quand les fournisseurs de minutage sont indisponibles.
- Annuler une correction de brouillon sans écriture et garder l’historique d’annulation dans le format en cours.
- Distinguer les publications locales, les brouillons, les validations et les reports dans le bilan horaire, quotidien et capot fermé.
- Conserver la provenance réelle des corrections de texte et de minutage, avec ou sans brouillon Turbo.
- Donner un tour aux références locales même lorsque le réseau est disponible et exporter les LRC déjà intégrés sans requête fournisseur.
- Attendre que Kara possède son nom D-Bus avant de terminer le démarrage du service.
- Traiter les correspondances PCM locales même quand les quotas des fournisseurs sont épuisés.
- Écouter les passages incertains d’un brouillon sur le mix ou la voix déjà séparée.
- Enregistrer les refus d’accès HTTP des fournisseurs de paroles et appliquer leur temporisation avant de réessayer.
- Mesurer le décalage et la dérive des repères Turbo en réservant des blocs d’annotations pour leur évaluation.
- Mesurer la part des paroles annotées conservée par des seuils d’activité vocale sur chanson entière.
- Rejouer les pistes AEC BlackBox lorsque le moniteur et le témoin partagent leurs cycles PipeWire.
- Ajouter le banc reprenable de comparaison du mix, du stem vocal et de ses variantes, avec repères indépendants et mesures mémoire.
- Afficher les passages écartés d’un brouillon et permettre de rejoindre leurs repères dans Strawberry.
- Afficher le 95e percentile de latence des fournisseurs et mesurer les refus LRCLIB liés à une édition différente.
- Qualifier pour le lexique les corrections manuelles dont l’audio et les paroles ont gardé la version validée.
- Indexer l’ordre de la liste Parole pour accélérer la lecture des premières pages.
- Actualiser seulement les lignes modifiées dans la liste Parole et préserver la sélection.
- Réutiliser les paroles vérifiées entre éditions lorsque le PCM est identique, avec des fichiers associés et leur provenance.
- Limiter l’extraction des fenêtres BlackBox aux pistes WAV de leur dossier de capture.
- Journaliser la mesure PSI et la mémoire disponible ayant suspendu un calcul de maintenance.
- Produire les brouillons Turbo sur le mix sans réserver une séparation Demucs inutilisée.
- Rallumer les écrans Sway à la réouverture confirmée après un débranchement et une veille sur batterie.
- Comparer les contextes Turbo de 5 à 50 mots sur 50 titres, avec confirmation acoustique des substitutions. Conserver cette méthode dans le banc d’essai.
- Étendre les requêtes LRCLIB aux variantes de crédits et de graphie en conservant les contrôles d’identité.
- Mettre en file les transcriptions nocturnes sans référence et proposer des brouillons éditables avec des observations Turbo réutilisables.
- Proposer les correspondances Unison par ISRC dans les détails, avec le lien et le crédit d’origine.
- Supprimer le plafond et l’intervalle globaux de la maintenance réseau, isoler les temporisations par fournisseur et compter les paroles et LRC publiés par heure.
- Traiter les recherches indépendantes en parallèle et alterner les lots réseau avec une seule préparation Kara.
- Qualifier expérimentalement des contextes Turbo issus d’un lexique local en excluant les morceaux d’évaluation du corpus.
- Armer l’inhibiteur de capot avant la fermeture sur secteur, confirmer le verrouillage Sway avant l’extinction et porter la durée nocturne par défaut à huit heures.
- Alterner la préparation Kara avec les recherches et vérifications capot fermé, même sans fenêtre Parole, et conserver un bilan par catégorie.

- Mettre en pause les nouvelles requêtes YouTube dès une limitation explicite ou une série de réponses ambiguës, conserver la temporisation après redémarrage et regrouper les diagnostics des demandes à vérifier. Les autres sources restent éligibles.

- Déclencher la fin de mesure yt-dlp uniquement à la fin du corps audio ou à l’entrée en conversion, y compris lorsque yt-dlp exécute des postprocesseurs avant le téléchargement.

- À la reprise d’un lot, préparer en priorité les albums encore en attente et conserver les tentatives interrompues ou en échec pour la suite du même lot.

- Alterner les sources d’un lot dès la préparation des albums, prendre en compte l’attente de créneau dans le choix entre éditions équivalentes et afficher l’origine des limites dans Parole.

- Libérer le créneau global pendant la résolution YouTube et transférer la conversion yt-dlp à la file de traitement, en conservant le profil réseau du fournisseur et les fichiers de reprise.

- Figer les compteurs au début de chaque mesure pour permettre au régulateur de monter après une réduction en production. Consigner les essais sur des originaux CC0 d’Internet Archive.

- Supprimer le plafond local de 512 Kio/s, partager les travailleurs audio entre les parcours CLI et Parole et permettre au régulateur de remonter avant la fin de publication d’un album.

- Distinguer les pistes qui reçoivent des octets des créneaux occupés par une connexion ou une conversion.

- Appliquer l’accent Lavender aux barres d’import avec un thème GTK local qui impose une autre couleur.

- Préserver l’exécution de la maintenance quand une recherche est préparée à partir d’une édition ou d’une piste manquante.

- Régler le plafond global des téléchargements audio entre 1 et 20, avec priorité manuelle, adaptation à la cadence et aux ressources, et statistiques de transfert mesurées.

- Alimenter les créneaux de transfert par piste depuis plusieurs albums du même lot, avec publication audio et enrichissement indépendants.

- Donner à la liste des imports toute la hauteur disponible et garder le bouton Historique au pied de la fenêtre.

- Retirer immédiatement les lots effacés, y compris les échecs, de la file visible et de ses compteurs. Permettre le retrait individuel et conserver les reçus et les résultats de reprise.

- Nettoyer l’historique des imports par sélection, résultat ou durée, avec une visibilité partagée entre Parole et la salle et des compteurs centrés sur la file.
- Suspendre les téléchargements et enrichissements actifs de la file d’import, conserver leurs reçus de reprise et partager l’état confirmé entre Parole et le mobile.
- Publier l’audio des imports gérés avant les recherches de paroles et de pochettes. Confier l’enrichissement à la file de maintenance persistante.
- Mutualiser les recherches de texte et de LRC, limiter les requêtes par fournisseur et conserver les résultats vérifiés et les absences confirmées.
- Afficher la cadence mesurée des imports et de l’enrichissement, instrumenter les attentes et limiter les lectures sous le verrou de publication.
- Conserver l’artiste sélectionné dans les imports de discographie confirmés et distinguer ce classement des crédits audio.
- Autoriser l’enrichissement pendant un transfert audio lorsque Kara est disponible.
- Regrouper les dossiers d’édition de manière réversible, avec reçu de déplacement, associations par album et conservation des pistes et de leurs fichiers associés.
- Ajouter la sélection multiple d’artistes, l’aperçu des fichiers, la confirmation et l’annulation dans Parole.
- Conserver aussi l’artiste de discographie dans les demandes de salle enregistrées avant approbation.
- Apprendre le délai et le taux de correspondance par langue, genre et forme de paroles. Allonger la temporisation lorsque des erreurs HTTP se répètent.
- Réveiller la maintenance à l’admission des albums et enchaîner les tâches d’enrichissement prêtes.
- Rétablir le bouton de synchronisation USB Labfy dans l’en-tête de Parole, avec aperçu, suivi des opérations vérifiées et bilan dans la catégorie `SYNC`.
- Exclure les imports en attente et les répertoires techniques de Kara dès l’inventaire USB.
- Afficher l’espace Android, les compteurs incrémentaux et les mesures USB. Ajouter la suspension avec reprise et l’abandon explicite d’un plan interrompu.
- Transmettre les déplacements d’albums du registre Parole pour éviter les recopies USB lorsqu’une ancienne version Android est identique.

- Documenter dans `AGENTS.md` les périmètres de commit, les contrôles avant chaque commit et la séparation entre développement et agent de recherche Parole.
- Conserver le parcours Kara V2 avec salle mobile, démarrage TV autonome, BlackBox, mixage et file d’import persistante commune au bureau et au mobile. Voir `docs/kara-v2.md` et `docs/parole-imports.md`.
- Aligner les textes sans minutage avec Turbo et publier un LRC seulement après validation acoustique de toutes ses lignes. Réutiliser les préparations et pistes Demucs sur preuve d’identité PCM.
- Indexer la bibliothèque en lecture seule côté Strawberry et traiter les recherches et vérifications par une file de maintenance persistante. Ajouter le registre de fournisseurs et l’appel Codex isolé, soumis à un quota local.
- Afficher la bibliothèque, les statistiques et la console dans la fenêtre Parole. Réutiliser la file d’import et la connexion au téléviseur depuis l’en-tête, avec le thème Catppuccin Mocha.
- Limiter les relances classiques des imports, mutualiser les diagnostics Codex par signature et reprendre les mêmes lots après confirmation indépendante d’une référence de catalogue. Conserver les échecs à vérifier et leur historique.
- Appliquer la désactivation des fournisseurs aux vérifications MusicBrainz et à l’admission d’imports automatiques YouTube Music.
- Vérifier la libération du groupe de processus lors d’une sélection Kara ou d’un retour d’activité. Documenter l’essai Vulkan réel qui refuse une publication sans repères suffisants.
- Vérifier les identifications associées aux métadonnées incomplètes et transmettre à Codex les positions manquantes d’une édition vérifiée.
- Ajouter un point d’accès local aux captures et rapports BlackBox dans `blackbox/`, sans déplacer les données privées ni les versionner.
- Préparer les références Kara en arrière-plan à partir de LRC vérifiés ou de textes sans minutage, en conservant les originaux et en refusant les corrections sans appui acoustique.
- Rétablir la recherche Web native de Codex dans l’environnement isolé et laisser l’automatisation désactivée par défaut.
- Ajouter la préparation nocturne sur secteur, séquentielle et sans plafond quotidien, sous la supervision du service Kara. Porter la réserve de disque à 20 Gio.
- Configurer les délais et quotas des recherches classiques, avec une régulation persistante par fournisseur.
- Afficher dans Parole le bilan persistant de la dernière session nocturne, avec la cadence et le stockage mesurés.
- Exiger un backend Vulkan initialisé pour les analyses nocturnes et conserver le profil système sur les versions de TLP dont les demandes survivent au client.
- Documenter les essais nocturnes ArchASP sur deux morceaux complets et la validation sur secteur, écran éteint.
- Ajouter un banc silencieux de préparation sur dix morceaux complets et un comparateur de repères sur annotations indépendantes.
- Distinguer références temporelles et préparations complètes, et afficher les temps moyens observés et les blocs mutualisés dans le bilan nocturne.
- Continuer la recherche locale des débuts de ligne manquants lorsque la transcription d’un texte sans minutage couvre déjà au moins 95 % des mots.
- Réutiliser la première transcription Vulkan lors d’une nouvelle tentative sur le même audio et dans la même langue, puis rejouer l’alignement et les reprises locales.
- Importer les dossiers et les archives ZIP dans la file Parole, avec provenance, préservation des originaux et reprise des seules pistes manquantes.
- Proposer le téléchargement officiel Bandcamp et conserver sa provenance déclarée lors de l’import local de l’album.
- Accepter les ZIP et dossiers FLAC des achats Qobuz et conserver la référence publique de l’édition.
- Importer individuellement les pistes téléchargées via la fonction officielle SoundCloud, avec leur provenance déclarée.
- Importer les téléchargements officiels de Free Music Archive avec une page publique et une licence compatible renseignées.
- Conserver la page publique de téléchargement et la licence déclarée pour les fichiers remis par les artistes et labels.
- Rechercher et importer les fichiers audio originaux publics d’Internet Archive après vérification de la licence et de l’intégrité des transferts.
- Intégrer l’API Jamendo pour les albums et pistes autorisés lorsque l’identifiant d’application est configuré, avec un parcours local dans les autres cas.
- Permettre la découverte explicite de fournisseurs audio autorisés par Codex et la préparation d’adaptateurs à relire avant leur intégration.
- Mesurer les recherches, les transferts, les importations et les limitations réelles par fournisseur.
- Comparer les éditions multisources à partir de preuves normalisées en conservant les tags et les mentions de version.
- Regrouper les offres automatiques d’une édition confirmée et sélectionner un fournisseur selon la vitesse, la qualité ou la préférence.
- Conserver les identités et les provenances dans l’index existant et éviter une nouvelle copie quand l’identité locale est prouvée.
- Afficher les preuves des rapprochements et accepter des alias d’artiste validés explicitement pour une édition.
- Conserver les empreintes Chromaprint disponibles comme preuve complémentaire des rapprochements entre encodages.
- Réutiliser les positions déjà intégrées d’une édition confirmée avant de lancer un transfert multisource.
