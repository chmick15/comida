# Comida — Nutrition & Sport

Application web personnelle, locale et privée pour gérer la nutrition et l'entraînement sportif. Elle fonctionne sans IA, sans cloud obligatoire et sans abonnement.

## État du projet

Le backend, la base SQLite, l'interface responsive, la bibliothèque d'exercices sourcée et les sauvegardes sont implémentés. Les tests automatisés sont exécutés dans le sandbox de développement.

La base de production ne contient pas de recettes, de prix ou de nutriments fictifs. Elle initialise uniquement les réglages, le registre de sources et 24 exercices réellement sourcés avec 37 illustrations WebP CC0.

## Fonctionnalités implémentées

- Profil commun avec âge direct ou date de naissance, besoins estimés par Mifflin-St Jeor et macronutriments configurables.
- Aliments, recettes, sources, adaptations, portions, historique et calculs nutritionnels.
- Stocks par emplacement, lots, péremptions, mouvements, déduction FIFO et valeur du stock restant.
- Menus hebdomadaires avec quatre modes, exclusions alimentaires, budget, stocks et péremptions.
- Courses déduites des stocks, formats, prix sourcés, alternatives et distinction dépense/coût consommé.
- Batch cooking avec optimisation déterministe du temps et des ingrédients communs.
- Bibliothèque d'exercices, médias locaux avec licence, kit modulaire avec disques assemblables et programmes Full Body ou Upper/Lower.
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
2. Ajouter des aliments avec leurs valeurs nutritionnelles et leur source.
3. Ajouter des recettes avec URL, date de consultation, ingrédients et adaptations.
4. Configurer les lots de stocks et les prix avec leur format et leur source.
5. Configurer précisément le kit de 20 kg dans `Sport > Matériel` et l'incrément de progression.
6. Générer un menu ou un programme.

Les recettes et prix ne sont pas inventés pour remplir la base. Sans recette compatible, la génération de menu signale l'absence de données au lieu d'en créer.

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

Résultat de la dernière exécution dans le sandbox : **24 tests réussis**, plus un smoke test HTTP réel sur `127.0.0.1` et la validation du wheel Python (37 médias inclus, données locales exclues). Un avertissement de dépréciation du client de test Starlette reste affiché ; il ne masque pas d'échec.

Les tests couvrent les calculs, les API, les stocks, les menus, les courses, les programmes, les séances, le matériel, la persistance, les sauvegardes, la corruption et la restauration. Voir [docs/TESTING.md](docs/TESTING.md).

## Structure

```text
app/
├── nutrition/       règles et API Nutrition
├── sport/           règles et API Sport
├── templates/       coque HTML de l'application
├── static/          CSS, JavaScript et médias CC0
├── seed/            exercices sourcés
├── schema.sql       schéma SQLite
├── domain.py        calculs déterministes
├── backups.py       sauvegardes et restauration
└── factory.py       configuration FastAPI et sécurité
tests/               tests unitaires et intégration
docs/                architecture, sources, tests et limites
scripts/             reconstruction du seed d'exercices
data/                données d'exécution, exclu de Git
```

## Sources et licences

Les sources sont documentées dans [docs/sources.md](docs/sources.md). Les textes d'exercices sont Unlicense ; les illustrations incluses sont CC0. Les images au droit incertain, les vidéos et les médias Gym Visual/RepDB premium ne sont pas inclus.

Mercadona refuse l'accès automatisé à la page fournie. Aucun scraping n'est effectué. Les recettes et prix Mercadona/Cookpad doivent être saisis manuellement avec leur source et leur date.

## Limites explicites

- Aucun test physique sur téléphone, tablette ou Mac n'a été effectué dans le sandbox.
- Aucun test navigateur automatisé ou test visuel n'a été effectué ; la syntaxe JavaScript est vérifiée.
- La bibliothèque initiale contient 24 exercices et des images fixes WebP, pas de GIF ni de vidéo.
- Les illustrations CC0 sont générées par IA et non relues par un coach ; elles sont marquées « partiellement vérifié ».
- Les instructions initiales sont en anglais et leurs niveaux peuvent différer entre les deux sources ; le statut reste partiel.
- Aucun import automatique de recettes ou de prix Mercadona/Cookpad.
- Les besoins caloriques sont des estimations, pas des mesures physiologiques.
- Les conversions entre masse, volume et unités ne sont pas inventées.
- Les données de production doivent être saisies ou importées depuis des sources validées.

Voir [docs/LIMITS.md](docs/LIMITS.md) pour le bilan détaillé.
