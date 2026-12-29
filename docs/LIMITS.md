# Bilan et limites restantes

## Fonctionnel

- Les recettes, les prix et les nutriments de production ne sont pas préremplis avec des données fictives. Trois recettes de départ sont disponibles avec source, date et adaptations ; leurs nutriments et prix restent incomplets tant que les données correspondantes ne sont pas renseignées. Les 100+ recettes demandées ne sont pas encore incluses.
- Mercadona refuse l'accès automatisé à la page fournie. Cookpad, CestaChef et Lavender & Macarons ne sont pas importés automatiquement. La saisie manuelle avec source et date, le script terminal ou l’import local CSV/JSON documenté dans [MERCADONA_IMPORT.md](MERCADONA_IMPORT.md) sont les chemins prévus. Aucune API non officielle ou service de scraping n'est intégré.
- Le falafel CestaChef n'est pas inclus car les étiquettes du houmous et du pain pita ne sont pas vérifiées pour l'exclusion du lait de vache.
- La bibliothèque contient 24 exercices et ne constitue pas une bibliothèque exhaustive. Seuls 8 exercices ont un GIF CC0 ; les 16 autres n'ont pas d'animation et sont exclus du programme de départ.
- Les médias initiaux sont des images WebP fixes et 8 GIF CC0. Aucune vidéo n'est incluse.
- Les illustrations WebP CC0 sont générées par IA et non relues par un coach. Les GIF du dépôt Open Exercise Animations ne sont pas relus par un coach non plus. Leur statut est « partiellement vérifié » et ils sont des guides visuels.
- Les instructions initiales sont en anglais. Les niveaux peuvent différer entre Free Exercise DB et Open Exercise Illustrations ; le seed conserve un statut partiel.
- Les besoins caloriques et macronutriments sont des estimations. Mifflin-St Jeor ne s'applique pas au sexe « other » sans cible manuelle.
- Les conversions d'unités sont limitées aux familles masse, volume et unités identiques.
- Les accessoires non pesés sont exclus du total et des charges calculées ; seules les charges démontrables à partir des éléments renseignés sont proposées.
- Les prix sont saisis manuellement avec source, format et date. Aucun prix inconnu n'est remplacé par une estimation silencieuse.
- Le moteur de prix est local et ne synchronise pas Mercadona en direct. Seules les conversions masse/volume/unités identiques et les prix EUR sont calculés ; les autres devises et conversions sont signalées comme indisponibles.
- Open Food Facts/Open Prices n’est pas connecté : son utilisation exige de valider la couverture, l’attribution, le share-alike et les limites d’API.
- Le programme de départ est une proposition débutante, pas une prescription médicale. Il faut configurer le kit avant les séries avec haltères et adapter les charges à l'exécution et à la récupération.
- Les programmes ne garantissent pas un résultat physique à une date donnée. L'adaptation automatique à la fatigue et aux courbatures reste à approfondir ; la progression rule-based existante ne remplace pas un avis professionnel.

## Technique

- Le sandbox ne permet pas de tester l'accès depuis un Mac, un téléphone ou une tablette physique.
- Le mode réseau local avec code d'accès est implémenté mais non validé sur un réseau physique.
- Aucun test navigateur automatisé ou test de rendu visuel n'a été exécuté. La syntaxe JavaScript est vérifiée avec Node.
- Le planificateur de sauvegarde utilise un thread daemon Python. Il faut laisser l'application démarrée pour qu'il fonctionne ; au réveil du Mac, il rattrape une sauvegarde manquée le jour suivant.
- Les sauvegardes sont locales. Une copie supplémentaire sur un support externe reste recommandée par l'utilisateur, sans fonctionnalité d'export intégré.
- Le serveur n'est pas prévu pour une exposition Internet, un multi-utilisateur ou un trafic important.

## Choix de sécurité

- Loopback par défaut.
- Authentification et jeton CSRF pour les requêtes réseau local.
- Requêtes SQL paramétrées.
- Validation des URL HTTP(S), des unités, des charges et des chemins de fichiers.
- Photos et médias utilisateur stockés localement avec taille et type limités.
- Aucune notification, aucun export utilisateur et aucune IA.
- Le script terminal conserve les URL d’images avec leur statut, mais ne les télécharge pas et ne les affiche pas si leur licence n’est pas validée.
