# Architecture technique

## Stack

- Python 3.12 et FastAPI pour les API et la sécurité HTTP.
- SQLite avec transactions, clés étrangères, WAL et instantanés cohérents.
- Jinja2 pour la coque HTML unique.
- JavaScript vanilla, CSS et SVG locaux pour la SPA responsive et les graphiques.
- pytest et HTTPX/TestClient pour les tests.

Aucune IA, aucun service cloud obligatoire, aucune compilation Node.js et aucune ressource externe au fonctionnement quotidien.

## Flux

1. FastAPI initialise le schéma et les seeds sourcés. Les imports de recettes, GIF et programme sont additifs, conditionnels aux tables vides et idempotents ; ils ne modifient pas les données utilisateur existantes.
2. La coque SPA est servie sur `/` et les routes non API.
3. Les API `/api/*` appliquent la validation Pydantic, les transactions SQLite et les règles métier.
4. Les fichiers statiques CC0 sont servis depuis `/static/`.
5. Les photos et fichiers utilisateur sont servis depuis `/api/files/` avec contrôle du chemin.
6. Le planificateur de sauvegarde utilise un thread daemon et l'API de sauvegarde SQLite.

## Navigation SPA

- `#/nutrition/recipes/:id/view` affiche la lecture d’une recette ; `#/nutrition/recipes/:id/edit` ouvre sa modification. Les aliases `?view=1` et `?edit=1` sont acceptés, et l’ancienne URL `#/nutrition/recipes/:id` reste celle de la modification.
- `#/nutrition/batch`, `#/sport/metrics` et `#/sport/equipment` sont accessibles depuis la sidebar et les tableaux de bord.
- Les anciennes URLs de navigation restent fonctionnelles. Les graphiques d’historique utilisent les séries déjà enregistrées, sans calcul physiologique supplémentaire.

## Arborescence

```text
app/
├── factory.py          application, middleware et routage
├── database.py         connexions, schéma et initialisation
├── content_seed.py     imports additifs et idempotents du contenu
├── mercadona_import.py import local CSV/JSON des prix, sans appel réseau
├── terminal_entry.py   validation et écriture des saisies terminal
├── pricing/            moteur local de coûts, matching et paniers
├── schema.sql          tables et contraintes
├── models.py           validation Pydantic
├── domain.py           calculs et algorithmes déterministes
├── nutrition/routes.py API Nutrition
├── sport/routes.py     API Sport
├── backups.py          archives, manifestes et restauration
├── security.py         PIN, sessions et loopback
├── importers.py        import à la demande des textes compatibles
├── templates/          coque HTML
├── static/             SPA, CSS et médias CC0
└── seed/               exercices, recettes, GIF et programme sourcés
```

## Base de données

Les tables `profile`, `nutrition_settings` et `sport_settings` contiennent les réglages. Les tables Nutrition sont préfixées par leur domaine fonctionnel : `foods`, `recipes`, `recipe_ingredients`, `recipe_history`, `inventory_lots`, `stock_movements`, `menu_*`, `prices`, `shopping_checks` et `batch_*`.

Les tables Sport sont `sport_equipment` (avec `assembly_kinds` pour les éléments assemblables), `exercises`, `exercise_media`, `programs`, `program_days`, `program_exercises`, `workouts`, `workout_sets`, `body_metrics` et `body_photos`.

Les tables transverses sont `sources`, `app_meta` et `backups`. Les clés étrangères et les contraintes `CHECK` protègent les unités, statuts, quantités et plages de valeurs. Les champs `image_*` de `foods` conservent l’URL, la source, la licence, la date et le statut d’une image sans téléchargement automatique.

Le script `scripts/terminal_entry.py` utilise les mêmes validations que les API pour les produits, prix et recettes. Les imports JSON de recettes sont validés avant une transaction unique et refusent les ingrédients exclus.

`app/pricing/` isole le moteur de prix du frontend. Les tables `foods`, `inventory_lots`, `stock_movements` et `prices` sont réutilisées ; les tables `product_ingredient_matches`, `user_product_preferences`, `price_calculations`, `shopping_lists` et `shopping_list_items` ajoutent les sélections, préférences, traces de calcul et paniers. Le provider local ne fait aucun appel réseau et la synchronisation Mercadona en direct est explicitement indisponible.

## Calculs

- Mifflin-St Jeor pour une estimation de dépense au repos, avec facteur d'activité et ajustement configurable.
- Mise à l'échelle mathématique des portions et des nutriments ; si un ingrédient ou une donnée source manque, les totaux nutritionnels sont `null` et `nutrition_complete` vaut `false`.
- Conversion uniquement dans les familles masse, volume ou unité identique.
- Génération de menu déterministe avec exclusions, budget, stocks, péremptions, favoris et variété.
- Courses déduites des stocks non périmés et formats de prix.
- Import local CSV/JSON des prix Mercadona avec validation atomique, compatibilité des unités, traçabilité et déduplication ; aucun appel sortant.
- Programme Full Body ou Upper/Lower avec exercices compatibles avec le matériel.
- Programme de départ Full Body de 12 semaines avec progression en séries/répétitions/durée et semaine de récupération ; charges externes non renseignées jusqu'à configuration du kit.
- Progression seulement après deux séances qualifiantes ; aucune augmentation sans justification. Sans matériel compatible, la charge recommandée est `null` et l'interface demande « à déterminer ».

## Sécurité

- `127.0.0.1` par défaut.
- Mode réseau local optionnel avec PIN PBKDF2, cookie de session et jeton CSRF.
- En-têtes CSP, `X-Frame-Options`, `nosniff` et `Referrer-Policy`.
- Requêtes SQL paramétrées et validation des URL HTTP(S).
- Chemins de fichiers normalisés et uploads limités à 10 Mo.
- Aucune exposition Internet ou tunnel.

## Sauvegardes

`BackupManager` crée un instantané SQLite, copie les fichiers importants, calcule les empreintes SHA-256, écrit une archive temporaire, la vérifie puis la renomme atomiquement. La restauration revérifie l'archive et le contrôle SQLite avant le remplacement, avec retour arrière en cas d'erreur.
