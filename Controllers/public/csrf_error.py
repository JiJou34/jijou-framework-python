"""Contrôleur de la page publique d'erreur CSRF."""

from typing import Any
from Framework.Config import Config

class Csrf_error:

    """Transmet les données à la vue d'erreur CSRF."""

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration utilisée par le contrôleur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, None]:
        """Transmet les arguments à la vue d'erreur."""
        return arguments, None
