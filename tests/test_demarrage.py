"""Vérifie le démarrage du noyau et le point d'entrée sans lancer de serveur."""

from typing import Any
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock
import runpy
import sys
import pytest

@pytest.mark.parametrize("valeur,attendu", [("True", True), ("False", False), (" true ", True)])
def test_debug_et_lecture_unique(charger_routeur: Callable[..., ModuleType], configuration: dict[str, str], valeur: Any, attendu: Any) -> None:
    """Charge la configuration une seule fois et convertit correctement DEBUG."""
    configuration["DEBUG"] = valeur
    module = charger_routeur(configuration)
    assert not module.error_message
    assert module.app.debug is attendu
    module.lecture_config_test.assert_called_once()
    racine = Path(__file__).resolve().parents[1]
    assert Path(module.app.template_folder) == racine / "templates"
    assert Path(module.app.static_folder) == racine / "static"

@pytest.mark.parametrize("cle,valeur", [
    ("SESSION_SECRET", ""), ("SESSION_SECRET", "   "), ("DEBUG", "peut-etre"),
    ("LOG_LEVEL", "INCONNU"), ("LOG_MAX_BYTES", "abc"),
    ("LOG_MAX_BYTES", "0"), ("LOG_BACKUP_COUNT", "-1"),
])
@pytest.mark.parametrize("json", [False, True])
def test_configuration_invalide(charger_routeur: Callable[..., ModuleType], configuration: dict[str, str], cle: str, valeur: Any, json: bool) -> None:
    """Une configuration incorrecte utilise le journal de secours et répond 503."""
    configuration[cle] = valeur
    module = charger_routeur(configuration)
    assert module.error_message
    assert module.app.debug is False
    assert module.app.secret_key is None
    # Un POST sans CSRF doit rester une indisponibilité, pas une erreur CSRF.
    reponse = module.app.test_client().post("/SupprFilm",
        headers={"Accept": "application/json" if json else "text/html"})
    assert reponse.status_code == 503
    assert reponse.is_json is json
    assert "Traceback" not in reponse.text
    journal = (module.dossier_logs_test / "app.log").read_text(encoding="utf-8")
    assert "Impossible de charger la configuration." in journal
    assert "Traceback" in journal

@pytest.mark.parametrize("erreur", [FileNotFoundError("FICHIER_TEST_ABSENT"), PermissionError("LECTURE_TEST_REFUSEE")])
def test_configuration_illisible(charger_routeur: Callable[..., ModuleType], erreur: Exception | None) -> None:
    """L'absence ou l'illisibilité du fichier est traitée sans toucher au vrai .env."""
    module = charger_routeur(erreur=erreur)
    assert module.app.test_client().get("/").status_code == 503
    module.lecture_config_test.assert_called_once()

def test_cle_absente(charger_routeur: Callable[..., ModuleType], configuration: dict[str, str]) -> None:
    """Une clé manquante est interceptée pendant le démarrage."""
    del configuration["SESSION_SECRET"]
    module = charger_routeur(configuration)
    assert module.error_message
    assert module.app.test_client().get("/").status_code == 503

def test_accueil_configurable(charger_routeur: Callable[..., ModuleType], configuration: dict[str, str]) -> None:
    """La racine respecte la page publique choisie par la configuration."""
    configuration["ACCUEIL_PUBLIC"] = "login"
    module = charger_routeur(configuration)
    reponse = module.app.test_client().get("/")
    assert reponse.status_code == 200
    assert 'name="email_utilisateur"' in reponse.text

@pytest.mark.parametrize("debug", [False, True])
def test_point_entree(monkeypatch: pytest.MonkeyPatch, debug: Any) -> None:
    """app.py transmet DEBUG au serveur sans démarrer de serveur pendant le test."""
    module = ModuleType("Framework.Route")
    module.app = Mock()
    module.app.config = {"DEBUG": debug}
    module.CONFIG_ENV = {"PAGE_LOGIN": "login"}
    monkeypatch.setitem(sys.modules, "Framework.Route", module)
    fichier = Path(__file__).resolve().parents[1] / "app.py"
    runpy.run_path(str(fichier), run_name="__main__")
    module.app.run.assert_called_once_with(host="0.0.0.0", debug=debug)



def test_nom_application_et_trace_demarrage(charger_routeur, configuration) -> None:
    """Le titre reste configurable, échappé, et le démarrage écrit une vraie trace."""
    configuration["APP_NAME"] = "Atelier <script>test</script>"
    configuration["ACCUEIL_PUBLIC"] = "login"
    module = charger_routeur(configuration)
    page = module.app.test_client().get("/")
    assert "Atelier &lt;script&gt;test&lt;/script&gt;" in page.text
    journal = (module.dossier_logs_test / "app.log").read_text(encoding="utf-8")
    assert "Configuration de l’application initialisée." in journal


def test_mode_developpement(monkeypatch) -> None:
    """APP_DEV active la relecture Jinja et désactive le cache, sans debug Flask."""
    from flask import Flask
    application = Flask("test_mode_dev")
    module = ModuleType("app")
    module.app = application
    monkeypatch.setitem(sys.modules, "app", module)
    monkeypatch.setenv("APP_DEV", "1")
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "docker_app.py"))
    assert application.jinja_env.auto_reload
    assert application.config["TEMPLATES_AUTO_RELOAD"]
    assert not application.debug
    assert application.test_client().get("/absent").headers["Cache-Control"] == "no-store"
