"""Obtient les détails du film TMDB choisi dans la modale."""

from typing import Any
from Framework.Config import Config

from flask_wtf import FlaskForm
from wtforms import IntegerField
from wtforms.validators import InputRequired, NumberRange
from .TmdbClient import TmdbClient


class DetailTmdbForm(FlaskForm):
    """Valide l'identifiant TMDB indépendamment de l'identifiant local."""

    id_tmdb = IntegerField(validators=[
        InputRequired(message="L'identifiant TMDB est obligatoire."),
        NumberRange(min=1, max=2147483647, message="L'identifiant TMDB est invalide."),
    ])


class DetailTmdb:
    """Expose les détails TMDB à travers le routeur privé."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("POST",)
    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "json"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration transmise par le routeur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None=None) -> tuple[dict[str, Any], DetailTmdbForm]:
        """Retourne la fiche sélectionnée, sans écrire dans la base locale."""
        form = DetailTmdbForm()
        if not form.validate_on_submit():
            return {}, form
        return {"film": TmdbClient(self.CONFIG_ENV).obtenir_details(form.id_tmdb.data)}, form
