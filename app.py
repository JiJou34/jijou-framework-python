"""Point d'entrée du serveur Flask pour une exécution locale."""

from Framework.Route import app, CONFIG_ENV
from Controllers.private.ConsulterCatalogue import catalogue

# Le point d'entrée assemble le noyau et les routes propres à cette application.
# Cet enregistrement s'exécute aussi quand Gunicorn importe app via docker_app.
app.config["PAGE_LOGIN"] = CONFIG_ENV.get("PAGE_LOGIN", "login")
app.register_blueprint(catalogue)

if __name__ == "__main__":
    # L'écoute sur toutes les interfaces permet l'accès via un port publié par Docker.
    app.run(host="0.0.0.0", debug=app.config["DEBUG"])
