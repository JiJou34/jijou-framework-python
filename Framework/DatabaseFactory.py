"""Sélection du pilote SQL à partir de la configuration."""

from Framework.Config import Config

from Framework.Database import Database

class DatabaseFactory:

    """Centralise le choix du pilote sans coupler les contrôleurs à un moteur."""

    @staticmethod
    def create(config: Config | dict[str, str]) -> Database:
        
        """Instancie le pilote demandé par DB_DRIVER.

        Raises:
            NotImplementedError: Si SQLite est demandé, car il n'est pas implémenté.
            ValueError: Si le nom du moteur n'est pas reconnu.
        """
        driver = config["DB_DRIVER"].strip().lower()

        match driver:

            case "mysql":
                from Framework.DatabaseMysql import DatabaseMysql
                return DatabaseMysql(config)

            case "postgresql":
                from Framework.DatabasePostgresql import DatabasePostgresql
                return DatabasePostgresql(config)

            case "sqlite":
                raise NotImplementedError("Le pilote SQLite n'est pas encore disponible.")

            case _:
                raise ValueError(
                    f"SGBD non supporté : {driver}"
                )
