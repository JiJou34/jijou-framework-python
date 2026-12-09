"""Fermeture de la session utilisateur."""

from typing import Any
from Framework.Config import Config

from flask import session

class Logout:

    """Supprime les données de session avant la redirection du routeur."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("POST",)
    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "html"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration utilisée par le contrôleur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, None]:
        """Vide la session et transmet les arguments au routeur."""
        session.clear()

        return arguments, None
