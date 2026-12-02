"""Vérifie les formats d'erreur, les traces et la rotation réelle des journaux."""

from typing import Any
from types import ModuleType
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import pytest
from flask import Flask, g
from Framework.GestionErreurs import attend_json, initialiser_gestion_erreurs

@pytest.mark.parametrize("format,accept,url,donnees,attendu", [
    (None, "text/html", "/", {}, False),
    (None, "application/json", "/", {}, True),
    (None, "*/*", "/", {}, False),
    (None, "", "/?bJSON=1", {}, True),
    (None, "", "/", {"bJSON": "1"}, True),
    ("json", "text/html", "/", {}, True),
    ("html", "application/json", "/?bJSON=1", {}, False),
])
def test_selection_format(app: Flask, format: str, accept: str, url: str, donnees: Any, attendu: Any) -> None:
    """Le format du contrôleur prévaut sur les préférences du client."""
    with app.test_request_context(url, method="POST", headers={"Accept": accept}, data=donnees):
        if format is not None:
            g.format_reponse = format
        assert attend_json() is attendu

@pytest.mark.parametrize("json", [False, True])
def test_exception_inattendue(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch, json: bool) -> None:
    """Le détail d'une exception reste dans le journal, pour HTML comme JSON."""
    from Controllers.public.index import Index
    def provoquer(self, arguments: dict[str, Any] | None) -> None:
        raise RuntimeError("DETAIL_INTERNE_RESERVE")
    monkeypatch.setattr(Index, "execute", provoquer)
    # Ce controleur simule laisse le gestionnaire negocier HTML ou JSON.
    monkeypatch.setattr(Index, "FORMAT_REPONSE", None)
    reponse = routeur.app.test_client().get("/index",
        headers={"Accept": "application/json" if json else "text/html"})
    assert reponse.status_code == 500
    assert reponse.is_json is json
    assert "DETAIL_INTERNE_RESERVE" not in reponse.text
    contenu = (routeur.dossier_logs_test / "app.log").read_text(encoding="utf-8")
    assert "RuntimeError: DETAIL_INTERNE_RESERVE" in contenu

def test_rotation_et_initialisation_unique(tmp_path: Path) -> None:
    """Déclenche la rotation et vérifie la conservation limitée des archives."""
    app = Flask("rotation_" + tmp_path.name)
    dossier = tmp_path / "logs"
    try:
        initialiser_gestion_erreurs(app, dossier)
        initialiser_gestion_erreurs(app, dossier)
        fichiers = [h for h in app.logger.handlers if h.get_name() == "application_fichier"]
        assert len(fichiers) == 1
        gestionnaire = fichiers[0]
        assert isinstance(gestionnaire, RotatingFileHandler)
        assert gestionnaire.maxBytes == 5_242_880
        assert gestionnaire.backupCount == 5
        assert Path(gestionnaire.baseFilename) == dossier / "app.log"
        # Réduit uniquement le seuil de cette instance de test.
        gestionnaire.maxBytes = 200
        for numero in range(20):
            app.logger.info("Événement %s : %s", numero, "x" * 100)
        fichiers_logs = {p.name for p in dossier.iterdir()}
        assert fichiers_logs == {"app.log", *("app.log." + str(i) for i in range(1, 6))}
        assert "Événement 19" in (dossier / "app.log").read_text(encoding="utf-8")
    finally:
        # Libère les fichiers, notamment pour permettre leur suppression sous Windows.
        for gestionnaire in list(app.logger.handlers):
            if gestionnaire.get_name() == "application_fichier":
                app.logger.removeHandler(gestionnaire)
                gestionnaire.close()


@pytest.mark.parametrize("cle,valeur", [
    ("LOG_HANDLER_NAME", ""), ("LOG_MAX_BYTES", "0"), ("LOG_MAX_BYTES", "-2"),
    ("LOG_MAX_BYTES", "texte"), ("LOG_BACKUP_COUNT", "0"),
    ("LOG_BACKUP_COUNT", "-1"), ("LOG_LEVEL", "INCONNU"),
])
def test_parametres_journal_invalides(tmp_path: Path, configuration: dict[str, str], cle: str, valeur: Any) -> None:
    """Refuse les paramètres incorrects avant d'attacher un gestionnaire."""
    app = Flask("invalid_" + tmp_path.name)
    configuration[cle] = valeur
    with pytest.raises(ValueError):
        initialiser_gestion_erreurs(app, tmp_path / "logs", configuration)
    assert not any(isinstance(h, RotatingFileHandler) for h in app.logger.handlers)

def test_niveau_et_nom_personnalises(tmp_path: Path, configuration: dict[str, str]) -> None:
    """Applique les valeurs de configuration et filtre les messages trop faibles."""
    app = Flask("niveau_" + tmp_path.name)
    configuration.update(LOG_HANDLER_NAME="journal_test", LOG_LEVEL=" warning ",
                         LOG_MAX_BYTES="1024", LOG_BACKUP_COUNT="2")
    try:
        initialiser_gestion_erreurs(app, tmp_path, configuration)
        gestionnaire = next(h for h in app.logger.handlers if h.name == "journal_test")
        assert gestionnaire.level == logging.WARNING
        assert app.logger.level == logging.WARNING
        assert gestionnaire.maxBytes == 1024
        assert gestionnaire.backupCount == 2
        app.logger.info("INFORMATION_IGNOREE")
        app.logger.warning("AVERTISSEMENT_CONSERVE")
        contenu = (tmp_path / "app.log").read_text(encoding="utf-8")
        assert "AVERTISSEMENT_CONSERVE" in contenu
        assert "INFORMATION_IGNOREE" not in contenu
    finally:
        for gestionnaire in list(app.logger.handlers):
            if isinstance(gestionnaire, RotatingFileHandler):
                app.logger.removeHandler(gestionnaire)
                gestionnaire.close()



def test_journal_permissions_verifiees_au_demarrage(tmp_path, monkeypatch) -> None:
    """Une impossibilité d'ouvrir le journal est détectée immédiatement."""
    def refuser(self):
        raise PermissionError("Journal inaccessible")
    monkeypatch.setattr(RotatingFileHandler, "_open", refuser)
    with pytest.raises(PermissionError, match="Journal inaccessible"):
        initialiser_gestion_erreurs(Flask("test_permissions"), tmp_path)
