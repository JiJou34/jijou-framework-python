"""Déclenche la génération du site depuis l’administration."""

from typing import Any

from Framework.Config import Config
from generer_catalogue import generer_catalogue


class GenererSite:
    """Réutilise le générateur autonome dans le circuit JSON du framework."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("POST",)
    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "json"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[dict[str, int], None]:
        """Retourne le nombre de films exportés après une génération réussie."""
        # Le routeur vérifie la session et le CSRF avant cet appel.
        # Toute exception remonte au gestionnaire central, qui la journalise
        # et renvoie un message public sans exposer ses détails techniques.
        nombre = generer_catalogue()
        return {"nb_films": nombre}, None
