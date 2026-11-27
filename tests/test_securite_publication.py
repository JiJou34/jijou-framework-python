"""Régressions de sécurité avant publication, sans accès aux bases réelles."""

import re
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest
from flask import Flask, session
from werkzeug.security import generate_password_hash

from Framework.Config import Config
from Controllers.InitialisationForm import InitialisationForm
from Controllers.public.connection import Connection
from Controllers.public.index import Index
from Framework.DatabaseFactory import DatabaseFactory


@pytest.mark.parametrize("connecte", [False, True])
@pytest.mark.parametrize("json", [False, True])
def test_formulaire_pas_controleur(routeur: ModuleType, connecte: bool, json: bool) -> None:
    """FilmForm ne doit être ni instancié comme contrôleur ni renvoyé en erreur 500."""
    client = routeur.app.test_client()
    if connecte:
        with client.session_transaction() as s:
            s["user_id"] = 1
    response = client.get("/FilmForm", headers={"Accept": "application/json" if json else "text/html"})
    assert response.status_code == 404
    assert response.is_json is json


def test_logout_get_et_csrf(routeur: ModuleType) -> None:
    """Seul un POST muni du véritable jeton du menu ferme la session."""
    routeur.app.config["WTF_CSRF_ENABLED"] = True
    client = routeur.app.test_client()
    with client.session_transaction() as s:
        s.update(user_id=1, pseudo_utilisateur="Test")
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 400
    with client.session_transaction() as s:
        assert s["user_id"] == 1
    page = client.get("/GestionFilm")
    jeton = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.text).group(1)
    response = client.post("/logout", data={"csrf_token": jeton})
    assert response.status_code == 303
    with client.session_transaction() as s:
        assert not s


@pytest.mark.parametrize("correct", [False, True])
def test_session_ancienne_effacee(app: Flask, monkeypatch: pytest.MonkeyPatch,
                                  configuration: dict[str, str], correct: bool) -> None:
    """Une tentative de connexion ne conserve aucune donnée de l'ancienne session."""
    base = Mock()
    base.do_select.return_value = [{"id_utilisateur": 2, "pseudo_utilisateur": "Nouveau",
                                   "mdp_utilisateur": generate_password_hash("secret-test")}]
    monkeypatch.setattr(DatabaseFactory, "create", Mock(return_value=base))
    with app.test_request_context("/connection", method="POST", data={
        "email_utilisateur": "test@example.com", "mdp_utilisateur": "secret-test" if correct else "faux"
    }):
        session.update(user_id=1, pseudo_utilisateur="Ancien", ancien_privilege=True, csrf_token="ancien")
        Connection(configuration).execute()
        assert "ancien_privilege" not in session
        assert "csrf_token" not in session
        assert dict(session) == ({"user_id": 2, "pseudo_utilisateur": "Nouveau"} if correct else {})


@pytest.mark.parametrize("methode", ["GET", "POST"])
@pytest.mark.parametrize("option", [None, "false"])
def test_initialisation_fermee(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch,
                               methode: str, option: str | None) -> None:
    """Une base vide ne suffit plus à autoriser la création publique d'un compte."""
    routeur.CONFIG_ENV.pop("INITIALISATION_AUTORISEE", None)
    if option is not None:
        routeur.CONFIG_ENV["INITIALISATION_AUTORISEE"] = option
    base = Mock()
    base.do_select.return_value = []
    monkeypatch.setattr(DatabaseFactory, "create", Mock(return_value=base))
    response = routeur.app.test_client().open("/index", method=methode)
    assert response.status_code == 403
    assert 'name="mdp_utilisateur"' not in response.text
    base.do_insert_si_vide.assert_not_called()
    base.close.assert_called_once()


def test_compte_existant_initialisation_fermee(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """La fermeture de l'installation ne bloque pas l'accueil d'un site initialisé."""
    routeur.CONFIG_ENV["INITIALISATION_AUTORISEE"] = "false"
    base = Mock()
    base.do_select.return_value = [{"existe": 1}]
    monkeypatch.setattr(DatabaseFactory, "create", Mock(return_value=base))
    assert routeur.app.test_client().get("/index").status_code == 200


@pytest.mark.parametrize("taille,valide", [(4, False), (14, False), (15, True), (128, True), (129, False)])
def test_mot_de_passe_production(app: Flask, taille: int, valide: bool) -> None:
    """La politique de production valide 15 à 128 caractères côté serveur."""
    app.config["PASSWORD_MIN_LENGTH"] = 15
    with app.test_request_context("/", method="POST", data={
        "pseudo_utilisateur": "Test", "email_utilisateur": "test@example.com",
        "mdp_utilisateur": "x" * taille, "confirmation_mdp": "x" * taille,
    }):
        assert InitialisationForm().validate_on_submit() is valide


@pytest.mark.parametrize("mode,minimum", [("development", 4), ("production", 15)])
def test_routeur_politique(charger_routeur, configuration: dict[str, str], mode: str, minimum: int) -> None:
    """Le routeur transmet la politique correspondant au mode choisi."""
    configuration["APP_ENV"] = mode
    routeur = charger_routeur(configuration)
    assert routeur.app.config["PASSWORD_MIN_LENGTH"] == minimum


@pytest.mark.parametrize("driver,profils", [("mysql", "postgresql"), ("postgresql", "mysql"),
                                           ("mysql", "mysql,postgresql"), ("mysql", "")])
def test_profil_incoherent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, driver: str, profils: str) -> None:
    """Ne démarre pas silencieusement avec un autre moteur ou deux profils."""
    fichier = tmp_path / ".env"
    fichier.write_text(f"DB_DRIVER={driver}\nCOMPOSE_PROFILES={profils}", encoding="utf-8")
    monkeypatch.setenv("CINEMA_DOCKER", "1")
    with pytest.raises(ValueError, match="COMPOSE_PROFILES"):
        Config(fichier)


@pytest.mark.parametrize("mode,initialisation", [("production", "true"), ("development", "false")])
def test_exposition_publique_refusee(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                    mode: str, initialisation: str) -> None:
    """Refuse l'ouverture publique avec installation active ou politique de TP."""
    fichier = tmp_path / ".env"
    fichier.write_text(f"DB_DRIVER=mysql\nCOMPOSE_PROFILES=mysql\nAPP_ENV={mode}\n"
                       f"INITIALISATION_AUTORISEE={initialisation}\nWEB_BIND=0.0.0.0", encoding="utf-8")
    monkeypatch.setenv("CINEMA_DOCKER", "1")
    with pytest.raises(ValueError):
        Config(fichier)


def test_options_reelles_compose_prioritaires(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Une option d'environnement Compose ne contourne pas les contrôles du fichier."""
    fichier = tmp_path / ".env"
    fichier.write_text("DB_DRIVER=mysql\nCOMPOSE_PROFILES=mysql\nINITIALISATION_AUTORISEE=true", encoding="utf-8")
    monkeypatch.setenv("CINEMA_DOCKER", "1")
    monkeypatch.setenv("CINEMA_WEB_BIND", "0.0.0.0")
    with pytest.raises(ValueError, match="premier compte"):
        Config(fichier)
    monkeypatch.setenv("CINEMA_WEB_BIND", "127.0.0.1")
    monkeypatch.setenv("CINEMA_PROFILES", "postgresql")
    with pytest.raises(ValueError, match="COMPOSE_PROFILES"):
        Config(fichier)
