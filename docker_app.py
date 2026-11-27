"""Point d'entree WSGI reserve au deploiement derriere Caddy."""

import os

from flask import Response
from werkzeug.middleware.proxy_fix import ProxyFix
from app import app

# Un seul proxy de confiance precede Gunicorn, sans port public vers Flask.
# Caddy remplace les en-tetes transmis par le navigateur.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config["DEBUG"] = False
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "false").lower() == "true"

# En developpement, Jinja verifie les templates a chaque utilisation.
# Cela ne necessite pas d'activer le debogueur Flask.
if os.environ.get("CINEMA_DEV") == "1":
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.jinja_env.auto_reload = True

    @app.after_request
    def eviter_cache_developpement(response: Response) -> Response:
        """Evite de reutiliser un ancien HTML, CSS ou JS apres actualisation."""
        response.headers["Cache-Control"] = "no-store"
        return response
