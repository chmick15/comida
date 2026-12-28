# Architecture technique

## Stack

- Python 3.12
- FastAPI pour le backend et les formulaires
- SQLite pour la persistance locale
- Jinja2 pour les pages serveur
- JavaScript, CSS et SVG locaux pour l'interface
- pytest pour les tests automatisés

## Principes

- aucun service cloud obligatoire ;
- aucune intelligence artificielle ;
- aucun média ou prix inventé ;
- modules Nutrition et Sport indépendants ;
- écoute loopback par défaut ;
- mode réseau local optionnel avec authentification ;
- sauvegardes atomiques avec contrôle d'intégrité.

## Arborescence cible

```text
app/
├── main.py
├── config.py
├── database.py
├── schema.sql
├── security.py
├── backups.py
├── sources.py
├── nutrition/
├── sport/
├── templates/
└── static/
tests/
docs/
data/
```

`data/` est un dossier d'exécution exclu de Git. Il contiendra la base SQLite, les fichiers utilisateur et les sauvegardes.

## Base de données

Les tables seront préfixées `nutrition_` et `sport_`. Seul le profil général sera partagé.

- Nutrition : aliments, nutriments, recettes, sources, stocks, mouvements, menus, courses, prix et batch cooking.
- Sport : matériel, exercices, médias, programmes, séances, séries et suivi physique facultatif.
- Système : paramètres, sources, statuts de vérification et sauvegardes.

## Sauvegardes

La sauvegarde utilisera l'API de sauvegarde SQLite pour obtenir un instantané cohérent. Elle inclura les fichiers importants, un manifeste SHA-256 et sera écrite dans un fichier temporaire avant d'être vérifiée puis déplacée atomiquement. La restauration sera effectuée dans un dossier de contrôle avant de remplacer les données actives.

## Réseau

Le serveur écoutera sur `127.0.0.1` par défaut. L'accès au réseau local sera un choix explicite avec protection par code d'accès. Aucune exposition Internet ne sera prévue.
