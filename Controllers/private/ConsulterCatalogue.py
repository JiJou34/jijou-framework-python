"""Aperçu connecté du catalogue : routes métier séparées du noyau générique."""

from pathlib import Path

from flask import Blueprint, Response, abort, current_app, redirect, send_from_directory, session, url_for

RACINE_PROJET = Path(__file__).resolve().parents[2]

# Un Blueprint regroupe des routes ; app.py les rattache à l'application Flask.
catalogue = Blueprint("catalogue", __name__)


@catalogue.get("/catalogue/<path:fichier>")
def consulter_catalogue(fichier: str) -> Response:
    """Sert uniquement les fichiers publics générés, pour un aperçu connecté."""
    if "user_id" not in session:
        return redirect(url_for("route", page=current_app.config["PAGE_LOGIN"]))

    # Une liste limitée évite d'exposer un fichier ajouté par erreur dans dist.
    chemin = Path(fichier)
    autorise = fichier in {
        "index.html", "assets/catalogue.css", "assets/images/sans-affiche.svg"
    }
    if chemin.parent == Path("assets/images") and chemin.suffix.lower() in {
        ".jpg", ".jpeg", ".png", ".webp"
    }:
        autorise = True
    dossier = RACINE_PROJET / "dist"
    # Refuser aussi les liens symboliques qui sortiraient du répertoire prévu.
    if not autorise or dossier.resolve() != RACINE_PROJET.resolve() / "dist":
        abort(404)
    if not (dossier / fichier).resolve().is_relative_to(dossier.resolve()):
        abort(404)

    reponse = send_from_directory(dossier, fichier)
    # L'aperçu doit refléter la dernière génération, sans ancienne copie en cache.
    reponse.headers["Cache-Control"] = "no-store"
    return reponse
