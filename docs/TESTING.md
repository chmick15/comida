# Vérifications techniques

## Commandes exécutées

```bash
python -m compileall -q app scripts
node --check app/static/app.js
pytest
```

Dernière exécution dans le sandbox : **49 tests réussis**, plus des smoke tests réels du script terminal pour la saisie d’un produit avec prix/image et l’import JSON d’une recette. Les smoke tests HTTP et du wheel Python ont également été exécutés ; le wheel récent inclut `terminal_entry.py` et `app/pricing/`, et exclut `data/`.

Un avertissement de dépréciation concerne l'utilisation de `httpx` par `starlette.testclient`. Il ne correspond pas à un échec fonctionnel.

## Couverture

- conversion des unités et interdiction des conversions impossibles ;
- Mifflin-St Jeor avec âge direct ou date de naissance, macronutriments et données manquantes ;
- kit modulaire avec disques assemblables et accessoires non pesés exclus ;
- migration d’une base existante sans perte de données ;
- arrondi déterministe des macros ;
- création et modification des aliments, recettes et sources ;
- recalcul des portions et nutriments ;
- lots, mouvements, déduction FIFO et refus de stock insuffisant ;
- exclusion des aliments interdits ;
- génération des menus avec budget, stocks et péremptions ;
- courses, prix et batch cooking ;
- import local CSV/JSON Mercadona : alias, validation atomique, unités, doublons, fichiers invalides et totaux de courses ;
- saisie terminal : produit non confirmé sans prix, prix et image persistés, doublons, unités incompatibles, recettes sourcées, exclusions et rollback d’un lot JSON ;
- moteur de prix : matching exact et incompatible, alternatives, remplacement manuel, stocks partiels/suffisants, produits à l’unité, options facultatives, mutualisation, prix expirés/indisponibles, devises, zones postales, persistance et synchronisation indisponible ;
- bibliothèque de 24 exercices et 45 médias dont 8 GIF CC0 ;
- 3 recettes sourcées avec adaptations, absence de nutriments/prix inventés et falafel exclu pour étiquettes non vérifiées ;
- programme de départ de 12 semaines, GIF obligatoires, charges externes `null` et progression avec semaine de récupération ;
- migration additive d'une base existante sans réinitialiser le profil, le matériel ou les données utilisateur ;
- génération de 36 jours de programme sur 12 semaines ;
- enregistrement des séries, volume et progression ;
- refus des charges impossibles et des charges nulles incompatibles ;
- mensurations et photos locales ;
- valeur du stock, prix au kg/litre et alternatives ;
- persistance après redémarrage sans duplication du seed ;
- sauvegarde, vérification, restauration, rétention et démarrage du planificateur ;
- refus d'une archive corrompue sans remplacement des données ;
- en-têtes de sécurité, authentification réseau local simulée, cookie et CSRF ;
- service de la coque SPA.

## Vérifications non exécutées

- accès physique depuis un téléphone ou une tablette ;
- test sur macOS ;
- test navigateur automatisé ou inspection visuelle ;
- import réseau en production depuis Mercadona ou Cookpad ;
- test de charge du serveur ou de nombreuses connexions simultanées.

Ces limites ne sont pas présentées comme des réussites.
