"""Erreurs des deux pilotes, de la connexion jusqu'à la réponse HTTP."""

from typing import Any
from types import ModuleType
from pathlib import Path
from importlib import import_module
from unittest.mock import MagicMock, Mock
import logging
import pytest
from flask import Flask
from Framework.DatabaseError import DatabaseError
from Framework.Database import Database
from Framework import GestionErreurs

@pytest.mark.parametrize("etape", ["connexion", "selection", "ecriture"])
@pytest.mark.parametrize("json", [False, True])
def test_erreur_pilote_complete(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch, db_driver: str, Error: type[Exception], caplog: pytest.LogCaptureFixture, etape: str, json: bool) -> None:
    """Traverse la vraie factory et le pilote sans contacter de serveur SQL."""
    connexion = MagicMock()
    curseur = connexion.cursor.return_value
    curseur.__enter__.return_value = curseur
    curseur.__exit__.return_value = False
    erreur = Error("DETAIL_TECHNIQUE_TEST")
    connect = Mock(return_value=connexion)
    if etape == "connexion":
        connect.side_effect = erreur
    else:
        curseur.execute.side_effect = erreur
    module = import_module("mysql.connector" if db_driver == "mysql" else "psycopg")
    monkeypatch.setattr(module, "connect", connect)

    # Réutilise un contrôleur public de test pour vérifier les deux formats.
    from Controllers.public.index import Index
    def executer(self, arguments: dict[str, Any] | None) -> tuple[list[dict[str, Any]], None]:
        from Framework.DatabaseFactory import DatabaseFactory
        db = DatabaseFactory.create(self.CONFIG_ENV)
        try:
            if etape == "ecriture":
                return db.do_exec(db_driver + "/delete_film.sql", (53,)), None
            return db.do_select(db_driver + "/select_films.sql", ()), None
        finally:
            db.close()
    monkeypatch.setattr(Index, "execute", executer)
    # Ce controleur simule laisse le gestionnaire negocier HTML ou JSON.
    monkeypatch.setattr(Index, "FORMAT_REPONSE", None)
    with caplog.at_level(logging.ERROR, logger=routeur.app.logger.name):
        reponse = routeur.app.test_client().get("/index",
            headers={"Accept": "application/json" if json else "text/html"})
    assert reponse.status_code == 500
    assert reponse.is_json is json
    assert "DETAIL_TECHNIQUE_TEST" not in reponse.text
    assert "Traceback" not in reponse.text
    messages = [r for r in caplog.records if r.name == routeur.app.logger.name]
    assert len(messages) == 1
    assert messages[0].getMessage().startswith("Erreur de base de")
    capture = messages[0].exc_info[1]
    if etape == "ecriture":
        assert isinstance(capture, DatabaseError)
        assert capture.__cause__ is erreur
        connexion.rollback.assert_called_once()
    else:
        assert capture is erreur
    if etape != "connexion":
        connexion.close.assert_called_once()
    journal = (routeur.dossier_logs_test / "app.log").read_text(encoding="utf-8")
    assert "DETAIL_TECHNIQUE_TEST" in journal
    assert "Traceback" in journal

def test_classe_abstraite() -> None:
    """Empêche l'instanciation directe du contrat sans pilote concret."""
    with pytest.raises(TypeError):
        Database({})

@pytest.mark.parametrize("absent", ["mysql.connector", "psycopg"])
def test_pilote_facultatif(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, absent: str) -> None:
    """L'absence du moteur inutilisé n'empêche pas la gestion centralisée."""
    original = GestionErreurs.import_module
    def importer(nom: str) -> ModuleType:
        if nom == absent:
            raise ModuleNotFoundError("Pilote absent", name=nom.split(".")[0])
        return original(nom)
    monkeypatch.setattr(GestionErreurs, "import_module", importer)
    app = Flask("pilote_facultatif_" + tmp_path.name)
    try:
        GestionErreurs.initialiser_gestion_erreurs(app, tmp_path)
        @app.route("/erreur")
        def erreur() -> None:
            raise DatabaseError("DETAIL_CACHE")
        reponse = app.test_client().get("/erreur", headers={"Accept": "application/json"})
        assert reponse.status_code == 500
        assert "DETAIL_CACHE" not in reponse.text
    finally:
        for gestionnaire in list(app.logger.handlers):
            if gestionnaire.name == "application_fichier":
                app.logger.removeHandler(gestionnaire)
                gestionnaire.close()

def test_dependance_cassee_non_masquee(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ne confond pas un pilote absent avec une dépendance interne manquante."""
    def importer(nom: str) -> ModuleType:
        raise ModuleNotFoundError("Dependance interne absente", name="dependance_interne")
    monkeypatch.setattr(GestionErreurs, "import_module", importer)
    app = Flask("dependance_cassee_" + tmp_path.name)
    try:
        with pytest.raises(ModuleNotFoundError):
            GestionErreurs.initialiser_gestion_erreurs(app, tmp_path)
    finally:
        for gestionnaire in list(app.logger.handlers):
            if gestionnaire.name == "application_fichier":
                app.logger.removeHandler(gestionnaire)
                gestionnaire.close()

