"""Fixtures partagées : configurations factices et interdiction des connexions SQL réelles."""

from collections.abc import Iterator
from collections.abc import Callable
from types import ModuleType
import sys
from pathlib import Path
from unittest.mock import Mock
import pytest
from flask import Flask

# Rend les modules du projet accessibles depuis le dossier des tests.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

@pytest.fixture(autouse=True)
def interdire_bases(monkeypatch: pytest.MonkeyPatch) -> None:
    """Interdit toute connexion SQL reelle, quel que soit le moteur choisi."""
    for cle in ("APP_DOCKER", "APP_PROFILES", "APP_WEB_BIND"):
        monkeypatch.delenv(cle, raising=False)
    from importlib import import_module
    for nom in ("mysql.connector", "psycopg"):
        try:
            module = import_module(nom)
        except ModuleNotFoundError:
            continue
        monkeypatch.setattr(module, "connect", Mock(
            side_effect=AssertionError("Connexion SQL reelle interdite dans les tests.")))

@pytest.fixture
def app() -> Flask:
    """Crée une application indépendante pour les formulaires et contrôleurs."""
    application = Flask(__name__)
    application.config.update(TESTING=True, SECRET_KEY="test-uniquement", WTF_CSRF_ENABLED=False, PASSWORD_MIN_LENGTH=4)
    return application

@pytest.fixture
def donnees_film() -> dict[str, str]:
    """Fournit des données valides et indépendantes pour chaque test."""
    return {"id_film": "53", "titre_film": "Un film", "date_film": "2024-02-29", "duree_film": "120"}


@pytest.fixture
def configuration(db_driver: str) -> dict[str, str]:
    """Fournit une configuration complète sans aucun secret réel."""
    return {
        "SESSION_SECRET": "cle-tests", "DEBUG": "False",
        "APP_ENV": "development", "INITIALISATION_AUTORISEE": "true",
        "ACCUEIL_PUBLIC": "index", "ACCUEIL_CONNECTE": "GestionFilm",
        "PAGE_LOGIN": "login", "DB_DRIVER": db_driver,
        "HOST": "localhost", "PORT": "3308", "DB_USER": "test",
        "PASSWORD": "factice", "DATABASE": "cinema_test",
        "LOG_HANDLER_NAME": "application_fichier", "LOG_MAX_BYTES": "5242880",
        "LOG_BACKUP_COUNT": "5", "LOG_LEVEL": "INFO",
    }


@pytest.fixture
def charger_routeur(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, configuration: dict[str, str]) -> Iterator[Callable[..., ModuleType]]:
    """Charge le noyau avec des configurations et journaux isolés."""
    import importlib
    import importlib.util
    config_module = importlib.import_module("Framework.Config")
    erreurs = importlib.import_module("Framework.GestionErreurs")
    original = erreurs.initialiser_gestion_erreurs
    applications = []
    modules = []

    def charger(valeurs: dict[str, str] | None=None, erreur: Exception | None=None) -> ModuleType:
        """Simule la lecture de configuration, sans toucher au vrai .env."""
        numero = len(modules)
        dossier = tmp_path / ("logs_" + str(numero))
        constructeur = Mock(return_value=dict(configuration if valeurs is None else valeurs))
        if erreur is not None:
            constructeur.side_effect = erreur
        monkeypatch.setattr(config_module, "Config", constructeur)

        def initialiser(app: Flask, dossier_logs: Path | None=None, CONFIG_ENV: dict[str, str] | None=None) -> None:
            applications.append(app)
            return original(app, dossier_logs=dossier, CONFIG_ENV=CONFIG_ENV)

        monkeypatch.setattr(erreurs, "initialiser_gestion_erreurs", initialiser)
        fichier = Path(__file__).resolve().parents[1] / "Framework" / "Route.py"
        # Le préfixe Framework préserve les imports relatifs du noyau.
        nom = "Framework.route_test_" + tmp_path.name + "_" + str(numero)
        spec = importlib.util.spec_from_file_location(nom, fichier)
        module = importlib.util.module_from_spec(spec)
        modules.append(module)
        monkeypatch.setitem(sys.modules, nom, module)
        spec.loader.exec_module(module)
        # Assembler aussi les routes métier comme au lancement réel, sans lire le .env.
        import runpy
        with monkeypatch.context() as contexte:
            contexte.setitem(sys.modules, "Framework.Route", module)
            runpy.run_path(str(fichier.parent.parent / "app.py"))
        module.app.config["TESTING"] = True
        module.dossier_logs_test = dossier
        module.lecture_config_test = constructeur
        return module

    yield charger

    # Ferme les fichiers même si un test ou une initialisation échoue.
    for application in applications:
        for gestionnaire in list(application.logger.handlers):
            if isinstance(gestionnaire, __import__("logging.handlers", fromlist=["RotatingFileHandler"]).RotatingFileHandler):
                application.logger.removeHandler(gestionnaire)
                gestionnaire.close()


@pytest.fixture
def routeur(charger_routeur: Callable[..., ModuleType]) -> ModuleType:
    """Fournit le vrai routeur avec CSRF désactivé pour les tests hors sécurité."""
    module = charger_routeur()
    module.app.config["WTF_CSRF_ENABLED"] = False
    return module


def pytest_addoption(parser: pytest.Parser) -> None:
    """Permet de choisir un pilote sans modifier le fichier .env."""
    parser.addoption("--db-driver", choices=("mysql", "postgresql"), default=None)

@pytest.fixture(scope="session")
def db_driver(pytestconfig: pytest.Config) -> str:
    """Lit uniquement DB_DRIVER ; les identifiants réels ne sont jamais utilisés."""
    import os
    valeur = pytestconfig.getoption("--db-driver") or os.environ.get("DB_DRIVER")
    if valeur is None:
        fichier = Path(__file__).resolve().parents[1] / ".env"
        for ligne in fichier.read_text(encoding="utf-8-sig").splitlines():
            cle, separateur, contenu = ligne.partition("=")
            if separateur and cle.strip() == "DB_DRIVER":
                valeur = contenu.strip()
                break
    valeur = (valeur or "").strip().lower()
    if valeur not in {"mysql", "postgresql"}:
        raise pytest.UsageError("DB_DRIVER doit être mysql ou postgresql.")
    return valeur

@pytest.fixture
def Error(db_driver: str) -> type[Exception]:
    """Fournit la classe d'exception du pilote sélectionné."""
    from importlib import import_module
    return import_module("mysql.connector" if db_driver == "mysql" else "psycopg").Error

