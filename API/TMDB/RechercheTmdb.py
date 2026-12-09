"""Recherche les correspondances TMDB à partir d'un film de la base locale."""

from typing import Any
from Framework.Config import Config

from flask import abort
from flask_wtf import FlaskForm
from wtforms import IntegerField
from wtforms.validators import InputRequired, NumberRange
from Framework.DatabaseFactory import DatabaseFactory
from .TmdbClient import TmdbClient


class RechercheTmdbForm(FlaskForm):
    """Valide l'identifiant local et la pagination de recherche."""

    id_film = IntegerField(validators=[
        InputRequired(message="L'identifiant du film est obligatoire."),
        NumberRange(min=1, message="L'identifiant du film doit être positif."),
    ])
    page_tmdb = IntegerField(default=1, validators=[
        NumberRange(min=1, max=500, message="La page doit être comprise entre 1 et 500."),
    ])


class RechercheTmdb:
    """Expose la recherche TMDB à travers le routeur privé."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("POST",)
    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "json"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration transmise par le routeur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None=None) -> tuple[dict[str, Any], RechercheTmdbForm]:
        """Lit le titre local puis recherche les correspondances sans modifier la base."""
        form = RechercheTmdbForm()
        if not form.validate_on_submit():
            return {}, form

        # Ne fait confiance qu'au titre lu en base, pas à un titre envoyé par le navigateur.
        database = DatabaseFactory.create(self.CONFIG_ENV)
        try:
            driver = self.CONFIG_ENV["DB_DRIVER"].strip().lower()
            films = database.do_select(
                driver + "/select_film_tmdb.sql", (form.id_film.data,)
            )
        finally:
            database.close()

        if not films:
            abort(404)
        film = films[0]
        resultats = TmdbClient(self.CONFIG_ENV).rechercher_film(
            film["titre_film"], form.page_tmdb.data
        )
        # L'année locale aide au choix, sans exclure les résultats si la date est approximative.
        date = film.get("date_film")
        resultats["film_local"] = {
            "id_film": film["id_film"],
            "titre": film["titre_film"],
            "annee": str(date)[:4] if date else "",
        }
        return resultats, form
