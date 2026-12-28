# Seeds sourcés

## Exercices

`exercises.json` contient 24 enregistrements générés par `scripts/build_exercise_seed.py` le 28 décembre 2026.

- Texte et instructions : [yuhonas/free-exercise-db](https://github.com/yuhonas/free-exercise-db), licence Unlicense. Les images de ce dépôt sont exclues.
- Illustrations WebP : [hitmanrepo/open-exercise-illustrations](https://github.com/hitmanrepo/open-exercise-illustrations), licence CC0 1.0. Les images sont des fichiers fixes générés par IA et non relus par un coach.

Les identifiants et instructions viennent de Free Exercise DB. Les métadonnées d'équipement, de niveau et les images viennent d'Open Exercise Illustrations lorsqu'un mapping existe. Les exercices sans mapping WebP n'ont pas d'image fixe ; leurs éventuels GIF sont gérés séparément ci-dessous. Les erreurs fréquentes, variantes et tempo ne sont pas inventés : les listes sont vides ou les valeurs sont nulles.

## Recettes

`recipes.json` contient 3 recettes consultées manuellement le 28 décembre 2026 :

- porridge d'avoine sans lait, Lavender & Macarons ;
- riz sauté aux légumes et à l'œuf, CestaChef ;
- guiso de lentilles, pois chiches, riz et légumes, Cookpad.

Chaque entrée conserve son URL, sa date de consultation, ses quantités sources, ses adaptations et son statut `partial`. Les instructions sont reformulées en français. Les unités en cuillères, tasses ou unités sources ne sont pas converties. Les nutriments et prix des pages ne sont pas copiés dans les calculs. Le falafel CestaChef n'est pas inclus car les étiquettes du houmous et du pain pita ne sont pas vérifiées pour l'exclusion du lait de vache.

## GIF et programme

`gif_mappings.json` associe 8 exercices à des animations de [alejacre/open-exercise-animations](https://github.com/alejacre/open-exercise-animations). Les médias sont CC0 1.0 et le code du dépôt est MIT. Le dépôt précise qu'aucun coach ou physiothérapeute n'a relu la technique : les GIF sont des guides visuels avec statut `partial`, pas une validation médicale ou sportive.

`program.json` définit un Full Body débutant de 12 semaines, 3 séances de 45 minutes, avec une semaine 9 de récupération. Tous les exercices du programme ont un GIF. Les exercices utilisent uniquement le poids du corps ou des haltères. Les charges externes sont `null` jusqu'à la configuration du kit ; les accessoires non pesés sont exclus. La progression porte sur les séries, les répétitions ou la durée de maintien, sans augmentation automatique de charge externe.

Les imports de ces fichiers sont additifs et idempotents. Les recettes et le programme ne sont créés que si leurs tables sont vides ; le profil, les réglages, le matériel et les programmes existants ne sont pas modifiés.

## Reconstruction des exercices WebP

```bash
python scripts/build_exercise_seed.py
```

Cette commande vérifie les licences distantes, télécharge les données et les images CC0, puis réécrit le seed et les fichiers WebP. Elle nécessite Internet ; l'application fonctionne hors ligne après installation. Les fichiers JSON de contenu et les GIF inclus sont déclaratifs et ne nécessitent pas de reconstruction réseau.
