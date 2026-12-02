# Journal des changements

Ce document décrit les versions publiées et les évolutions en cours de JiJou Framework.

## 1.1.1 — en préparation

- Identifiant SQL `DB_USER` indépendant du compte système `USER`, pour MySQL et PostgreSQL.
- Points de montage présents après clonage grâce aux marqueurs de `logs/` et `dist/` ; sorties ignorées et marqueur préservé à la génération.
- Permissions Linux du dossier de sortie documentées, sans rendre le code inscriptible.
- Ouverture immédiate du journal et trace d'initialisation réelle, avec rotation conservée.
- Noms de volumes génériques préfixés par Compose ; noms physiques historiques préservés dans la variante legacy.
- Utilisateur Linux `appuser` (UID 10001 inchangé), mode `APP_DEV` et titre commun issu de `APP_NAME`.
- Documentation et tests actualisés. Aucune migration des données ni nouvelle fonctionnalité métier.
- Recette Windows 10 / Docker Engine sous WSL 2 encore nécessaire avant certification de cet environnement.

## 1.1.0 — en cours

- Générateur statique autonome Python/Jinja, compatible MySQL et PostgreSQL, avec export dans `dist/`.
- Sélection explicite des données publiques, affiche générique et contrôles des futures images locales.
- Bouton privé « Générer mon site » : POST protégé par CSRF, retour JSON et erreurs journalisées.
- Réutilisation du même générateur depuis le terminal et l’administration, avec verrou commun.
- Tests du circuit HTTP, du JavaScript et de la génération ; recette automatisée sur des bases temporaires des deux moteurs.
- Téléchargement des affiches réservé aux stagiaires ; publication Pages et automatisation non implémentées.

## 1.0.0 — publiée

### Fonctionnalités

- Framework pédagogique Python/Flask pour la formation CDA, illustré par la gestion de films.
- Routage dynamique, composition des vues Jinja et échanges AJAX/JSON avec DataTables.
- Pilotes MySQL et PostgreSQL sélectionnés par `DB_DRIVER`, derrière une abstraction commune.
- Création du premier compte, connexion par mot de passe haché et sessions Flask.
- Consultation des informations TMDB depuis le listing.
- Gestion centralisée des exceptions et rotation du journal applicatif.

### Déploiement et développement

- Image Python Linux avec Gunicorn exécuté sans privilèges root.
- Caddy pour le reverse proxy et HTTPS ; certificats et journaux persistants.
- Profils Compose par moteur et attente de disponibilité des bases.
- Mode développement : montage du code local, rechargement Python et Jinja, cache HTTP désactivé.
- Noms de conteneurs et volumes isolés par projet ; variante de transition pour les volumes historiques.
- Documentation d’installation, de diagnostic, des tests et des notions Docker.

### Sécurité et corrections

- Initialisation du premier compte fermée par défaut et refus d’une ouverture sur une écoute Docker publique.
- Contrôle de cohérence entre le profil Compose et le pilote SQL.
- Mot de passe de 15 caractères minimum à la création en production ; seuil pédagogique de 4 en développement.
- Nettoyage de la session lors d’une nouvelle authentification.
- Déconnexion en POST avec protection CSRF et redirection 303.
- Réponse 404 pour les modules qui ne sont pas des contrôleurs, notamment `FilmForm`.
- Schémas MySQL en `utf8mb4` et unicité de l’e-mail dans les deux moteurs.
- Actualisation des dépendances Python, de jQuery et de DataTables ; adaptation des styles du tableau.
- Exclusion des copies `.env*`, clés privées, journaux et caches de tests de Git et du contexte Docker.

### Validation

- Tests unitaires des contrôleurs, formulaires, pilotes, erreurs, API, configuration et protections de publication.
- Tests séparés pour MySQL et PostgreSQL, sans utilisation des bases réelles.
- Bilan daté et limites des vérifications dans [docs/verification-publication.txt](docs/verification-publication.txt).

### Points de transition

- Les nouveaux noms de volumes ne récupèrent pas automatiquement les données des anciens volumes.
- Les schémas d’exemple ne modifient pas les bases existantes ; une migration séparée est nécessaire.
- L’utilisation de plusieurs workers Gunicorn nécessite de revoir la rotation partagée du journal.
- Le certificat du domaine réel et la recette complète sur le VPS restent propres à chaque déploiement.
