"""Authentification par comparaison avec un mot de passe haché."""

from typing import Any
from Framework.Config import Config

import logging

from flask import request, session

from Framework.DatabaseFactory import DatabaseFactory

from werkzeug.security import check_password_hash

class Connection:
    """Ouvre une session si le mot de passe correspond au hachage enregistré."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("POST",)

    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "html"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration utilisée par le contrôleur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[dict[str, Any], None]:
        """Compare le mot de passe au hachage et ouvre la session en cas de succès."""
        # Supprime l'ancienne identité, y compris si la nouvelle tentative échoue.
        # Le jeton CSRF du POST a déjà été contrôlé par le routeur.
        session.clear()
        email_utilisateur = request.form["email_utilisateur"]
        mdp_utilisateur = request.form["mdp_utilisateur"]

        database = DatabaseFactory.create(self.CONFIG_ENV)

        try:
            resultats = database.do_select(
                self.CONFIG_ENV["DB_DRIVER"] + "/select_utilisateur.sql",
                (email_utilisateur,),
            )
        finally:
            database.close()

        if resultats:
            utilisateur = resultats[0]

            if check_password_hash(utilisateur['mdp_utilisateur'], mdp_utilisateur):
                session['user_id'] = utilisateur['id_utilisateur']

                session['pseudo_utilisateur'] = utilisateur['pseudo_utilisateur']

        return {}, None
