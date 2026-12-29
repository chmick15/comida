# Saisie terminal locale

Le script `scripts/terminal_entry.py` permet de renseigner l’application depuis le terminal, sans appel réseau. Il utilise la même base SQLite que l’application.

## Configuration sur le Mac

```bash
cd "$HOME/Documents/comida"
source .venv/bin/activate
export COMIDA_DATA_DIR="$HOME/Library/Application Support/comida"
```

Si les données sont restées dans le dossier du projet, ne définis pas `COMIDA_DATA_DIR` et utilise le même dossier que le serveur.

## Produit, prix et image

```bash
python scripts/terminal_entry.py product
```

Le script demande successivement :

1. le nom de l’aliment et son unité de base ;
2. si l’aliment contient de la viande, du poisson ou du lait de vache ;
3. si tu as vérifié toi-même que le produit existe chez Mercadona (`o`, `n` ou `?`) ;
4. si l’existence est confirmée, le produit exact, la marque, le format, le prix, l’URL et la date ;
5. facultativement, l’URL de l’image, sa source, sa licence, sa date et son statut.

Si la réponse est `n` ou `?`, aucun prix n’est créé. Un nouvel aliment est enregistré avec le statut `unavailable` ou `unverified`. Les aliments existants ne sont pas réinitialisés.

L’image n’est **ni téléchargée ni affichée automatiquement**. Son URL est conservée avec sa traçabilité. Pour un statut `verified` ou `partial`, une licence est obligatoire ; sinon utilise `unverified`.

## Recette sourcée

```bash
python scripts/terminal_entry.py recipe
```

La recette doit avoir une URL exacte et une date de consultation. Les ingrédients peuvent être reliés à un aliment existant par son nom. Une recette contenant un aliment exclu est refusée. Une recette avec des ingrédients non liés ne peut pas être marquée `verified`.

## Import JSON local de plusieurs recettes

```bash
python scripts/terminal_entry.py import-recipes "$HOME/Documents/recettes.json"
```

Exemple de **format**, avec des valeurs fictives qui ne sont pas des recettes ou des prix réels :

```json
{
  "recipes": [
    {
      "name": "Nom de la recette consultée",
      "source_url": "https://example.org/remplacer-par-la-recette",
      "consulted_on": "2026-12-28",
      "portions": 2,
      "category": "dejeuner",
      "status": "partial",
      "exclusions_confirmed": true,
      "adaptations": "Décrire toute adaptation par rapport à la source",
      "ingredients": [
        {"food": "Riz blanc", "quantity": 300, "unit": "g"},
        {"name": "Ingrédient non encore lié", "quantity": 100, "unit": "g"}
      ]
    }
  ]
}
```

Le fichier doit faire moins de 2 Mo. `exclusions_confirmed: true` est obligatoire pour chaque recette : il confirme manuellement l’absence de viande, de poisson et de lait de vache. Toutes les recettes sont validées avant écriture ; une erreur annule tout l’import. Les doublons de nom et d’URL de source sont ignorés. Les ingrédients avec la clé `food` sont reliés par leur nom exact ; sinon ils restent non liés et ne peuvent pas être marqués `verified`.

## Limites

- Aucune page Mercadona ou Cookpad n’est consultée par le script.
- Les 100+ recettes ne sont pas incluses dans cette version. Elles doivent être consultées et saisies manuellement avec leurs sources, ou fournir un JSON local après vérification des droits de réutilisation.
- Les images distantes ne sont pas téléchargées et leur licence inconnue reste `unverified`.
- Les nutriments et les prix manquants restent `null` ou inconnus, jamais inventés.
