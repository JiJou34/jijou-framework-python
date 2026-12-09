"""Validation et modification d'un film existant."""

from typing import Any
from Framework.Config import Config

from flask import request

from Framework.DatabaseFactory import DatabaseFactory

from Controllers.private.FilmForm import UpdateFilmForm

class UpdateFilm:
    """Modifie un film seulement après validation du formulaire."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("POST",)

    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "json"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration utilisée par le contrôleur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], UpdateFilmForm]:
        """Modifie un film valide ; sinon, laisse le routeur exploiter les erreurs du formulaire."""
        form = UpdateFilmForm()
        resultats = []

        if form.validate_on_submit() and request.method == 'POST':
            database = DatabaseFactory.create(self.CONFIG_ENV)

            try:
                parametres_requete = (
                    form.titre_film.data,
                    form.date_film.data,
                    form.duree_film.data,
                    form.id_film.data,
                )

                resultats = database.do_exec(
                    self.CONFIG_ENV["DB_DRIVER"] + "/update_film.sql",
                    parametres_requete,
                )

            finally:
                database.close()

        else:
            pass

        return resultats, form
        

