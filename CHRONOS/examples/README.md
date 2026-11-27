# Exemples

`format/` illustre les trois sorties sur un texte original. Les temps sont synthétiques. La deuxième ligne contient un mot refusé et reste consultable dans le JSON.

Les fichiers issus d’enregistrements réels sont conservés dans `private/jobs/` et `private/examples/` sur la machine. Le script `export-evidence.py` crée les brouillons depuis les décisions acoustiques figées et vérifie le nombre de lignes entièrement exportables avec le parseur Kara. Le tableau `results/lrc-coverage.json` donne les chemins privés et le nombre de lignes correctes effectivement affichables.
