"""Contrat commun des accès SQL et de l'insertion initiale protégée."""

from typing import Any
from Framework.Config import Config

from abc import ABC, abstractmethod
from pathlib import Path


class Database(ABC):
    """Définit les opérations que chaque pilote doit fournir.

    Le constructeur ouvre la connexion. Le code appelant doit ensuite garantir
    sa fermeture, généralement dans un bloc finally.
    """
    def __init__(self, config_env: Config | dict[str, str]) -> None:
        """Mémorise la configuration et initialise la connexion."""
        self.config = config_env
        self.db = self.connect()

    @abstractmethod
    def connect(self) -> Any:
        """Ouvre la connexion native propre au pilote."""
        pass

    @abstractmethod
    def do_select(self, spathSQL: str | Path, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        """Lit les lignes d'une requête SELECT paramétrée.

        Args:
            spathSQL: Chemin absolu ou relatif à la racine du projet.
            params: Valeurs associées aux marqueurs SQL, séparées de la requête.

        Returns:
            Les lignes sous forme de dictionnaires.
        """
        pass

    @abstractmethod
    def do_exec(self, spathSQL: str | Path, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        """Exécute une écriture et valide la transaction.

        Args:
            spathSQL: Chemin absolu ou relatif à la racine du projet.
            params: Valeurs associées aux marqueurs SQL, séparées de la requête.

        Returns:
            Une liste contenant l'identifiant créé (id) ou le nombre de lignes (nb).

        Raises:
            DatabaseError: Si l'écriture échoue ; la transaction est annulée.
        """
        pass


    @abstractmethod
    def do_insert_si_vide(
        self, spath_verification: str | Path, spath_insertion: str | Path, params: tuple[Any, ...]
    ) -> bool:
        """Insère une première ligne après vérification sous verrou.

        Cette opération possède sa transaction : utiliser une connexion dédiée,
        sans écritures antérieures à conserver. Les créations initiales doivent
        toutes passer par cette méthode pour partager le même verrou.

        Args:
            spath_verification: SELECT retournant une ligne si la table est occupée.
            spath_insertion: INSERT recevant les paramètres.
            params: Valeurs à insérer, sans mot de passe en clair.

        Returns:
            True si la ligne a été créée, False si une ligne existait déjà.

        Raises:
            DatabaseError: Si le verrou ou l'écriture SQL échoue.
        """
        pass

    @abstractmethod
    def close(self) -> None:
        """Ferme la connexion à la base de données."""
        pass


