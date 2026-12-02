# JiJou Framework Python

Framework pédagogique destiné aux stagiaires **CDA — Concepteur Développeur d’Applications**. L’application de référence permet de gérer des films et de consulter des informations complémentaires via TMDB.

## Version actuelle — V1.0.0

Le premier commit sur la branche `main` est publié sur GitHub dans un **dépôt privé**. La release **v1.0.0 est en préparation** et cette version est désormais **gelée fonctionnellement**. Le répertoire de travail officiel est `jijou-framework-python`.

La recette fonctionnelle en environnement **Docker local a été validée avec MySQL et PostgreSQL**. Le déploiement dynamique sur VPS avec Gunicorn et Caddy reste facultatif et n’a pas encore fait l’objet d’une recette en production.

## Fonctionnalités

- Routage dynamique, contrôleurs Python et vues HTML/Jinja.
- CRUD des films avec AJAX, JSON et DataTables.
- Formulaires Flask-WTF, validation et protection CSRF.
- Création contrôlée du premier compte, authentification et déconnexion en POST.
- Pilotes MySQL et PostgreSQL derrière une classe abstraite commune.
- Gestion centralisée des exceptions, réponses HTML/JSON et rotation des journaux.
- Consultation de TMDB dans une fenêtre modale, facultative pour le CRUD.
- Docker Compose, Gunicorn et Caddy ; mode développement sans reconstruction du code.

## Prérequis

Installer Docker Desktop avec les conteneurs Linux sur Windows, ou Docker Engine et le plugin Compose sur Linux. Utiliser une version récente de Compose, au minimum 2.20.0, prenant en charge les dépendances optionnelles.

Python, MySQL, PostgreSQL et leurs bibliothèques n’ont pas besoin d’être installés sur le poste. Une connexion Internet est nécessaire pour télécharger les images et dépendances, ainsi que pour TMDB.

Les commandes ci-dessous se lancent depuis la racine du projet. Les exemples de copie sont en PowerShell.

## Première installation locale

### 1. Préparer la configuration

Pour une nouvelle installation uniquement, copier le modèle, sans écraser un `.env` déjà configuré :

```powershell
Copy-Item .env.example .env
```

Dans `.env`, remplacer les valeurs `A_REMPLACER`, notamment `PASSWORD`, `ROOT_PASSWORD` et `SESSION_SECRET`. Renseigner aussi `DEFAULT_EMAIL` pour pgAdmin. Les valeurs sont lues sans retrait des guillemets : ne pas entourer les secrets de guillemets. Pour éviter les différences d’interprétation avec Compose, privilégier des secrets hexadécimaux aléatoires.

On peut générer un secret sans installer Python sur le poste :

```powershell
docker run --rm python:3.14-slim-bookworm python -c "import secrets; print(secrets.token_hex(32))"
```

Générer des valeurs distinctes pour les différents secrets et ne jamais les publier.

Choisir un seul moteur :

| Moteur | `DB_DRIVER` | `COMPOSE_PROFILES` |
|---|---|---|
| MySQL | `mysql` | `mysql` |
| PostgreSQL | `postgresql` | `postgresql` |

En Docker, le programme utilise automatiquement `mysql:3306` ou `postgres:5432`. `HOST` et `PORT` restent destinés à une exécution hors Docker. Les données des deux moteurs sont indépendantes.

Pour créer le premier compte en local :

```ini
APP_ENV=development
SITE_ADDRESS=http://localhost
WEB_BIND=127.0.0.1
COOKIE_SECURE=false
INITIALISATION_AUTORISEE=true
```


### Installation neuve V1.1.1 : Windows, WSL 2 et Linux

L'identifiant SQL se configure avec `DB_USER` (et non `USER`, réservé couramment
au compte système Linux). Ne pas exécuter `unset USER` : ce contournement n'est
plus nécessaire. Les images reçoivent toujours leurs variables natives
`MYSQL_USER` ou `POSTGRES_USER`, et leurs healthchecks les utilisent.

Les fichiers `logs/.gitkeep` et `dist/.gitkeep` doivent être inclus dans le dépôt :
ils garantissent les points de montage après clonage. Les autres fichiers de
ces dossiers restent ignorés. Le générateur conserve `dist/.gitkeep`.
Le code reste monté en lecture seule ; seuls le volume de logs et `dist/` sont
inscriptibles. Le conteneur fonctionne comme `appuser`, UID 10001.

Sur Docker Engine Linux/WSL 2, un clone appartient généralement à l'utilisateur
Linux (souvent UID 1000). Après le build et avant le premier démarrage, attribuer
uniquement le dossier de sortie à l'UID applicatif :

```sh
docker compose -f compose.yaml -f compose.dev.yaml build app
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps --user 0:0 app chown 10001:10001 /app/dist
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

La commande ponctuelle utilise root pour préparer ce dossier ; le service app
reste non-root. Elle ne modifie ni le code, ni les bases, ni les volumes SQL.
Sur Docker Desktop Windows, les permissions des fichiers partagés sont gérées
différemment : le démarrage habituel avec `up -d --build` reste disponible.
Sur WSL 2, privilégier un clone dans le système de fichiers Linux, par exemple
`~/projets/mon-application`. Sur un montage `/mnt/c`, les règles de permissions
peuvent dépendre de la configuration Windows/WSL ; ne pas contourner un refus
avec `chmod 777` sur le projet.

Pour personnaliser le préfixe Compose dans `.env`, on peut ajouter :

```ini
COMPOSE_PROJECT_NAME=mnsp
```

Les clés de volumes sont `app_logs`, `caddy_data`, `caddy_config`, `mysql_data`,
`postgres_data`, `pgadmin_data`. Compose ajoute le préfixe du projet ; `-p`
reste prioritaire sur `COMPOSE_PROJECT_NAME`. Aucun nom physique n'est imposé
par le fichier principal.

ATTENTION aux installations existantes : changer les clés de volumes ou le
préfixe peut sélectionner de nouveaux volumes vides, sans migrer les anciennes
données. Ne pas supprimer les anciens volumes. Cette version vise une
installation neuve et ne fournit pas de migration. Le fichier
`compose.legacy-volumes.yaml` conserve seulement les noms physiques historiques
qu'il référençait déjà ; il ne détecte pas les volumes des autres installations.

`APP_DEV` remplace `CINEMA_DEV` : recréer le service après changement de Compose.
Le titre HTML commun utilise `APP_NAME`, avec échappement Jinja. Les noms de
l'application Cinéma, des tables, des dumps et du catalogue restent métier.

La recette a été effectuée dans des conteneurs Linux sur Docker Desktop Windows.
La compatibilité Windows 10 + Docker Engine sous WSL 2 reste à confirmer par
une recette sur cet environnement précis.

### 2. Démarrer

```powershell
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
docker compose ps
```

Les schémas `database/*.example.sql` sont importés automatiquement uniquement lors de la première initialisation d’un volume vide. Ils ne contiennent aucun compte ni donnée métier.

Ouvrir **http://localhost**, créer le premier compte, puis remettre :

```ini
INITIALISATION_AUTORISEE=false
```

Faire relire ce réglage :

```powershell
docker compose restart app
```

Si la base est vide et l’initialisation fermée, l’accueil renvoie volontairement une erreur 403. Dès qu’un compte existe, cette page ne permet plus de créer un compte supplémentaire.

### 3. Accéder aux services

| Service | Adresse sur le poste |
|---|---|
| Application via Caddy | http://localhost |
| phpMyAdmin, profil MySQL | http://localhost:8081 |
| pgAdmin, profil PostgreSQL | http://localhost:8082 |
| MySQL depuis un outil du poste | `127.0.0.1:3308` |
| PostgreSQL depuis un outil du poste | `127.0.0.1:5432` |

Dans pgAdmin, enregistrer le serveur avec l’hôte **`postgres`**, le port **5432** et les valeurs `DATABASE`, `DB_USER`, `PASSWORD`. L’identification à pgAdmin utilise `DEFAULT_EMAIL` et `ROOT_PASSWORD`.

Deux projets exécutés simultanément doivent avoir des noms Compose et des ports publiés distincts. Le nom du dossier sert de nom de projet par défaut ; `-p` permet d’en choisir un explicitement.

## Développement quotidien

```powershell
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

Le code local est monté dans le conteneur : enregistrer puis actualiser manuellement le navigateur suffit pour HTML, CSS et JS. Gunicorn recharge les modules Python modifiés après un court délai. Le débogueur Flask reste désactivé.

- Après modification de `requirements*.txt` ou du Dockerfile : relancer avec `--build`.
- Après modification de Compose ou de ses variables d’environnement : réappliquer `up -d` avec les deux fichiers.
- Après modification d’une option applicative de `.env` : redémarrer `app`.
- Pour changer de moteur, arrêter les services avec l’ancien profil avant de modifier `DB_DRIVER` et `COMPOSE_PROFILES`, puis relancer. Ne pas supprimer les volumes.

En production, utiliser uniquement `compose.yaml` : le code provient de l’image construite.

## TMDB

Renseigner `TMDB_API_JETON` ou `TMDB_API_KEY` dans `.env`, puis redémarrer `app`. L’URL et la langue sont configurables avec `TMDB_API_URL` et `TMDB_LANGUAGE`. Aucun identifiant TMDB n’est inclus dans les fichiers publics.

Les recherches TMDB sont déclenchées depuis le listing des films. L’absence de clé n’empêche pas le CRUD local.

## Générer le catalogue statique — V1.1.0

Le générateur autonome réutilise les pilotes SQL et Jinja, sans démarrer Flask.
Préparer `.env` depuis `.env.example` et démarrer le moteur choisi comme indiqué
plus haut. Puis lancer, depuis la racine du projet :

```powershell
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps -T app python generer_catalogue.py
```

Pour une installation sans image applicative construite, exécuter d’abord
`docker compose build app`. La base choisie doit déjà être disponible ;
`--no-deps` évite de démarrer d’autres services implicitement.

Ouvrir ensuite `dist/index.html` dans le navigateur : le catalogue contient
uniquement du HTML, du CSS et des images locales. Flask et les bases peuvent
être arrêtés pour le consulter. Aucun appel JavaScript ou API n’est nécessaire.

```text
dist/
├── index.html
└── assets/
    ├── catalogue.css
    └── images/
        ├── sans-affiche.svg
        └── film-<id>.<extension>  (si une affiche locale est fournie)
```

**`dist/` est réservé au générateur : son contenu précédent est remplacé.**
La lecture SQL, la préparation des images et le rendu sont terminés avant ce
remplacement. Une erreur pendant la copie finale peut cependant laisser un
résultat incomplet : ne pas publier après un échec (code de sortie 1).
Une interruption brutale peut laisser `dist/.generation-en-cours` ; supprimer
ce dossier vide uniquement après avoir vérifié qu’aucune génération ne tourne.

Les requêtes `mysql/select_catalogue.sql` et `postgresql/select_catalogue.sql`
retournent actuellement `NULL AS chemin_affiche` : tous les films utilisent
l’image générique. Les stagiaires pourront remplacer cette expression par leur
future colonne de chemin, relatif à `static/images/affiches/` (ex. `film-42.jpg`).
Le générateur accepte JPEG, PNG et WebP locaux et refuse les chemins sortants.
Il vérifie la signature élémentaire du format, mais ne décode ni ne nettoie les
métadonnées des images : l’exercice de préparation des affiches devra en tenir
compte. Il ne télécharge aucune affiche et n’écrit aucune donnée SQL.

Depuis l’administration, le bouton **Générer mon site** produit le même export.
Il appelle `/GenererSite` en POST avec le jeton CSRF de la session. Le contrôleur
privé appelle directement `generer_catalogue()` ; le routeur renvoie le nombre
de films au JavaScript sous forme de JSON. Le bouton reste désactivé pendant
la requête. Le verrou du générateur protège également les appels concurrents
provenant du terminal ou d’autres sessions.

En cas de succès, ouvrir ou recharger manuellement `dist/index.html`. En cas
d’échec, consulter `logs/app.log` : les détails techniques restent dans le
journal, tandis que l’interface affiche un message public. Ne pas publier un
export après un échec. Le terminal conserve son message d’erreur et son code
de sortie non nul. L’export reste synchrone : un très gros catalogue peut
atteindre le délai maximal de Gunicorn.

Pour une recette rapide : générer une base sans film, puis ajouter, modifier
et supprimer un film en régénérant après chaque opération. Vérifier le nombre
annoncé et le contenu de `dist/index.html`. Dans les outils réseau du navigateur,
une requête sans jeton CSRF valide doit être rejetée ; une session non authentifiée
ne doit pas pouvoir générer de catalogue.

La publication GitHub Pages et son automatisation restent hors de cette étape.

## Journaux et diagnostic

Le journal applicatif est **dans le volume Docker**, à `/app/logs/app.log`. Il ne correspond pas au fichier `logs/app.log` visible sur le poste.

```powershell
docker compose exec app tail -n 50 /app/logs/app.log
docker compose exec app tail -f /app/logs/app.log
docker compose logs --tail=50 app caddy
```

`Ctrl+C` arrête le suivi, pas l’application. Le fichier est ouvert dès l’initialisation pour vérifier les permissions. Une trace INFO « Configuration de l’application initialisée. » confirme le démarrage ; elle est filtrée si LOG_LEVEL est supérieur à INFO. La rotation dépend de `LOG_MAX_BYTES` et `LOG_BACKUP_COUNT`.

Les erreurs avant le lancement de Python, notamment une configuration Compose manquante, apparaissent dans le terminal Docker, pas dans le journal Flask. Une modification de `.env` nécessite sa relecture au démarrage de l’application.

## Tests automatisés

Les tests unitaires simulent les accès SQL et les appels externes. Ils ne modifient pas les bases réelles et ne remplacent pas la recette manuelle des deux moteurs.

```powershell
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps -T app python -B -m pytest tests -v -ra -p no:cacheprovider --basetemp=/tmp/pytest --db-driver=mysql 2>&1 | Out-File tests_mysql.txt -Encoding utf8
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps -T app python -B -m pytest tests -v -ra -p no:cacheprovider --basetemp=/tmp/pytest --db-driver=postgresql 2>&1 | Out-File tests_postgresql.txt -Encoding utf8
```

Dernière vérification : voir [le bilan des tests](docs/verification-publication.txt). Les rapports détaillés sont locaux et exclus de Git. Le dossier contient également `tests/test_tmdb_ui.cjs`, une suite complémentaire utilisant le lanceur de tests Node (`node --test tests/test_tmdb_ui.cjs`), non incluse dans pytest et ne validant pas le rendu réel du navigateur.

## Repères dans le code

| Dossier ou fichier | Rôle |
|---|---|
| `Framework/` | Routage, configuration, bases et erreurs |
| `Controllers/public/` | Accueil, initialisation, connexion et déconnexion |
| `Controllers/private/` | Contrôleurs métier soumis à authentification |
| `API/` | Intégrations d’API externes |
| `mysql/`, `postgresql/` | Requêtes SQL par moteur |
| `templates/`, `static/` | Vues Jinja, JavaScript, CSS et images |
| `database/*.example.sql` | Schémas initiaux anonymes |
| `docker_app.py` | Adaptation WSGI derrière Caddy |
| `tests/` | Tests automatisés |

Un contrôleur expose `execute()` et peut déclarer `METHODES_HTTP` et `FORMAT_REPONSE`. Il transmet des résultats et un formulaire au routeur. Un simple formulaire, tel que `FilmForm`, n’est pas une route exécutable.

## Préparer un VPS

**Option facultative, non encore validée par une recette en production.** Cette procédure conserve le déploiement dynamique de l’application Flask avec Gunicorn et Caddy ; elle est distincte de la recette Docker locale validée.

Créer le premier compte avant d’exposer le site : conserver l’écoute locale, choisir `APP_ENV=production`, ouvrir temporairement l’initialisation et utiliser si besoin un tunnel SSH. La procédure détaillée se trouve dans [docs/docker.txt](docs/docker.txt).

Après création du compte :

```ini
APP_ENV=production
INITIALISATION_AUTORISEE=false
SITE_ADDRESS=app.votre-domaine.fr
WEB_BIND=0.0.0.0
COOKIE_SECURE=true
```

Le DNS doit pointer vers le VPS et les ports TCP 80/443 doivent être disponibles. Caddy gère HTTPS et conserve les certificats dans un volume. Gunicorn n’a pas de port public.

```powershell
docker compose -f compose.yaml up -d --build
```

La création des comptes exige 15 à 128 caractères en production, contre 4 à 128 pour le TP. Les anciens mots de passe ne sont pas modifiés automatiquement. Le champ CSRF de connexion reste volontairement visible à des fins pédagogiques.

## Données et anciennes installations

Les volumes sont propres à chaque projet. Ne pas exécuter `down -v` ou `docker volume prune` sur une installation à conserver. Sauvegarder les bases avant toute migration.

`compose.legacy-volumes.yaml` est réservé à l’installation historique utilisant des noms de volumes fixes. **Ne pas l’utiliser pour une nouvelle installation.** Voir la procédure de transition dans [docs/docker.txt](docs/docker.txt).

Les modifications des dumps ne migrent pas les bases déjà créées. La conversion MySQL vers `utf8mb4` et l’ajout de l’unicité des e-mails sur une ancienne base doivent être préparés séparément.

## Publication

Le `.env`, ses copies, les clés privées, les journaux, les rapports locaux et les dumps contenant des données sont exclus. Seuls `.env.example` et les dumps `.example.sql` sont destinés à être publiés. Ne jamais mettre de vrais secrets dans ces modèles.

Le code est déjà publié dans un dépôt GitHub privé ; la release v1.0.0 reste à préparer. Voir [CHANGELOG.md](CHANGELOG.md) pour le contenu de cette version. Aucune licence de réutilisation n’a encore été choisie ; elle devra être définie par l’auteur avant diffusion.

## Évolutions prévues — V1.1.0

Le générateur autonome décrit ci-dessus est disponible sur la version de développement. Les évolutions suivantes restent **non implémentées** :

- Récupération d’affiches de films via une API externe, stockage local des images et enregistrement de leur chemin en base de données.
- Publication du catalogue sur GitHub Pages.
- Automatisation de la publication via GitHub Actions (CI/CD).

L’objectif est de permettre à chaque stagiaire de publier le résultat de son travail sans nécessiter d’hébergement applicatif payant.

## Perspectives pédagogiques — Second projet

Un futur projet pédagogique distinct pourra s’appuyer sur ce framework pour aborder :

- La création d’une API REST fournisseur de données.
- L’authentification par Bearer Token et le cycle de vie des jetons : génération, stockage sécurisé, expiration et révocation.
- La tokenisation de données et la gestion des CORS.
- Les tests et la documentation d’API avec Postman.
- La communication entre deux applications indépendantes sous Docker.

Ces perspectives sont **hors périmètre de la V1.0.0 et de la V1.1.0** et ne constituent pas des fonctionnalités déjà implémentées.


### Séparation entre noyau et fonctionnalités métier

Le dossier `Framework/` contient le noyau réutilisable. Les routes propres à
l'application restent hors de ce dossier. L'aperçu `/catalogue/<fichier>` est
ainsi défini dans `Controllers/private/ConsulterCatalogue.py`, au sein d'un
Blueprint Flask enregistré dans `app.py`. Le lancement local et Gunicorn
(via `docker_app.py`) passent tous deux par cet assemblage.

Le Blueprint conserve un contrôle explicite de session : le nom du dossier
`private` ne protège pas à lui seul une route Flask. Seuls les fichiers du
catalogue autorisés sont servis, avec vérification des chemins et sans cache.
Le lien « Voir le catalogue » réutilise l'onglet nommé `target_catalogue`.


### Migration des variables techniques Docker

Les variables internes sont désormais `APP_DOCKER`, `APP_PROFILES` et
`APP_WEB_BIND`. Compose les transmet automatiquement ; les paramètres utilisateur
`COMPOSE_PROFILES` et `WEB_BIND` du `.env` restent inchangés. Aucun alias des
anciens noms n'est conservé. Une installation personnalisée doit adapter les
variables qu'elle injecte directement dans le conteneur.

En développement, arrêter uniquement `app` avant de mettre à jour le code monté,
puis recréer ce service pour renouveler son environnement :

```powershell
docker compose -f compose.yaml -f compose.dev.yaml stop app
# Mettre à jour les fichiers, puis :
docker compose -f compose.yaml -f compose.dev.yaml up -d --no-deps --force-recreate app
```

En production, reconstruire également l'image avec `--build`. Un simple
`restart` ne renouvelle pas les variables d'environnement. Ne supprimer aucun
volume : cette migration ne change ni les bases ni leurs données.

Le nom interne du gestionnaire de journal devient `application_fichier`
(`LOG_HANDLER_NAME`). Le fichier reste `logs/app.log`, avec la même rotation.
