"""Validation et enregistrement d'un nouveau film."""

from typing import Any
from Framework.Config import Config

from flask import logging, request

from flask import render_template

from Controllers.private.FilmForm import FilmForm

from Framework.DatabaseFactory import DatabaseFactory

class SaveFilm:
    """Gère l'ajout d'un film."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("POST",)

    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "json"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration utilisée par le contrôleur."""
        self.CONFIG_ENV = CONFIG_ENV
    
    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], FilmForm]:

        """Ajoute un film valide ; sinon, laisse le routeur exploiter les erreurs du formulaire."""
        form = FilmForm()
        resultats = []
        resultats.append({'id': 0})

        if form.validate_on_submit():
            database = DatabaseFactory.create(self.CONFIG_ENV)

            try:
                parametres_requete = (
                    form.titre_film.data,
                    form.date_film.data,
                    form.duree_film.data,
                )

                resultats = database.do_exec(
                    self.CONFIG_ENV["DB_DRIVER"] + "/insert_film.sql",
                    parametres_requete,
                )

            finally:
                database.close()

        else:
            pass
 
        return resultats, form

