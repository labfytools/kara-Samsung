# Échecs et limites observés

## Alignement mélodique

Sur les 189 mots annotés d’*Embers*, l’encodeur direct mix–texte en place 11 à ±300 ms. Le CTC de caractères chantés sur le mix en place 46. Les mêmes systèmes atteignent respectivement 243 et 294 mots sur 322 dans *Give Me the Same*. Le seul résultat sur le rock ne permettait donc pas de les écarter pour tout le chant. Dans ce banc, les émissions phonétiques chantées sur voix séparée ont produit la meilleure progression sur le titre de développement.

Une pénalité sur les blancs, une fusion avec le modèle de parole ou l’allongement du contexte ne suffit pas à choisir la bonne occurrence d’un mot. Le rééchantillonnage change à la fois hauteur et durée. Ce test ne sépare pas causalement ces deux effets. Le transfert par répétition dispose de peu de remplacements étayés sur les deux chansons de développement.

Le premier prototype de recherche de phrases exigeait un chemin complet sans chevauchement et perdait le parcours à une ligne difficile. En autorisant des sauts, le nouveau décodeur retrouve un chemin partiel de 17 lignes sur 42 au seuil étudié, dont seulement 2 débuts à ±500 ms. Le changement de recherche corrige l’impossibilité algorithmique du chemin complet. Les scores acoustiques des candidats restent insuffisants dans cet essai. [Mesures](results/retrieval.json)

Les bornes automatiques ont permis à TIFA de dépasser son ancien résultat sur *Embers*, mais la sortie locale contient des chevauchements entre lignes. L’historique avec fenêtre de 25 s déjà délimitée et l’essai utilisant des indications manuelles ont le statut de diagnostics avec oracle. Ils ne constituent pas des résultats automatiques sur chanson entière.

## Validation de présence

Un aligneur forcé peut accepter tous les mots artificiels. Une marge CTC ou une répétition d’un même calcul sur deux séparations réemploie une partie des mêmes hypothèses. Une probabilité textuelle élevée peut également provenir du contexte. Le banc publie les contrôles complets et conserve les repères non corroborés comme propositions.

L’essai qui remplace un groupe de mots suspects par un seul état acoustique inconnu diminue la couverture du texte correct. Au réglage strict, les débuts à ±300 ms passent de 167 à 157 sur *Embers* et de 291 à 280 sur HILA. Il récupère un voisin de plus qu’un simple masquage dans l’un des essais, au prix d’une dégradation sur le texte intact. Cette variante reste expérimentale. [Embers](results/partial-embers.json) · [HILA](results/partial-hila.json)

## HeartTranscriptor

Le journal historique montre un refus d’admission avant la conversion à cause d’un PSI mémoire à 5,87 %. Le fichier SafeTensors source est complet. Sa taille, son empreinte, la structure Whisper Medium, le nombre de couches et les têtes d’alignement ont été contrôlés. Une première conversion a rencontré une nouvelle pression mémoire. La conversion en flux écrit les matrices par tenseur et libère les pages de cache. Le modèle F16 produit occupe 1 533 763 076 octets. La version Q5_0 de 539 212 484 octets a réellement décodé sur Vulkan.

Le premier test semblait produire zéro mot horodaté. Le mode sans timestamps renvoyait une borne de segment de 30 s, tandis que l’appel n’avait livré que 25 s de PCM. Le validateur de segment rejetait les événements. Le lecteur CHRONOS borne le segment à l’audio fourni et conserve seulement les coordonnées DTW valides. Le modèle peut encore omettre ou halluciner des paroles après cette correction. Sur trois extraits et huit préfixes par extrait, le meilleur token coïncide avec Transformers FP32 dans 24/24 cas pour F16, 19/24 pour Q5 avec les mêmes caractéristiques et 18/24 avec le PCM et le frontend natif. La totalité des 763 857 920 coefficients convertis a aussi été vérifiée. Une recherche en faisceau complète peut diverger même lorsque plusieurs tokens locaux coïncident. [Comparaison F16](results/parity-f16.json) · [Comparaison Q5](results/parity-q5.json) [Source du modèle](https://huggingface.co/HeartMuLa/HeartTranscriptor-oss) · [Conversion](convert-heart.py) · [Contrôle d’intégration](test_lab.py)

## Calcul et compatibilité

Les gardes ont interrompu des tentatives sous pression mémoire. Les blocs de séparation et fenêtres ASR déjà validés ont été repris. Une ressource de prétraitement de Parakeet manquait lors de la première extraction du paquet Python. L’extraction épinglée inclut désormais les banques de filtres. Le contrôle de parole connu vérifie séparément que le décodeur CPU et les frontières de tokens fonctionnent. Une erreur de sérialisation d’un compteur NumPy dans l’expérience d’édition a également été corrigée et l’expérience relancée.

Un report matériel n’indique aucune mauvaise qualité du modèle. Un repère proposé pendant une section incertaine ne prouve aucune présence vocale. Une absence de correspondance entre deux éditions laisse plusieurs possibilités ouvertes, dont un autre interprète, un live, un remix ou un mauvais fichier. Aucun de ces cas ne déclenche la suppression d’une ligne source.

## Diagnostic des variantes

Le classifieur de présence à huit variables a amélioré le moins bon titre de réglage de 4,74 points. La règle préenregistrée exigeait cinq points. Le masquage de la voix sur trois motifs alternés a perdu 7,45 points selon son critère de réglage. Les résultats de ces deux essais sont conservés pour comparaison. [Classifieur](joint-protocol.json) · [Masquage](results/occlusion-selection.json)

Le chargement initial des poids HTDemucs-FT a échoué sur la désérialisation protégée. Le test a repris avec les classes nécessaires du module officiel vérifiées et une liste d’autorisation limitée à ce modèle. Des processus shell en attente ont également rencontré une erreur de lecture pendant la modification du lanceur. Le lanceur valide a été remplacé atomiquement et les tentatives reprises depuis les reçus. Le journal des ressources distingue les reports, les sorties en erreur et les calculs terminés.

Le nouveau treillis de sous-séquence CTC autorise des silences, des sauts de ligne et plusieurs occurrences concurrentes. Au seuil exploratoire −7, il retrouve 20/42 débuts de ligne sur *Embers* à ±500 ms, avec une des quatre lignes artificiellement ajoutées acceptée. Le seul seuil satisfaisant les contrôles sur les quatre titres de réglage ne localise aucune ligne correcte. Les résultats permissifs sont conservés comme recherche de localisation conditionnelle. [Grille](results/phrase-grid.json) · [Sélection](phrase-protocol.json)

La tête anglaise SingAlign a d’abord refusé le chargement strict de son backbone. Soixante et onze noms d’état différaient dans les conteneurs du bloc résiduel et de l’attention squeeze/excitation. L’adaptateur associe explicitement les deux membres nommés aux deux couches amont typées et les deux projections linéaires aux positions correspondantes. Les 83 tenseurs du backbone ont ensuite été chargés avec correspondance bijective, formes exactes et aucune dimension à modifier. Les autres couches utilisent le chargement strict direct. L’implémentation amont retrouvée ne permet pas de certifier la parité numérique avec le toolkit SingAlign annoncé. Le score local mesure le comportement de cet adaptateur. Sur les deux titres de développement, la règle prévue pour le décodeur global n’a retenu aucune de ses deux voies. [Plan](hfa-design.json) · [Mesures](results/hfa-selection.json)
