"""Génère le catalogue public de JiJou Framework, sans démarrer Flask."""

from datetime import date
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from Framework.Config import Config
from Framework.DatabaseFactory import DatabaseFactory

RACINE_PROJET = Path(__file__).resolve().parent


def lire_films(config: Config) -> list[dict[str, Any]]:
    """Lit uniquement la sélection publique et ferme toujours la connexion."""
    driver = config["DB_DRIVER"].strip().lower()
    if driver not in {"mysql", "postgresql"}:
        raise ValueError("Le catalogue nécessite MySQL ou PostgreSQL.")
    database = DatabaseFactory.create(config)
    try:
        resultats = database.do_select(driver + "/select_catalogue.sql", ())
    finally:
        database.close()
    return resultats


def copier_affiche(film: dict[str, Any], destination: Path) -> str:
    """Copie une image locale autorisée, sinon conserve l'image générique.

    Le chemin attendu est relatif à static/images/affiches. Aucun téléchargement
    ni aucune écriture en base n'est effectué ici.
    """
    generique = "assets/images/sans-affiche.svg"
    chemin = film.get("chemin_affiche")
    if not chemin:
        return generique

    dossier = RACINE_PROJET / "static" / "images" / "affiches"
    source = dossier / str(chemin)
    extension = source.suffix.lower()
    # Chaque contrôle est séparé pour expliquer pourquoi une image est refusée.
    # resolve détecte aussi les liens symboliques qui sortiraient du dossier.
    chemin_autorise = True
    if dossier.resolve() != RACINE_PROJET.resolve() / "static" / "images" / "affiches":
        chemin_autorise = False
    elif Path(str(chemin)).is_absolute():
        chemin_autorise = False
    elif not source.resolve().is_relative_to(dossier.resolve()):
        chemin_autorise = False
    elif extension not in {".jpg", ".jpeg", ".png", ".webp"}:
        chemin_autorise = False
    elif not source.is_file():
        chemin_autorise = False

    if not chemin_autorise:
        print("Avertissement : une affiche absente ou interdite utilise l'image générique.", file=sys.stderr)
        return generique

    # Un fichier de configuration renommé en .jpg ne doit pas être exporté.
    with source.open("rb") as fichier:
        debut = fichier.read(12)
    reconnue = False
    if extension in {".jpg", ".jpeg"}:
        reconnue = debut.startswith(b"\xff\xd8\xff")
    elif extension == ".png":
        reconnue = debut.startswith(b"\x89PNG\r\n\x1a\n")
    elif extension == ".webp":
        reconnue = debut[:4] == b"RIFF" and debut[8:12] == b"WEBP"
    if not reconnue:
        print("Avertissement : une affiche non reconnue utilise l'image générique.", file=sys.stderr)
        return generique

    nom = f"film-{int(film['id_film'])}{extension}"
    shutil.copyfile(source, destination / nom)
    return "assets/images/" + nom


def generer_catalogue() -> int:
    """Écrit dist/ et retourne le nombre de films, pour la commande ou le bouton d’administration.

    dist/ est réservé aux fichiers générés : son ancien contenu est remplacé.
    Les erreurs remontent à l'appelant ; aucun message d'erreur n'entre dans le site.
    """
    # 1. Vérifier que la destination reste dans le projet.
    destination = RACINE_PROJET / "dist"
    if destination.is_symlink() or destination.resolve() != RACINE_PROJET.resolve() / "dist":
        raise ValueError("Le dossier dist ne doit pas être un lien vers un autre emplacement.")

    # 2. Lire les données publiques et libérer la connexion SQL.
    config = Config(RACINE_PROJET / ".env")
    resultats = lire_films(config)
    # 3. Réserver la génération pour éviter deux écritures simultanées.
    destination.mkdir(exist_ok=True)
    verrou = destination / ".generation-en-cours"
    # Deux demandes simultanées ne doivent pas mélanger leurs fichiers de sortie.
    verrou.mkdir()
    try:
        # 4. Préparer les ressources sans toucher au dernier catalogue.
        with TemporaryDirectory(prefix="jijou-catalogue-") as temporaire:
            preparation = Path(temporaire)
            images = preparation / "assets" / "images"
            images.mkdir(parents=True)
            ressources = RACINE_PROJET / "static" / "catalogue"
            shutil.copyfile(ressources / "catalogue.css", preparation / "assets" / "catalogue.css")
            shutil.copyfile(ressources / "sans-affiche.svg", images / "sans-affiche.svg")

            # 5. Préparer uniquement les informations qui seront rendues publiques.
            films = []
            for resultat in resultats:
                date_film = resultat.get("date_film")
                date_affichee = "Date non renseignée"
                if isinstance(date_film, date):
                    date_affichee = date_film.strftime("%d/%m/%Y")
                duree = resultat.get("duree_film")
                duree_affichee = "Durée non renseignée"
                if duree is not None:
                    duree_affichee = f"{int(duree)} min"
                # Cette liste explicite empêche de transmettre d'autres champs au template.
                films.append({
                    "titre": resultat.get("titre_film") or "Titre non renseigné",
                    "date": date_affichee,
                    "duree": duree_affichee,
                    "affiche": copier_affiche(resultat, images),
                })

            # 6. Produire le HTML avec échappement des textes issus de la base.
            environnement = Environment(
                loader=FileSystemLoader(RACINE_PROJET / "templates" / "catalogue"),
                autoescape=select_autoescape(["html"]),
                undefined=StrictUndefined,
            )
            template = environnement.get_template("index.html")
            html = template.render(films=films)
            (preparation / "index.html").write_text(html, encoding="utf-8")

            # 7. Remplacer le contenu de dist après une préparation réussie.
            # Ne toucher à l'ancien catalogue qu'après lecture, copie et rendu réussis.
            # Le point de montage dist reste en place ; on remplace son contenu.
            for ancien in destination.iterdir():
                # Le marqueur conserve le dossier dans les futurs clones.
                if ancien == verrou or ancien.name == ".gitkeep":
                    continue
                if ancien.is_symlink() or ancien.is_file():
                    ancien.unlink()
                elif ancien.is_dir():
                    shutil.rmtree(ancien)
            # Ne pas recopier les permissions du dossier temporaire sur le point
            # de montage Windows : Docker refuse de les modifier.
            for fichier in preparation.rglob("*"):
                cible = destination / fichier.relative_to(preparation)
                if fichier.is_dir():
                    cible.mkdir(exist_ok=True)
                else:
                    shutil.copyfile(fichier, cible)
    finally:
        # 8. Libérer la réservation, même si une erreur est survenue.
        verrou.rmdir()
    return len(resultats)


def main() -> int:
    """Traduit le résultat en message terminal et code de sortie pour Docker."""
    try:
        nombre = generer_catalogue()
    except Exception as erreur:
        # Ne pas afficher de requête, d'identifiant SQL ou de contenu de configuration.
        print(f"Échec de la génération ({type(erreur).__name__}). Vérifie la configuration, "
              "la base, les ressources et les permissions. Ne publie pas dist/.", file=sys.stderr)
        return 1
    print(f"Catalogue généré : {nombre} film(s), dans dist/index.html.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
