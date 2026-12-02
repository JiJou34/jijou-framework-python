"""Centralise les réponses d'erreur et la journalisation de l'application."""

from Framework.Config import Config
from flask import Flask
from flask import Response

import logging
from importlib import import_module
from logging.handlers import RotatingFileHandler

from pathlib import Path

from flask import current_app, jsonify, render_template, request, g
from flask_wtf.csrf import CSRFError

from Framework.DatabaseError import DatabaseError
from Framework.ApiError import ApiError

from werkzeug.exceptions import HTTPException

def attend_json() -> bool:
    """Détermine le format attendu, en priorité depuis le contrat du contrôleur."""

    format_reponse = getattr(g, "format_reponse", None)

    if format_reponse is not None:
        return format_reponse == "json"

    # Reconnaît une demande explicite de JSON avant la résolution du contrôleur.
    if request.accept_mimetypes["application/json"] > request.accept_mimetypes["text/html"]:
        return True

    # Conserve la compatibilité avec les appels Ajax existants.
    return (
        request.args.get("bJSON") == "1"
        or request.form.get("bJSON") == "1"
    )

def reponse_erreur(message: str, statut: int) -> tuple[str | Response, int]:
    """Construit une réponse d'erreur publique en HTML ou en JSON."""

    if attend_json():
        return jsonify({"error_message": message}), statut

    return render_template(
        "route.html",
        template_page="error.html",
        results={"error_message": message},
        form=None,
    ), statut


def gerer_csrf(erreur: CSRFError) -> tuple[str | Response, int]:
    """Signale un formulaire expiré ou un jeton CSRF incorrect."""

    current_app.logger.warning(
        "Requête refusée : contrôle CSRF incorrect ; méthode=%s",
        request.method,
    )

    return reponse_erreur(
        "Le formulaire a expiré ou n'est plus valide. "
        "Rechargez la page puis réessayez.",
        400,
    )


def gerer_erreur_database(erreur: Exception) -> tuple[str | Response, int]:
    """Journalise une erreur de base de données et masque ses détails au client."""

    current_app.logger.error(
        "Erreur de base de données ; méthode=%s ; route=%s",
        request.method,
        request.url_rule,
        exc_info=(type(erreur), erreur, erreur.__traceback__),
    )

    return reponse_erreur(
        "L'opération n'a pas pu être effectuée. Veuillez réessayer plus tard.",
        500,
    )


def gerer_erreur_http(erreur: HTTPException) -> Response:
    """Préserve le statut et les en-têtes d'une erreur HTTP."""

    messages = {
        400: "La requête est incorrecte.",
        401: "Vous devez vous connecter pour accéder à cette ressource.",
        403: "Vous n'êtes pas autorisé à effectuer cette action.",
        404: "La page demandée est introuvable.",
        405: "Cette méthode n'est pas autorisée pour cette adresse.",
        413: "Les données envoyées sont trop volumineuses.",
        429: "Trop de demandes ont été envoyées. Réessayez plus tard.",
    }

    statut = erreur.code or 500
    message = messages.get(statut, "La demande n'a pas pu être traitée.")

    # Conserve les en-têtes HTTP utiles, notamment Allow pour une erreur 405.
    reponse = erreur.get_response()

    contenu = current_app.make_response(reponse_erreur(message, statut))

    reponse.set_data(contenu.get_data())
    reponse.content_type = contenu.content_type

    return reponse


def gerer_erreur_inattendue(erreur: Exception) -> tuple[str | Response, int]:
    """Journalise une exception imprévue et retourne une erreur générique."""

    current_app.logger.error(
        "Erreur inattendue ; méthode=%s ; route=%s",
        request.method,
        request.url_rule,
        exc_info=(type(erreur), erreur, erreur.__traceback__),
    )

    return reponse_erreur(
        "Une erreur interne est survenue. Veuillez réessayer plus tard.",
        500,
    )


def gerer_erreur_api(erreur: ApiError) -> tuple[str | Response, int]:
    """Traite toute ApiError sans dépendre d'un fournisseur particulier."""
    # Ne journalise ni l'exception d'origine, ni sa trace, ni ses identifiants.
    current_app.logger.warning(
        "Consultation API impossible ; code=%s", erreur.code
    )
    return reponse_erreur(erreur.message_public, erreur.statut)


def initialiser_gestion_erreurs(app: Flask, dossier_logs: str | Path | None=None, CONFIG_ENV: Config | dict[str, str] | None=None) -> None:
    """Configure la rotation des journaux et les réponses d'erreur Flask.

    Args:
        app: Application recevant les gestionnaires d'erreurs.
        dossier_logs: Dossier cible ; sinon, dossier logs sous la racine Flask.
        CONFIG_ENV: Paramètres du journal ; des valeurs de secours sont utilisées si absent.

    Raises:
        ValueError: Si le niveau ou les paramètres de rotation sont invalides.
        OSError: Si le dossier des journaux ne peut pas être créé.
    """

    if CONFIG_ENV is None:
        CONFIG_ENV = {
            "LOG_HANDLER_NAME": "application_fichier",
            "LOG_MAX_BYTES": "5242880",
            "LOG_BACKUP_COUNT": "5",
            "LOG_LEVEL": "INFO",
        }

    nom = CONFIG_ENV["LOG_HANDLER_NAME"].strip()
    taille = int(CONFIG_ENV["LOG_MAX_BYTES"])
    archives = int(CONFIG_ENV["LOG_BACKUP_COUNT"])
    niveau = CONFIG_ENV["LOG_LEVEL"].strip().upper()

    if not nom or taille <= 0 or archives <= 0:
        raise ValueError("Paramètres de rotation des journaux invalides.")

    if niveau not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ValueError("LOG_LEVEL est invalide.")

    dossier = (
        Path(dossier_logs)
        if dossier_logs is not None
        else Path(app.root_path) / "logs"
    )

    dossier.mkdir(parents=True, exist_ok=True)

    if not any(
        gestionnaire.get_name() == nom
        for gestionnaire in app.logger.handlers
    ):
        gestionnaire = RotatingFileHandler(
            dossier / "app.log",
            maxBytes=taille,
            backupCount=archives,
            encoding="utf-8",
            # Vérifier les permissions dès le démarrage, pas à la première erreur.
            delay=False,
        )

        gestionnaire.set_name(nom)
        gestionnaire.setLevel(niveau)

        gestionnaire.setFormatter(logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        ))

        app.logger.addHandler(gestionnaire)

    app.logger.setLevel(niveau)

    app.register_error_handler(ApiError, gerer_erreur_api)
    app.register_error_handler(CSRFError, gerer_csrf)
    app.register_error_handler(DatabaseError, gerer_erreur_database)
    app.register_error_handler(HTTPException, gerer_erreur_http)
    app.register_error_handler(Exception, gerer_erreur_inattendue)
    # Chaque pilote reste facultatif : seul le moteur utilisé doit être installé.
    for nom_module in ("mysql.connector", "psycopg"):
        try:
            module = import_module(nom_module)
        except ModuleNotFoundError as erreur:
            # Ignore uniquement l'absence du pilote, pas une dépendance cassée.
            if erreur.name not in {nom_module, nom_module.split(".")[0]}:
                raise
        else:
            app.register_error_handler(module.Error, gerer_erreur_database)

