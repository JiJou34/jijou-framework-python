"""Préparation de la page HTML de gestion des films."""

from typing import Any
from Framework.Config import Config

from Controllers.private.FilmForm import FilmForm

class GestionFilm:
    """Affiche la page de gestion des films."""

    METHODES_HTTP = ("GET",)

    FORMAT_REPONSE = "html"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration utilisée par le contrôleur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], FilmForm]:
        """Fournit un formulaire vierge à la page de gestion des films."""
        form = FilmForm()
        return [], form

