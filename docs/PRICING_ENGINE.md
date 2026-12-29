# Moteur local de prix des recettes

## Périmètre et conformité

Ce moteur calcule les coûts de manière déterministe à partir des aliments, recettes, stocks et prix déjà présents dans la base locale. Il ne contient aucune IA et n’effectue aucun appel réseau.

Aucune API publique officielle Mercadona n’a été identifiée lors de l’audit. Les conditions de Mercadona restreignent la copie et la réutilisation sans autorisation écrite, et l’accès automatisé aux pages et endpoints internes est bloqué. Les endpoints non officiels, scrapers et services tiers ne sont pas intégrés.

Les datasets Zenodo trouvés ne sont pas utilisés : leurs pages n’étaient pas lisibles automatiquement et les extraits indiquaient des restrictions non commerciales/partage à l’identique. Open Food Facts et Open Prices sont documentés comme une alternative potentielle sous ODbL/DbCL, avec attribution, share-alike, limites de débit et exports. Ils ne sont pas connectés dans cette version ; leur couverture Mercadona et leurs obligations doivent être validées avant toute intégration.

## Architecture

Le package `app/pricing/` sépare les responsabilités :

- `engine.py` : `RecipeEngine`, orchestration et persistance ;
- `normalizer.py` : normalisation des noms et score conservateur de compatibilité ;
- `matcher.py` : candidats compatibles, prix courants et unités compatibles ;
- `selector.py` : sélection automatique, alternatives et remplacement manuel ;
- `pantry.py` : lecture des lots et quantités disponibles, sans écriture ;
- `converter.py` : conversions masse, volume et unités identiques ;
- `calculator.py` : `CostCalculator` et `ShoppingListOptimizer` ;
- `providers.py` : provider local et provider Mercadona local, sans synchronisation en direct.

Les tables existantes sont réutilisées sans duplication : `foods` correspond aux ingrédients, `recipe_ingredients` aux lignes de recette, `inventory_lots` aux `pantry_items`, `stock_movements` aux `pantry_movements` et `prices` aux produits/prix (`products` et `product_prices` dans le modèle logique). Les nouvelles tables sont `product_ingredient_matches`, `user_product_preferences`, `price_calculations`, `shopping_lists` et `shopping_list_items`. Les champs de `prices` ajoutent devise, zone postale, disponibilité, promotion, validité et identifiant externe. `recipe_ingredients.optional` identifie les ingrédients facultatifs.

## Calculs

Pour chaque ingrédient non facultatif :

```text
quantité nécessaire = quantité recette × portions demandées / portions de base
quantité à acheter = max(0, quantité nécessaire - stock disponible)
emballages = plafond(quantité à acheter / quantité par emballage)
coût consommé = quantité nécessaire × prix effectif par unité
coût panier = emballages × prix effectif de l’emballage
reste projeté = stock non utilisé + emballages achetés - quantité achetée utilisée
coût par portion = coût consommé total / portions demandées
```

Les conversions entre masse et volume ou entre unités et grammes ne sont pas inventées. Un produit dont le conditionnement est incompatible n’est pas sélectionné. Les prix d’une devise autre que EUR ne sont pas mélangés aux prix EUR. Les prix historiques sans devise sont migrés en EUR, car l’interface existante affichait déjà des euros. Les ingrédients facultatifs sont exclus du panier obligatoire. Les valeurs incomplètes restent `null` et sont comptées comme prix inconnus.

La sélection automatique compare le coût du panier pour la quantité nécessaire, puis le prix unitaire, le gaspillage et l’identifiant. Une préférence manuelle ou un matching manuel prioritaire est respecté seulement si le produit est compatible, disponible et valide à la date de calcul. Les prix expirés, obsolètes, indisponibles ou spécifiques à une autre zone postale sont exclus. Les prix sans zone restent utilisables mais leur zone est signalée comme non renseignée.

## API

- `GET /api/recipes/{id}/cost?portions=N` : coût détaillé sans écriture ;
- `POST /api/recipes/{id}/cost` : calcul et enregistrement dans `price_calculations` ;
- `GET /api/shopping/optimized?week_start=AAAA-MM-JJ` : panier mutualisé du menu ;
- `POST /api/shopping/lists?week_start=AAAA-MM-JJ` : enregistrement du panier ;
- `GET /api/foods/{id}/product-options` : produits candidats ;
- `PUT /api/foods/{id}/preferred-price` avec `{"price_id": N}` ou `null` : remplacement manuel ou retour à l’automatique.

Le code postal de la zone tarifaire se règle dans `Nutrition > Paramètres`. Les anciens endpoints `/api/shopping` et `/api/recipes/{id}` restent disponibles.

## Stocks et synchronisation

Un calcul ne modifie jamais `inventory_lots` ni `stock_movements`. La déduction existe toujours uniquement après `prepare` ou validation d’un repas avec déduction automatique activée.

`MercadonaDataProvider.synchronize()` lève `ProviderUnavailable` : aucune synchronisation en direct n’est présentée comme disponible. Les prix sont saisis manuellement ou importés localement en CSV/JSON avec source, date, devise, zone, disponibilité, promotion et validité.

## Vérifications

Les tests couvrent le matching exact, les alternatives, le remplacement manuel, les stocks partiels ou suffisants, les produits à l’unité, les ingrédients facultatifs, la mutualisation, les prix expirés ou indisponibles, les unités incompatibles, les devises non supportées, les zones postales, la persistance et l’échec explicite de synchronisation.

Limites : pas de source Mercadona en direct, pas de conversion multi-devises, pas de test navigateur automatisé ou physique Mac/téléphone/tablette.
