"""Validation de l'identifiant et suppression d'un film."""

from typing import Any
from Framework.Config import Config

from flask import request

from Framework.DatabaseFactory import DatabaseFactory

from Controllers.private.FilmForm import SupprFilmForm

class SupprFilm:
    """Supprime un film après validation de son identifiant."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("POST",)

    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "json"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration utilisée par le contrôleur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], SupprFilmForm]:
        """Supprime un film uniquement lorsque le formulaire est valide."""

        form = SupprFilmForm()

        resultats = []

        if form.validate_on_submit():
            database = DatabaseFactory.create(self.CONFIG_ENV)
            try:
                parametres_requete = (
                    form.id_film.data,
                )

                resultats = database.do_exec(
                    self.CONFIG_ENV["DB_DRIVER"] + "/delete_film.sql",
                    parametres_requete
                )

            finally:
                database.close()

 
        else:
            pass

        return resultats, form

