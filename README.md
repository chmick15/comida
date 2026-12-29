# Comida — Nutrition & Sport

Application web personnelle, locale et privée pour gérer la nutrition et l'entraînement sportif. Elle fonctionne sans IA, sans cloud obligatoire et sans abonnement.

## État du projet

Le backend, la base SQLite, l'interface responsive, la bibliothèque d'exercices sourcée et les sauvegardes sont implémentés. Les tests automatisés sont exécutés dans le sandbox de développement.

La base ne contient aucun prix ou nutriment fictif. Elle initialise les réglages, le registre de sources, 24 exercices avec 37 illustrations WebP CC0 et 8 GIF CC0, 3 recettes consultées manuellement avec adaptations explicites, et un programme Full Body de 12 semaines si les tables correspondantes sont vides. Les imports sont additifs et idempotents ; ils ne modifient pas le profil, les réglages ou le matériel existants.

## Fonctionnalités implémentées

- Profil commun avec âge direct ou date de naissance, besoins estimés par Mifflin-St Jeor et macronutriments configurables.
- Aliments, recettes, sources, adaptations, portions, historique et calculs nutritionnels.
- Stocks par emplacement, lots, péremptions, mouvements, déduction FIFO et valeur du stock restant.
- Menus hebdomadaires avec quatre modes, exclusions alimentaires, budget, stocks et péremptions.
- Courses déduites des stocks, formats, prix sourcés, alternatives et distinction dépense/coût consommé.
- Import local CSV/JSON des prix Mercadona avec validation, traçabilité et déduplication, sans appel réseau.
- Moteur local de coûts et de paniers : matching compatible, préférences produit, garde-manger, conversions, mutualisation et remplacement manuel.
- Saisie terminal locale de produits, prix, images et recettes sourcées, avec import JSON atomique.
- Batch cooking avec optimisation déterministe du temps et des ingrédients communs.
- Bibliothèque d'exercices, médias locaux avec licence, kit modulaire avec disques assemblables et programmes Full Body ou Upper/Lower.
- Contenu de départ sourcé : 3 recettes avec URL, date, adaptations et statuts, 8 animations GIF CC0 et un Full Body débutant de 12 semaines avec semaine de récupération.
- Séance interactive mobile, séries, charges, RPE, qualité, repos et interruption/reprise.
- Historique, volume, répétitions, progression rule-based et suivi physique facultatif.
- Sauvegardes quotidiennes locales, vérification SHA-256 et restauration contrôlée.
- Interface sombre responsive, navigation mobile et aucune notification.

## Prérequis sur le Mac

- macOS avec Python 3.12 ou supérieur.
- Un navigateur moderne.
- Aucun compte, aucun service payant et aucune clé API obligatoire.

## Installation

```bash
cd /chemin/vers/comida
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[test]'
```

Par défaut, les données sont créées dans `data/` à la racine du projet. Pour les placer dans le dossier personnel macOS :

```bash
export COMIDA_DATA_DIR="$HOME/Library/Application Support/comida"
```

## Démarrage et arrêt

```bash
source .venv/bin/activate
export COMIDA_DATA_DIR="$HOME/Library/Application Support/comida"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Ouvrir `http://127.0.0.1:8000`. Arrêter avec `Ctrl+C`.

Le serveur écoute uniquement sur le loopback par défaut. Il n'est pas exposé à Internet depuis le sandbox de développement.

## Accès depuis le téléphone ou la tablette

Sur le Mac, dans le même réseau local :

```bash
export COMIDA_DATA_DIR="$HOME/Library/Application Support/comida"
export COMIDA_HOST=0.0.0.0
export COMIDA_PORT=8000
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Dans `Paramètres`, définir un code d'accès et activer l'authentification réseau local. Les appareils utilisent `http://IP-DU-MAC:8000`. Ne pas exposer ce port via Internet, un tunnel ou un service public. Le pare-feu du Mac et du routeur doivent limiter l'accès au réseau local.

Ce mode n'a pas été testé sur un téléphone physique dans le sandbox.

## Premier usage

1. Renseigner le profil et les paramètres Nutrition/Sport.
2. Compléter les aliments avec leurs valeurs nutritionnelles et leur source ; les aliments techniques du seed restent `unverified` et sans nutriments.
3. Consulter les 3 recettes de départ, leurs URL, leurs adaptations et leurs ingrédients non liés. Les unités en cuillères, tasses ou unités sources ne sont pas converties.
4. Configurer les lots de stocks et les prix avec leur format et leur source.
5. Configurer précisément le kit dans `Sport > Matériel`, notamment les assemblages d’haltères, avant d'enregistrer une série avec charge externe. Les charges du programme de départ ne sont pas devinées.
6. Générer un menu ou personnaliser le programme de 12 semaines.

Les recettes et prix ne sont pas inventés pour remplir la base. Le falafel CestaChef n'est pas importé parce que les étiquettes du houmous et du pain pita ne sont pas vérifiées pour l'exclusion du lait de vache. Sans recette compatible, la génération de menu signale l'absence de données au lieu d'en créer.

## Import local des prix Mercadona

Dans `Nutrition > Courses`, utilise **Importer un fichier local CSV/JSON** pour ajouter des produits et prix sans appel réseau. Les aliments doivent exister au préalable, et chaque prix doit conserver son produit, format, source et date. Les doublons exacts sont ignorés et les erreurs annulées sans écriture partielle.

Voir le [guide d’import local CSV/JSON](docs/MERCADONA_IMPORT.md) pour les formats et exemples. Aucune API Mercadona non officielle ou service de scraping n’est utilisé.

## Moteur local de prix des recettes

Le package `app/pricing/` calcule le coût consommé, le panier nécessaire, les restes projetés et le coût par portion à partir des prix locaux sourcés et des stocks. Il mutualise les ingrédients de plusieurs recettes, gère les conditionnements, les prix expirés, les zones postales, les devises supportées et les ingrédients facultatifs. Le remplacement manuel d’un produit est disponible dans `Nutrition > Courses`.

Aucun appel Mercadona non autorisé n’est effectué. Le provider est interchangeable, mais la synchronisation en direct reste explicitement indisponible sans API officielle ou autorisation écrite. Voir [docs/PRICING_ENGINE.md](docs/PRICING_ENGINE.md).

## Saisie terminal locale

Le script `scripts/terminal_entry.py` permet de saisir un produit avec son existence confirmée manuellement, son prix, son format et l’URL de son image, puis d’ajouter des recettes sourcées une par une ou depuis un JSON local :

```bash
source .venv/bin/activate
export COMIDA_DATA_DIR="$HOME/Library/Application Support/comida"
python scripts/terminal_entry.py product
python scripts/terminal_entry.py recipe
python scripts/terminal_entry.py import-recipes "$HOME/Documents/recettes.json"
```

Aucune page Mercadona ou Cookpad n’est consultée automatiquement. Les images sont stockées comme URL avec leur licence et leur statut, sans téléchargement automatique. Voir [docs/TERMINAL_ENTRY.md](docs/TERMINAL_ENTRY.md). Les 100+ recettes ne sont pas incluses : elles restent à consulter et saisir avec leurs sources.

## Sauvegardes et restauration

Les sauvegardes sont créées au démarrage si aucune existe, puis quotidiennement à l'horaire configuré (`03:00` UTC par défaut). La rétention est de 14 versions vérifiées.

Chaque archive ZIP contient :

- un instantané cohérent SQLite ;
- les fichiers importants de `data/files/` ;
- un manifeste avec les empreintes SHA-256.

L'archive est vérifiée avant d'être déplacée atomiquement. Une sauvegarde corrompue ne remplace pas une sauvegarde saine. La restauration vérifie l'archive et le contrôle SQLite avant de remplacer les données actives.

Commandes manuelles depuis l'interface `Sauvegardes`, ou en Python :

```bash
source .venv/bin/activate
python - <<'PY'
from pathlib import Path
from app.backups import BackupManager
manager = BackupManager(Path.home() / 'Library' / 'Application Support' / 'comida')
print(manager.create())
PY
```

## Tests et vérifications

```bash
source .venv/bin/activate
python -m compileall -q app scripts
node --check app/static/app.js
pytest
```

Résultat de la dernière exécution dans le sandbox : **49 tests réussis**, plus des smoke tests réels du script terminal pour un produit et un import JSON de recette. Un avertissement de dépréciation du client de test Starlette reste affiché ; il ne masque pas d'échec. Les smoke tests HTTP et du wheel Python ont également été exécutés ; le wheel récent inclut `terminal_entry.py` et `app/pricing/`, et exclut `data/`.

Les tests couvrent les calculs, les API, les stocks, les menus, les courses, les programmes, les séances, le matériel, la persistance, les sauvegardes, la corruption et la restauration. Voir [docs/TESTING.md](docs/TESTING.md).

## Structure

```text
app/
├── nutrition/       règles et API Nutrition
├── sport/           règles et API Sport
├── templates/       coque HTML de l'application
├── static/          CSS, JavaScript et médias CC0
├── seed/            exercices, recettes, GIF et programme sourcés
├── schema.sql       schéma SQLite
├── domain.py        calculs déterministes
├── terminal_entry.py validation et écriture des saisies terminal
├── pricing/         moteur local de coûts, matching et paniers
├── backups.py       sauvegardes et restauration
└── factory.py       configuration FastAPI et sécurité
tests/               tests unitaires et intégration
docs/                architecture, sources, tests et limites
scripts/             seed d'exercices et saisie terminal locale
data/                données d'exécution, exclu de Git
```

## Sources et licences

Les sources sont documentées dans [docs/sources.md](docs/sources.md). Les textes d'exercices sont Unlicense ; les illustrations WebP et les 8 GIF inclus sont CC0. Les recettes de départ sont des consultations manuelles avec instructions reformulées et statut `partial`, pas un import automatique validé. Les images au droit incertain, les vidéos et les médias Gym Visual/RepDB premium ne sont pas inclus.

Mercadona refuse l'accès automatisé à la page fournie. Aucun scraping n'est effectué. Les recettes Mercadona/Cookpad doivent être saisies manuellement avec leur source et leur date ; les prix peuvent être saisis manuellement ou importés localement en CSV/JSON avec leur source et leur date.

## Limites explicites

- Aucun test physique sur téléphone, tablette ou Mac n'a été effectué dans le sandbox.
- Aucun test navigateur automatisé ou test visuel n'a été effectué ; la syntaxe JavaScript est vérifiée.
- La bibliothèque contient 24 exercices, 37 images WebP fixes et 8 GIF CC0 ; les 16 autres exercices n'ont pas de GIF et ne font pas partie du programme de départ. Aucune vidéo n'est incluse.
- Les illustrations WebP CC0 sont générées par IA et non relues par un coach ; les GIF CC0 du dépôt Open Exercise Animations ne sont pas relus par un coach non plus. Ils sont marqués « partiellement vérifié » et fournis comme guides visuels.
- Les instructions initiales sont en anglais et leurs niveaux peuvent différer entre les sources ; le statut reste partiel.
- Les 3 recettes de départ sont partiellement vérifiées, avec adaptations et ingrédients non liés ; leurs nutriments et prix ne sont pas calculés tant que les données sources correspondantes ne sont pas renseignées.
- Aucun import automatique de recettes ou de prix Mercadona/Cookpad/CestaChef/Lavender & Macarons. L’import CSV/JSON des prix, le script terminal et le moteur de prix sont locaux et manuels. Les 100+ recettes demandées ne sont pas encore incluses. La synchronisation Mercadona en direct et les conversions multi-devises ne sont pas disponibles.
- Les besoins caloriques sont des estimations, pas des mesures physiologiques.
- Les conversions entre masse, volume et unités ne sont pas inventées.
- Les données de production doivent être saisies ou importées depuis des sources validées.

Voir [docs/LIMITS.md](docs/LIMITS.md) pour le bilan détaillé.
