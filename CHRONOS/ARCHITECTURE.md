# Architecture expérimentale

## Du signal aux repères

1. Calculer SHA-256 sur le fichier musical et garder sa durée réelle. Le texte non minuté est identifié séparément. Les métadonnées servent à l’affichage. Un titre identique peut désigner plusieurs montages.
2. Séparer la voix avec la tête UMX-HQ, sur des blocs avec recouvrement de contexte. Calculer les émissions phonétiques Huang sur la voix rééchantillonnée. Chaque trame couvre un pas de 768/22 050 s. Le modèle et les mêmes émissions sont réutilisés sur les différentes variantes de texte.
3. Phonémiser les mots avec eSpeak et rechercher le meilleur chemin CTC monotone. Conserver l’identité des mots et les débuts de phonèmes. Une trajectoire impossible produit une abstention. Une défaillance de calcul ou de ressource reste identifiée comme telle.
4. Le premier protocole ouvre un second chemin sur Demucs si plus de 20 % des mots du premier chemin ont un indice phonétique faible. Un programme dynamique choisit une source par ligne sous contrainte d’ordre. Il privilégie le tiers de mots le moins bien expliqué et pénalise les changements de source. Le décalage fixe appliqué après sélection vaut une trame. [Politique figée](protocol.json)
5. Chercher un soutien lexical via une transcription libre Turbo sans les paroles. Un appariement ordonné doit résister aux ambiguïtés de répétition et rester à proximité dans le temps. Tester aussi si les phonèmes attendus expliquent mieux les trames qu’une autre suite locale de même longueur. Ce second test réutilise le modèle CTC et ses erreurs peuvent être corrélées.
6. Dans le deuxième protocole, le décodeur HeartTranscriptor évalue les mêmes mots sur la voix et sur du silence de même durée, avec le même préfixe textuel. Le score par mot combine la vraisemblance absolue et le gain dû à l’audio. Chaque fenêtre dure dix secondes, plus du contexte. Le gain peut venir du contexte sonore voisin. [Plan de vérification](verifier-design.json)
7. Pour les fins, suivre l’énergie et la périodicité résiduelles de la piste vocale à pas de 10 ms. L’extension s’arrête à une rupture persistante ou avant le prochain mot. Les résultats de cette variante sont mesurés séparément. [Protocole des fins](end-protocol.json)

## Éditions et répétitions

Des fenêtres acoustiques placées toutes les trois secondes cherchent des correspondances sur une autre piste. Les candidats doivent être distinctifs et compatibles avec un rapport de vitesse plausible. Une droite robuste décrit deux transferts à vitesse constante. Les morceaux réarrangés nécessitent plusieurs horloges locales. Une proposition exige la proximité d’un repère acoustique confirmé. Une région sans correspondance, ou correspondant à deux positions concurrentes, demeure indéterminée.

Un extrait commun prouve une relation entre les deux signaux dans cette plage. Il ne suffit pas à attribuer un texte au reste d’un remix ou à déclarer l’absence d’une phrase après un fondu. Le diagnostic de réédition conserve les deux textes, les hashes et les décisions par ligne. Les tests synthétiques possèdent une transformation connue, consultée seulement lors de la mesure. La recherche locale de phrases autorise des lignes sautées dans son chemin chronologique. Le transfert de refrain par DTW exige une similarité acoustique locale avant de déplacer un repère.

## Niveaux de sortie

| Sortie | Interprétation |
|---|---|
| Proposition CTC | Temps conditionnel à la justesse du texte. L’analyse peut proposer un repère à un mot absent. |
| Soutien lexical ou acoustique | Règle expérimentale satisfaite, avec source du repère et indices conservés par mot. |
| Observation nulle | Le texte d’origine reste visible dans le JSON. L’export ne lui attribue aucun temps. |
| Fichier LRC de brouillon | Lignes exportables, relues par le parseur Kara. Le nombre de débuts corrects parmi les premiers mots d’une ligne peut dépasser celui des lignes entièrement exportables. |
| Absence de texte | Transcription locale expérimentale à réviser. La détection libre peut omettre un couplet ou halluciner pendant une pause. |

La version expérimentale conserve les propositions phonétiques. Aucune mesure de début de phonème sur vérité terrain manuelle n’autorise une note de prononciation. Les repères syllabiques comparés à CSD ont une référence de partition et des conditions a cappella spécifiques.

## Exécution locale

Le modèle de chant et les deux séparateurs tournent sur CPU. Les variantes Whisper et TIFA qui indiquent Vulkan ont utilisé le backend local. Le garde contrôle le secteur, la température k10temp/amdgpu, MemAvailable, la pression mémoire PSI, le disque et la priorité des processus de Kara. Demucs réduit ses fils en cas de chaleur. Le système conserve ses protections natives. Les reçus de scope distinguent le pic de mémoire du groupe, la mémoire libre de la machine et les températures échantillonnées. Les réservations et les processus d’autres applications demeurent sous le contrôle de leurs propriétaires.

## Sans paroles et sélection par passage

En l’absence de texte, le CLI exécute la transcription libre sur la voix séparée. Il cherche les observations lexicales compatibles de deux décodeurs locaux, puis vérifie leur localisation sur les émissions phonétiques du chant. Les mots encore étayés forment des groupes courts et temporellement ordonnés. L’export décrit des fragments reconstruits. La transcription complète du premier décodeur reste disponible séparément. Deux décodeurs de la famille Whisper partagent des biais possibles. Le WER et les comptes de mots exacts contre l’annotation mesurent les conséquences.

L’essai d’horloge compare les marges phonétiques sur un passage plutôt que l’étiquette du genre. La recherche locale de phrases peut traverser un long passage sans correspondance en laissant des lignes sans temps. Le transfert entre enregistrements exige des témoins acoustiques locaux et une identité de fichier ou de PCM décodé vérifiée. Ces prototypes conservent des reçus indépendants du CLI qualifié sur les deux titres scellés.

Pour comparer deux textes sur le même enregistrement, `source_rank.py` charge les deux reçus immuables du parcours A. Il examine les formes lexicales qui existent dans un seul des deux textes, puis leur soutien acoustique et lexical sur plusieurs lignes. Le résultat est une préférence argumentée pour examen. Une version plus longue sans preuve positive dans sa partie propre, un texte identique ou une répétition seule peuvent rester indécidables. [Protocole](source-rank-design.json)

Un troisième parcours de révision reçoit deux résultats déjà calculés sur le même fichier et le même texte. Il peut garder le temps du premier uniquement si le vérificateur du second retient le mot et si les deux débuts diffèrent de 300 ms au maximum. La variante la plus stricte exige aussi une observation lexicale libre. Les deux reçus d’origine sont vérifiés et les lignes complètes sont relues après l’export. [Règle fixée avant les annotations des deux enregistrements scellés](corroboration-design.json)

Les essais anglais SingAlign comparent le chemin CTC au chemin de classes phonétiques et de probabilités de frontière. La variante locale délimite des fenêtres non chevauchantes à partir des seules propositions Huang, puis relance les deux recherches dans la fenêtre. L’essai est conditionné au texte fourni. [Règle locale](hfa-local-design.json)
