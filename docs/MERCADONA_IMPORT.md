# Import local des prix Mercadona

L’import fonctionne **uniquement depuis un fichier local**. L’application n’appelle ni l’API non officielle de Mercadona, ni un service de scraping, ni une API tierce.

## Utilisation

1. Dans `Nutrition > Stocks > Aliments`, créer ou compléter les aliments qui seront utilisés dans les recettes.
2. Dans `Nutrition > Courses`, ouvrir **Importer un fichier local CSV/JSON**.
3. Choisir un fichier `.csv` ou `.json` encodé en UTF-8, de 2 Mo maximum.
4. Renseigner si nécessaire la source URL, la date de consultation et le statut par défaut.
5. Valider l’import. Les prix sont ensuite utilisables par la liste de courses du menu hebdomadaire.

Chaque ligne doit contenir :

- l’aliment existant (`food`) ;
- le produit précis (`product_name`) ;
- le format (`format_qty` et `format_unit`) ;
- le prix du format (`package_price`) ;
- la source (`source_url`) et la date de consultation (`consulted_on`) ;
- le statut (`status`), avec `partial` par défaut.

Le marque (`brand`) est facultatif. Les valeurs de la ligne sont prioritaires sur les valeurs par défaut du formulaire ou du JSON. Les unités du format doivent être convertibles vers l’unité de l’aliment ; aucune conversion masse/volume ou unité/gramme n’est inventée.

Les champs optionnels `currency`, `postal_code`, `availability`, `promo_price`, `valid_from`, `valid_to` et `external_id` sont également acceptés, avec les alias français correspondants. Les prix d’une autre zone postale sont conservés séparément et ne sont pas mélangés dans le moteur.

## Exemple CSV

Les valeurs ci-dessous illustrent uniquement le format ; ce ne sont pas des prix Mercadona vérifiés.

```csv
food,product_name,brand,format_qty,format_unit,package_price,source_url,consulted_on,status
Riz blanc,Produit à remplacer,Hacendado,1,kg,2.50,https://example.org/remplacer-par-l-url-du-produit,2026-12-28,unverified
Lentilles cuites,Produit à remplacer,Hacendado,500,g,1.20,https://example.org/remplacer-par-l-url-du-produit,2026-12-28,estimated
```

Les alias français sont acceptés : `aliment`, `produit`, `marque`, `quantite_format`, `unite_format`, `prix`, `url`, `date` et `statut`. Les délimiteurs virgule et point-virgule sont pris en charge.

## Exemple JSON

```json
{
  "source_url": "https://example.org/remplacer-par-la-source-du-fichier",
  "consulted_on": "2026-12-28",
  "status": "partial",
  "prices": [
    {
      "food": "Riz blanc",
      "product_name": "Produit à remplacer",
      "brand": "Hacendado",
      "format_qty": 1,
      "format_unit": "kg",
      "package_price": 2.50
    }
  ]
}
```

Un tableau JSON d’objets est également accepté. Une entrée unique peut être envoyée comme objet JSON. Les clés `products` et `defaults` sont acceptées comme alternatives à `prices` et aux valeurs au niveau racine.

## Contrôles et comportement

- toute erreur de ligne annule l’import complet, sans prix partiellement écrit ;
- les doublons exacts sont ignorés et comptés dans la réponse ;
- un nouveau prix ou une nouvelle date crée une nouvelle ligne historique, sans écraser l’ancien prix ;
- les aliments inconnus doivent être créés avant l’import ;
- les prix inconnus restent comptés comme tels dans la liste de courses ;
- `estimated_spend` correspond aux formats à acheter avec prix connu, `consumed_cost` au coût des quantités consommées et `stock_value` à la valeur estimée du stock restant.

Le budget hebdomadaire reste configurable dans les paramètres Nutrition, avec les valeurs par défaut de 40 à 45 €. Aucun total n’est présenté comme fiable tant que tous les prix nécessaires ne sont pas renseignés.

## API locale

Le endpoint `POST /api/imports/mercadona/prices` attend un upload multipart avec le champ `file` et les champs facultatifs `source_url`, `consulted_on` et `status`. Il ne contient aucune logique d’appel sortant.

Pour une saisie interactive produit par produit, avec confirmation manuelle de l’existence et URL d’image, voir [TERMINAL_ENTRY.md](TERMINAL_ENTRY.md). Pour les calculs et la sélection des produits, voir [PRICING_ENGINE.md](PRICING_ENGINE.md).
