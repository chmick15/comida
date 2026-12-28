# Sources et licences

Contrôles documentaires effectués le 28 décembre 2026. Chaque enregistrement importé conserve une URL, une licence lorsque applicable, une date de consultation et un statut.

## Recettes et prix

- Page Mercadona fournie : `https://info.mercadona.es/es/consejos/alimentacion/recetas/tip-tag`.
- Le site refuse l'accès automatisé à cette page. Aucun scraping n'est effectué et aucune recette n'est inventée.
- Cookpad n'a pas été validé pour un import automatique.
- Les prix doivent comporter un produit précis, un format, une source, une date et un statut. À défaut : « prix inconnu » ou « estimé ».

## Exercices et médias

- `yuhonas/free-exercise-db` : données JSON sous **Unlicense**. Le README exclut explicitement les images du domaine public ; elles ne sont pas importées.
- `hitmanrepo/open-exercise-illustrations` : **CC0 1.0** pour les illustrations WebP. Le dépôt signale des illustrations générées par IA non relues par un coach ; le statut est `partial`.
- `plataformafitness/exercises-library` : code et textes MIT, mais médias Gym Visual soumis à des conditions séparées. Ces médias sont exclus.
- `RepDB/exercise-dataset` : utilisation dans une application avec attribution, sans redistribution comme dataset et sans animations premium. Aucun média RepDB n'est inclus dans le seed.
- `harshvishu/free-exercise-db-with-videos` : la licence MIT du dépôt ne suffit pas à valider les droits des vidéos ; elles sont exclues.

Le seed initial contient 24 exercices et 37 images WebP. Les instructions sont en anglais. Les niveaux peuvent différer entre les sources ; le statut reste `partial`.

## Nutriments et calculs

- USDA FoodData Central : documentation accessible et données **CC0 1.0**. Seuls des enregistrements FDC identifiables peuvent être importés.
- Mifflin et St Jeor, *American Journal of Clinical Nutrition*, 1990, DOI `10.1093/ajcn/51.2.241`. Le résultat est une estimation, pas une mesure individuelle.

## Statuts

`verified` = vérifié ; `partial` = partiellement vérifié ; `estimated` = estimé ; `unverified` = non vérifié ; `obsolete` = obsolète ; `unavailable` = indisponible.

Aucun statut ne transforme une estimation en certitude.
