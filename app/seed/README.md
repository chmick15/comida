# Seed d'exercices

`exercises.json` contient 24 enregistrements générés par `scripts/build_exercise_seed.py` le 28 décembre 2026.

## Sources

- Texte et instructions : [yuhonas/free-exercise-db](https://github.com/yuhonas/free-exercise-db), licence Unlicense. Les images de ce dépôt sont exclues.
- Illustrations : [hitmanrepo/open-exercise-illustrations](https://github.com/hitmanrepo/open-exercise-illustrations), licence CC0 1.0. Les images sont des WebP fixes générés par IA et non relues par un coach.

## Fusion

Les identifiants et instructions viennent de Free Exercise DB. Les métadonnées d'équipement, de niveau et les images viennent d'Open Exercise Illustrations lorsqu'un mapping existe. En cas de niveau différent, le niveau du dépôt d'illustrations est utilisé pour les exercices avec média ; le statut global reste `partial` car les sources ne sont pas parfaitement alignées.

Les exercices sans mapping d'image n'ont aucun média. Les erreurs fréquentes, variantes et tempo ne sont pas inventés : les listes sont vides ou les valeurs sont nulles.

## Reconstruction

```bash
python scripts/build_exercise_seed.py
```

La commande vérifie les licences distantes, télécharge les données et les images CC0, puis réécrit le seed et les fichiers WebP. Elle nécessite Internet ; l'application elle-même fonctionne hors ligne après installation.
