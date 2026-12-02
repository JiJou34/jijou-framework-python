"""Application Flask et routage dynamique des contrôleurs publics et privés.

Le routeur applique l'authentification, les méthodes autorisées et le format
de réponse déclaré par chaque contrôleur. La configuration et les journaux
sont initialisés au chargement du module.
"""

__author__ = "Jean-Jacques"
__copyright__ = "Copyright (c) 2026 Jean-Jacques"
__version__ = "1.0.0"

import os

from pathlib import Path

import logging
import sys

from flask import Flask, jsonify, render_template, request, session, redirect, url_for, Response, abort, g
from flask_wtf.csrf import CSRFError, CSRFProtect

logging.basicConfig(level=logging.ERROR)

from .Config import Config

import importlib.util
import importlib

from .GestionErreurs import (
    initialiser_gestion_erreurs,
    attend_json,
    reponse_erreur,
)

from werkzeug.exceptions import MethodNotAllowed

RACINE_PROJET = Path(__file__).resolve().parent.parent

env_path = RACINE_PROJET / ".env"

app = Flask(
    __name__,
    template_folder=str(RACINE_PROJET / "templates"),
    static_folder=str(RACINE_PROJET / "static"),
)

error_message = ""
CONFIG_ENV = {}
app.config["DEBUG"] = False

try:
    CONFIG_ENV = Config(env_path)

    cle_secrete = CONFIG_ENV["SESSION_SECRET"]
    if not cle_secrete.strip():
        raise ValueError("SESSION_SECRET est vide.")

    debug_texte = CONFIG_ENV["DEBUG"].strip().lower()
    if debug_texte not in {"true", "false"}:
        raise ValueError("DEBUG doit valoir True ou False.")

    initialiser_gestion_erreurs(
        app,
        dossier_logs=RACINE_PROJET / "logs",
        CONFIG_ENV=CONFIG_ENV,
    )

    app.config["APP_NAME"] = CONFIG_ENV.get("APP_NAME", "Application")
    app.secret_key = cle_secrete
    app.config["DEBUG"] = debug_texte == "true"
    # Le minimum réduit reste réservé aux exercices locaux.
    app.config["PASSWORD_MIN_LENGTH"] = 4 if CONFIG_ENV.get("APP_ENV", "production") == "development" else 15

    # Une vraie trace confirme le démarrage et rend le journal consultable.
    app.logger.info("Configuration de l’application initialisée.")

except Exception:
    error_message = (
        "Le service est indisponible en raison d'une erreur de configuration."
    )

    app.config["DEBUG"] = False
    app.secret_key = None
    CONFIG_ENV = {}

    try:
        initialiser_gestion_erreurs(
            app,
            dossier_logs=RACINE_PROJET / "logs",
        )
    except Exception:
        app.logger.exception("Impossible d'initialiser le journal de secours.")

        raise

    app.logger.exception("Impossible de charger la configuration.")


@app.before_request
def verifier_configuration() -> tuple[str | Response, int] | None:
    """Bloque les requêtes lorsque la configuration est indisponible."""

    # Une configuration invalide doit être signalée avant tout traitement, y compris CSRF.
    if error_message:
        return reponse_erreur(error_message, 503)

csrf = CSRFProtect(app)

@app.route("/", methods=["GET", "POST"])

@app.route("/<string:page>", methods=["GET", "POST"])

def route(page: str | None=None) -> str | Response | tuple[str | Response, int]:
    """Exécute le contrôleur demandé et construit sa réponse HTTP.

    Args:
        page: Nom issu de l'URL ; les paramètres de requête puis l'accueil servent de repli.

    Returns:
        Une page HTML, une réponse JSON, une redirection ou une erreur publique.
    """
    maRoute = (
        page
        or request.form.get("page")
        or request.args.get("page")
        or CONFIG_ENV["ACCUEIL_PUBLIC"]
    )

    # Un nom simple empêche de construire un chemin d'import arbitraire.
    if not maRoute.isidentifier() or maRoute.startswith("_"):
        abort(404)

    prive = False
    spec = importlib.util.find_spec(f"Controllers.public.{maRoute}")

    if spec is None:
        prive = True
        spec = importlib.util.find_spec(f"Controllers.private.{maRoute}")

        if spec is None:
            abort(404)

    params_get_post = request.args.to_dict() | request.form.to_dict()

    if spec is not None:
        nom_module = spec.name
        module = importlib.import_module(nom_module)
        # La casse doit être conservée pour retrouver les classes telles que GestionElement.
        nom_classe = maRoute[:1].upper() + maRoute[1:]
        CLASSE = getattr(module, nom_classe, None)
        # Un module utilitaire ou un formulaire n'est pas un contrôleur exécutable.
        if not isinstance(CLASSE, type) or not callable(getattr(CLASSE, "execute", None)):
            abort(404)

        if prive and "user_id" not in session:
            if attend_json():
                return reponse_erreur("Votre session a expiré ou vous devez vous connecter.", 401)
            return redirect(url_for("route", page=CONFIG_ENV["PAGE_LOGIN"]))

        g.format_reponse = getattr(CLASSE, "FORMAT_REPONSE", None)
        
        methodes = getattr(CLASSE, "METHODES_HTTP", ("GET", "POST"))

        if request.method not in methodes:
            raise MethodNotAllowed(valid_methods=methodes)
            
        oMain = CLASSE(CONFIG_ENV)

        (results, form) = oMain.execute(params_get_post)

        if isinstance(results, dict) and "error_message" in results:
            return reponse_erreur(results["error_message"], 500)
        
        if attend_json():
            if form is not None and form.errors:
                return jsonify({"errors": form.errors}), 400

            return jsonify(results)

        if isinstance(results, dict) and results.get("redirect_page"):
            destination = url_for("route", page=results["redirect_page"])

            # Le statut 303 évite de renvoyer le formulaire lors d'une actualisation.
            return redirect(destination, code=303)

        if maRoute == "connection":
            if 'user_id' in session:
                return redirect(url_for('route', page=CONFIG_ENV["ACCUEIL_CONNECTE"]))
            else:
                return redirect(url_for('route', page=CONFIG_ENV["PAGE_LOGIN"]))

        if maRoute == "logout":
            return redirect(url_for('route', page=CONFIG_ENV["ACCUEIL_PUBLIC"]), code=303)

    return render_template(
        "route.html",
        template_page=f"{maRoute}.html",
        results=results,
        form=form,
    )
