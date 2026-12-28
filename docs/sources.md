# Sources et licences

Contrôles documentaires effectués le 28 décembre 2026. Les imports seront soumis à une validation et à une traçabilité dans l'application.

## Recettes et prix

- Page Mercadona fournie : `https://info.mercadona.es/es/consejos/alimentacion/recetas/tip-tag`.
- L'accès automatisé à cette page a été refusé par le site. Aucune recette ne sera extraite par scraping.
- Les prix devront comporter un produit, un format, une URL ou une source identifiable, une date de consultation et un statut. À défaut, le prix sera « inconnu » ou « estimé ».

## Exercices et médias

- `yuhonas/free-exercise-db` : données JSON sous Unlicense. Le README exclut explicitement les images du domaine public ; les images ne seront pas importées depuis ce dépôt.
- `hitmanrepo/open-exercise-illustrations` : licence CC0 1.0 pour les illustrations WebP. Le dépôt signale des illustrations générées par IA non relues par un coach ; un avertissement et un statut de vérification limité seront conservés.
- `plataformafitness/exercises-library` : le code et les textes sont MIT, mais les médias sont soumis à des conditions Gym Visual séparées. Ces médias seront exclus.
- `RepDB/exercise-dataset` : utilisation dans une application avec attribution, sans redistribution comme dataset et sans exploitation des animations premium.
- `harshvishu/free-exercise-db-with-videos` : la licence MIT du dépôt ne suffit pas à valider les droits des vidéos ; celles-ci seront exclues sans autorisation explicite.

## Nutriments et calculs

- USDA FoodData Central : la documentation indique des données sous CC0 1.0. Seuls des enregistrements identifiables seront importés.
- Besoins énergétiques : équation de Mifflin et St Jeor, *American Journal of Clinical Nutrition*, 1990, DOI `10.1093/ajcn/51.2.241`. Le résultat sera présenté comme une estimation et non comme une mesure.

## Statuts prévus

`vérifié`, `partiellement vérifié`, `estimé`, `non vérifié`, `obsolète`, `indisponible`.

Aucun statut ne sera présenté comme une certitude lorsque la source ou la licence est incomplète.
