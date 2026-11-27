"""Point d'entrée du serveur Flask pour une exécution locale."""

from Framework.Route import app

if __name__ == "__main__":
    # L'écoute sur toutes les interfaces permet l'accès via un port publié par Docker.
    app.run(host="0.0.0.0", debug=app.config["DEBUG"])
