"""Préparation de la page de connexion."""

from typing import Any
from Framework.Config import Config

class Login:

    """Transmet les données nécessaires à la page de connexion."""

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration utilisée par le contrôleur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, None]:
        """Transmet les arguments à la vue sans créer de formulaire Python."""
        return arguments, None
