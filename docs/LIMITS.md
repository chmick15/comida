# Bilan et limites restantes

## Fonctionnel

- Les recettes, les prix et les nutriments de production ne sont pas préremplis avec des données fictives. L'utilisateur doit les saisir ou les importer depuis des sources validées.
- Mercadona refuse l'accès automatisé à la page fournie. Cookpad n'a pas été validé pour un import automatique. La saisie manuelle avec source et date est le chemin prévu.
- La bibliothèque initiale contient 24 exercices. Elle ne constitue pas une bibliothèque exhaustive.
- Les médias initiaux sont des images WebP fixes. Aucun GIF ou vidéo n'est inclus sans licence clairement validée.
- Les illustrations CC0 sont générées par IA et non relues par un coach. Leur statut est « partiellement vérifié ».
- Les instructions initiales sont en anglais. Les niveaux peuvent différer entre Free Exercise DB et Open Exercise Illustrations ; le seed conserve un statut partiel.
- Les besoins caloriques et macronutriments sont des estimations. Mifflin-St Jeor ne s'applique pas au sexe « other » sans cible manuelle.
- Les conversions d'unités sont limitées aux familles masse, volume et unités identiques.
- Les accessoires non pesés sont exclus du total et des charges calculées ; seules les charges démontrables à partir des éléments renseignés sont proposées.
- Les prix sont saisis manuellement avec source, format et date. Aucun prix inconnu n'est remplacé par une estimation silencieuse.
- Les programmes ne garantissent pas un résultat physique à une date donnée.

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
