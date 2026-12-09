# Journal des changements

Ce document décrit les versions publiées et les évolutions en cours de JiJou Framework.

## 1.1.1 — recette locale validée le 09/12/2026, publiée le 09/12/2026

- Identifiant SQL `DB_USER` indépendant du compte système `USER`, pour MySQL et PostgreSQL.
- Points de montage présents après clonage grâce aux marqueurs de `logs/` et `dist/` ; sorties ignorées et marqueur préservé à la génération.
- Permissions Linux du dossier de sortie documentées, sans rendre le code inscriptible.
- Ouverture immédiate du journal et trace d'initialisation réelle, avec rotation conservée.
- Noms de volumes génériques préfixés par Compose ; noms physiques historiques préservés dans la variante legacy.
- Utilisateur Linux `appuser` (UID 10001 inchangé), mode `APP_DEV` et titre commun issu de `APP_NAME`.
- Documentation et tests actualisés. Aucune migration des données ni nouvelle fonctionnalité métier.
- Recette manuelle locale validée le 09/12/2026 avec MySQL et PostgreSQL sous Docker Engine dans WSL 2, sur l’environnement testé ; pas de certification générale de toutes les configurations.
- Génération et consultation du catalogue statique validées.
- Déclarations `METHODES_HTTP` et `FORMAT_REPONSE` obligatoires pour les contrôleurs concernés par le routeur dynamique, selon la convention du projet ; aucun nouveau contrôle bloquant ajouté au routeur.
- Commentaires pédagogiques de `ListeFilm.py` reproduits à l’identique : 20 commentaires ajoutés dans 10 autres fichiers, sans changement des instructions Python.
- Consignes clarifiées : redémarrage pour les options lues uniquement par Python, recréation via Compose pour les variables injectées dans les conteneurs.
- Publication officielle à effectuer ; déploiement dynamique sur VPS toujours non testé.

## 1.1.0 — publiée le 01/12/2026

- Générateur statique autonome Python/Jinja, compatible MySQL et PostgreSQL, avec export dans `dist/`.
- Sélection explicite des données publiques, affiche générique et contrôles des futures images locales.
- Bouton privé « Générer mon site » : POST protégé par CSRF, retour JSON et erreurs journalisées.
- Réutilisation du même générateur depuis le terminal et l’administration, avec verrou commun.
- Tests du circuit HTTP, du JavaScript et de la génération ; recette automatisée sur des bases temporaires des deux moteurs.
- Publication du catalogue sur GitHub Pages et déploiement automatique via GitHub Actions validés en V1.1.0.
- Récupération des affiches, stockage local et chemins en base toujours réservés à l’exercice des stagiaires.

## 1.0.0 — publiée le 27/11/2026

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
