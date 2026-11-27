"""Lecture du fichier .env utilisé par les contrôleurs et les pilotes SQL."""

from pathlib import Path
import os

class Config:
    """Charge les valeurs du .env et les expose par accès entre crochets.

    Les valeurs restent des chaînes : leur conversion appartient au code qui
    les utilise. Les guillemets éventuels sont conservés.
    """

    def __init__(self, env_path: Path) -> None:
        """Charge le fichier sans interpréter les valeurs.

        Raises:
            OSError: Si le fichier de configuration ne peut pas être lu.
        """

        self.CONFIG_ENV = {}

        content = Path(env_path).read_text(encoding="utf-8-sig")

        for line in content.splitlines():
            # Les commentaires du fichier ne doivent pas devenir des clés de configuration.
            if not line.strip() or line.lstrip().startswith("#"):
                continue


            key, separator, value = line.partition("=")

            self.CONFIG_ENV[key.strip()] = value.strip()

        environnement = self.CONFIG_ENV.setdefault("APP_ENV", "production").strip().lower()
        if environnement not in {"development", "production"}:
            raise ValueError("APP_ENV doit valoir development ou production.")
        self.CONFIG_ENV["APP_ENV"] = environnement
        initialisation = self.CONFIG_ENV.setdefault("INITIALISATION_AUTORISEE", "false").strip().lower()
        if initialisation not in {"true", "false"}:
            raise ValueError("INITIALISATION_AUTORISEE doit valoir true ou false.")
        self.CONFIG_ENV["INITIALISATION_AUTORISEE"] = initialisation

        # Docker utilise les noms DNS des services et leurs ports internes.
        # Les valeurs locales restent intactes pour les executions hors Docker.
        if os.environ.get("CINEMA_DOCKER") == "1":
            driver = self.CONFIG_ENV.get("DB_DRIVER", "").strip().lower()
            adresses = {"mysql": ("mysql", "3306"), "postgresql": ("postgres", "5432")}
            if driver not in adresses:
                raise ValueError("DB_DRIVER doit valoir mysql ou postgresql dans Docker.")
            profils = os.environ.get("CINEMA_PROFILES", self.CONFIG_ENV.get("COMPOSE_PROFILES", ""))
            if {profil.strip() for profil in profils.split(",") if profil.strip()} != {driver}:
                raise ValueError("COMPOSE_PROFILES doit correspondre exactement à DB_DRIVER.")
            adresse = os.environ.get("CINEMA_WEB_BIND", self.CONFIG_ENV.get("WEB_BIND", "127.0.0.1"))
            if adresse not in {"127.0.0.1", "::1"}:
                if initialisation == "true":
                    raise ValueError("Créer le premier compte sur une écoute locale avant d'exposer le site.")
                if environnement != "production":
                    raise ValueError("Une écoute publique Docker exige APP_ENV=production.")
            self.CONFIG_ENV["HOST"], self.CONFIG_ENV["PORT"] = adresses[driver]
            self.CONFIG_ENV["DEBUG"] = "False"

    def __getitem__(self, key: str) -> str:
        """Retourne la valeur associée à une clé.

        Raises:
            KeyError: Si la clé n'existe pas dans le fichier chargé.
        """

        return self.CONFIG_ENV[key]
    def get(self, key: str, default: str | None = None) -> str | None:
        """Retourne une option ou sa valeur par défaut lorsqu'elle est absente."""
        return self.CONFIG_ENV.get(key, default)
