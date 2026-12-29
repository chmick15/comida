# Sources et licences

Contrôles documentaires effectués le 28 décembre 2026. Chaque enregistrement importé conserve une URL, une licence lorsque applicable, une date de consultation et un statut.

## Recettes et prix

- Page Mercadona fournie : `https://info.mercadona.es/es/consejos/alimentacion/recetas/tip-tag`.
- Le site refuse l'accès automatisé à cette page. Aucun scraping n'est effectué et aucune recette n'est inventée.
- Trois recettes de départ sont consultées manuellement le 28 décembre 2026 et conservent leur URL, leur date et leur statut `partial` :
  - [Porridge sans lait — Lavender & Macarons](https://www.lavenderandmacarons.com/3-minute-healthy-oatmeal-recipe-without-milk/) ;
  - [Riz sauté aux légumes — CestaChef](https://www.cestachef.es/recetas/fried-rice-de-verduras) ;
  - [Guiso de lentilles — Cookpad](https://cookpad.com/es/recetas/12513225-guiso-de-lentejas-garbanzos-arroz-y-verduras-vegano).
- Les instructions sont reformulées en français et les adaptations sont explicites. Il ne s'agit pas d'un import automatique validé ; les droits de réutilisation de ces pages ne sont pas présumés.
- Les unités en cuillères à soupe, tasses ou unités sources ne sont pas converties. Les nutriments et prix affichés par les sources ne sont pas copiés dans les calculs.
- Le falafel CestaChef n'est pas retenu : les étiquettes du houmous et du pain pita ne sont pas vérifiées pour l'exclusion du lait de vache.
- Cookpad, CestaChef et Lavender & Macarons ne sont pas importés automatiquement. Les prix doivent comporter un produit précis, un format, une source, une date et un statut. À défaut : « prix inconnu » ou « estimé ».
- L’import local CSV/JSON des prix Mercadona est disponible dans `Nutrition > Courses`, sans appel réseau. Voir [docs/MERCADONA_IMPORT.md](MERCADONA_IMPORT.md). L’API non officielle et les services de scraping ne sont pas utilisés.
- Le script terminal local (`docs/TERMINAL_ENTRY.md`) ne consulte aucune page : l’utilisateur confirme lui-même l’existence des produits et saisit les recettes avec leur URL et leur date. Les 100+ recettes ne sont pas incluses et ne doivent pas être présentées comme vérifiées avant cette saisie.
- Les URL d’images saisies via le terminal sont conservées avec leur source, leur licence et leur statut. Elles ne sont pas téléchargées automatiquement ; une licence est requise pour les statuts `verified` ou `partial`.

## Moteur de prix et sources de données

- Aucune API publique officielle Mercadona n’a été identifiée. Les conditions de [Mercadona](https://info.mercadona.es/en/terms-and-conditions) restreignent la copie/réutilisation sans autorisation écrite ; les pages et endpoints automatisés ne sont pas contournés.
- Les endpoints non officiels, les scrapers et les services tiers de prix ne sont pas intégrés. Les datasets Zenodo ne sont pas utilisés sans licence et conditions clairement vérifiables.
- [Open Food Facts](https://world.openfoodfacts.org/data) et [Open Prices](https://github.com/openfoodfacts/open-prices/blob/main/API.md) sont des alternatives potentielles sous ODbL/DbCL avec attribution, share-alike, limites de débit et exports. Ils ne sont pas connectés dans le moteur local actuel ; leur couverture Mercadona et leurs obligations restent à valider.
- Le moteur utilise uniquement les prix locaux saisis ou importés avec source, date, devise, zone, disponibilité, promotion et validité. Voir [PRICING_ENGINE.md](PRICING_ENGINE.md).

## Exercices et médias

- `yuhonas/free-exercise-db` : données JSON sous **Unlicense**. Le README exclut explicitement les images du domaine public ; elles ne sont pas importées.
- `hitmanrepo/open-exercise-illustrations` : **CC0 1.0** pour les illustrations WebP. Le dépôt signale des illustrations générées par IA non relues par un coach ; le statut est `partial`.
- `plataformafitness/exercises-library` : code et textes MIT, mais médias Gym Visual soumis à des conditions séparées. Ces médias sont exclus.
- `RepDB/exercise-dataset` : utilisation dans une application avec attribution, sans redistribution comme dataset et sans animations premium. Aucun média RepDB n'est inclus dans le seed.
- `harshvishu/free-exercise-db-with-videos` : la licence MIT du dépôt ne suffit pas à valider les droits des vidéos ; elles sont exclues.
- `alejacre/open-exercise-animations` : **CC0 1.0** pour les médias et MIT pour le code. Huit GIF sont inclus pour les exercices du programme de départ. Le dépôt indique qu'aucun coach ou physiothérapeute n'a relu la technique ; les animations sont des guides visuels avec statut `partial`, pas une validation médicale ou sportive.

Le seed contient 24 exercices, 37 images WebP et 8 GIF, soit 45 médias. Les instructions sont en anglais. Les niveaux peuvent différer entre les sources ; le statut reste `partial`.

## Programme de départ

Le programme Full Body débutant comprend 12 semaines, 3 séances de 45 minutes et une semaine 9 de récupération. Il utilise uniquement du poids du corps ou des haltères et des exercices pour lesquels un GIF CC0 est présent. Les charges externes sont `NULL` jusqu'à la configuration du kit ; les accessoires non pesés sont exclus. La progression porte sur les séries, les répétitions ou la durée de maintien, sans augmentation automatique de charge externe.

## Nutriments et calculs

- USDA FoodData Central : documentation accessible et données **CC0 1.0**. Seuls des enregistrements FDC identifiables peuvent être importés.
- Mifflin et St Jeor, *American Journal of Clinical Nutrition*, 1990, DOI `10.1093/ajcn/51.2.241`. Le résultat est une estimation, pas une mesure individuelle.

## Statuts

`verified` = vérifié ; `partial` = partiellement vérifié ; `estimated` = estimé ; `unverified` = non vérifié ; `obsolete` = obsolète ; `unavailable` = indisponible.

Aucun statut ne transforme une estimation en certitude.
