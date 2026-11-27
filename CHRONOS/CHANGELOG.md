# Journal des évolutions de CHRONOS

## Banc expérimental

Le banc compte tous les mots annotés, y compris les abstentions. Il mesure séparément les erreurs de début et de fin, les débuts de ligne et les mots artificiels acceptés. L’export privé conserve le texte et les observations manquantes dans un manifeste. Une ligne incomplète reste absente des deux brouillons LRC.

## Moteur candidat et qualification aveugle

CHRONOS compare trois modèles d’alignement, les voix isolées par UMX-HQ ou Demucs et les observations libres de Turbo ou HeartTranscriptor. Le protocole fixe le choix des propositions et les règles d’abstention avant le dépouillement des onze titres finaux. Le banc conserve séparément la vérité terrain, les entrées non minutées, les émissions et les décisions.

## Comparaisons acoustiques et éditions

Les prototypes comparent les séparations de voix, les variantes temporelles du CTC, le transfert entre éditions et la reconstruction partielle des phrases. La conversion en flux et la quantification de HeartTranscriptor conservent une empreinte du modèle de départ. Les mesures de développement accompagnent le code.

## Qualification complémentaire

Le banc distingue les fins de mots, les débuts syllabiques approximés par la partition et les débuts de mots MUSDB18. Le protocole de fin conserve les débuts de mots et teste le déclin de la voix sur dix titres réservés. Le second groupe de six artistes réserve quatre titres supplémentaires à une nouvelle vérification lexicale.

## Vérification lexicale et éditions discontinues

Un prototype C17 calcule, sur Vulkan, la probabilité des mots dans leur contexte avec voix puis silence. Le plan de sélection réserve les contrôles et les artistes de validation. Des tests audio vérifient aussi la détection de coupes, répétitions, réordonnancements et extraits étrangers par horloges locales.

## Reprise et sorties exploitables

Le candidat conserve un résultat immuable par identité de contenu et d’implémentation, reprend les étapes après un report matériel et garde les textes d’origine. Le lecteur valide le LRC avec métadonnées. Le dépouillement mesure aussi les lignes complètes effectivement exportables, les omissions de texte et les refus de mots présents. Le tableau de suivi est lisible avec Kitty.

## Probabilités conditionnelles et masquage

Le protocole sélectionne les seuils sur quatre artistes de développement et de réglage, avant dépouillement des quatre artistes supplémentaires. Le masquage temporel possède sa propre règle de promotion préenregistrée.

## Diagnostics de reconnaissance et de montage

Le dépouillement compare les mots libres de quatre décodeurs et les contrôles étrangers. L’audit F16 vérifie les coefficients de HeartTranscriptor contre le SafeTensors. Les transformations de vitesse et de durée ainsi que les deux éditions de No Sympathy possèdent des comptes séparés.

## Comparaison sur six artistes supplémentaires

Les émissions chantées, le décodeur conditionné et le modèle phonétique de parole peuvent être comparés sur un troisième groupe fixé par identité d’enregistrement. Les essais incluent les paroles absentes en entrée, le choix local d’une horloge et la piste de voix spécialisée de HTDemucs-FT. Les règles de promotion sont explicites. L’évaluation compte les lignes par leur annotation propre.

## Preuves de présence, d’édition et d’exécution

Le décodeur F16 et son quantifié Q5 sont comparés au calcul FP32 de Transformers sur les mêmes préfixes. La lecture seule des verrous Kara donne la priorité à une session vocale. Les traitements en attente partagent le délai de reprise après un déclenchement du PSI. La comparaison de brouillons conserve chaque variante et exige une correspondance acoustique locale entre deux montages.

## Identité de l’enregistrement et validation en conditions d’utilisation

Le candidat vérifie l’identité PCM décodée et conserve le texte source exact. Les décisions numériques passent dans le scope protégé. Un protocole lance les deux parcours du CLI sur deux nouveaux enregistrements, scelle les quatre brouillons, puis acquiert les temps manuels. Un essai distinct appelle directement le lecteur de fichier utilisé par Kara avec Strawberry.

## Comparaison de deux sources d’un même enregistrement

Le comparateur de sources ne compte que les formes propres à chaque proposition, corroborées par la transcription libre et le test acoustique sur au moins deux lignes. Le résultat est une préférence pour examen ou une abstention. Les répétitions partagées, le texte original et les formulations concurrentes restent conservés.

## Dénominateurs, contrôle du lecteur et coûts réels

Les statistiques distinguent les lignes exportées et les seuls premiers mots, les abstentions et les fins. La transcription libre est dépouillée par correspondances lexicales ordonnées et erreurs temporelles. Le relevé matériel distingue les fenêtres acoustiques réellement observées des relectures de cache. Le contrôle de compatibilité appelle le lecteur de fichier de l’interface Strawberry. L’essai d’horloge et la répétition indépendante sur HILA possèdent leurs propres reçus.

## Chant mélodique et phonèmes manuels

Un diagnostic sur deux interprétations de NUS-48E compare les temps phonétiques à des bornes annotées. Le laboratoire charge la tête anglaise SingAlign sur HuBERT avec ses poids vérifiés, compare CTC et frontières de trames et teste les fenêtres de lignes déterminées automatiquement. La piste de recherche, ses licences, la séparation des cohortes et les limitations du lecteur sont documentées.

## Consolidation des preuves par enregistrement

Le banc relit les brouillons exportés avec le parseur Kara, distingue les méthodes et les cohortes, puis vérifie les dénominateurs de chaque contrôle. Les résumés conservent les comptages par titre, langue et genre, ainsi que les temps CPU et Vulkan observés. L’historique Qwen est relié aux reçus de configuration et aux empreintes des poids.

Les brouillons A disposent d’une lecture par type de preuve avec les observations de développement correspondantes. Les mots réels et les introductions artificielles conservent leurs propres dénominateurs.

Le diagnostic NUS a mesuré les deux voix sur leurs frontières phonétiques manuelles. Les tableaux de la tête HuBERT rattachent le coût du passage commun à ses deux décodages et laissent le coût du comparateur Huang dans son propre reçu.

Le contrôle des faux refrains restitue leurs retours à la ligne avant le choix de l’horloge. Il compte ensuite les lignes artificielles arrivées jusqu’aux deux formats LRC.

La vérification conditionnelle dispose de résultats complets sur quatre artistes et d’un transfert sur six autres. Les tableaux conservent les douze textes de chaque essai, dont onze contrôles, et les refus au dénominateur.

Les quatre prédictions sur les textes officiels de Songwriterz et LAW’ ont été scellées avant le téléchargement des annotations de mots et de lignes. Le banc relit les fichiers du CLI, vérifie les empreintes des quatre résultats, et mesure leurs lignes complètes et leur coût protégé.

Après le scellement, le lecteur de texte du phonémiseur a été harmonisé avec celui du CLI pour les fichiers UTF-8 avec marque initiale. Le validateur de LRC comprend les deux séparateurs de fraction du lecteur Kara et signale les fichiers physiques dépourvus de ligne synchronisée.

Le banc de recherche de phrases dispose d’un chemin exact sous contrainte de durée et d’un contrôle de chaque score terminal contre la recomposition exhaustive. Le treillis rapide d’origine reste disponible pour comparer les mesures.
