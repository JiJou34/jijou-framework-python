"""Lecture des films pour le tableau Ajax."""

from typing import Any
from Framework.Config import Config

from Framework.DatabaseFactory import DatabaseFactory

class ListeFilm:
    """Retourne les films au routeur pour produire une réponse JSON."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("POST",)

    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "json"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration utilisée par le contrôleur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], None]:
        """Lit les films et ferme la connexion, même si la requête échoue."""
        database = DatabaseFactory.create(self.CONFIG_ENV)

        try:
            resultats = database.do_select(
                self.CONFIG_ENV["DB_DRIVER"] + "/select_films.sql",
                ()
            )

        finally:
            database.close()

        return resultats, None

