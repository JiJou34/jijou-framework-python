"""Authentification et contrôleurs publics."""

from typing import Any
from flask import Flask
from importlib import import_module
from unittest.mock import Mock
import pytest
from flask import session
from werkzeug.security import generate_password_hash

@pytest.mark.parametrize("existe,mot_de_passe,succes", [
    (True, "secret-test", True), (True, "incorrect", False), (False, "secret-test", False),
])
def test_authentification(app: Flask, monkeypatch: pytest.MonkeyPatch, existe: bool, mot_de_passe: str, succes: bool, configuration: dict[str, str]) -> None:
    """Seul le bon mot de passe pour un utilisateur existant ouvre une session."""
    module = import_module("Controllers.public.connection")
    utilisateur = {"id_utilisateur": 7, "pseudo_utilisateur": "Test",
                   "mdp_utilisateur": generate_password_hash("secret-test")}
    constructeur = Mock()
    constructeur.return_value.do_select.return_value = [utilisateur] if existe else []
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    donnees = {"email_utilisateur": "test@example.invalid", "mdp_utilisateur": mot_de_passe}
    with app.test_request_context("/", method="POST", data=donnees):
        module.Connection(configuration).execute(donnees)
        assert ("user_id" in session) is succes
        if succes:
            assert session["user_id"] == 7
            assert session["pseudo_utilisateur"] == "Test"
    constructeur.return_value.do_select.assert_called_once_with(
        configuration["DB_DRIVER"] + "/select_utilisateur.sql", ("test@example.invalid",))
    constructeur.return_value.close.assert_called_once()

def test_deconnexion(app: Flask) -> None:
    """La déconnexion supprime toutes les informations de session."""
    from Controllers.public.logout import Logout
    with app.test_request_context("/"):
        session.update(user_id=7, pseudo_utilisateur="Test")
        Logout({}).execute({})
        assert not session

@pytest.mark.parametrize("module,classe", [
    ("login", "Login"), ("csrf_error", "Csrf_error"),
])
def test_controleur_public(module: str, classe: Any) -> None:
    """Les pages publiques transmettent les données sans formulaire."""
    controleur = getattr(import_module("Controllers.public." + module), classe)({})
    assert controleur.execute({"message": "test"}) == ({"message": "test"}, None)


def test_connexion_erreur_sql(app: Flask, monkeypatch: pytest.MonkeyPatch, Error: type[Exception], configuration: dict[str, str]) -> None:
    """Une erreur de recherche utilisateur ferme l'unique connexion ouverte."""
    module = import_module("Controllers.public.connection")
    constructeur = Mock()
    erreur = Error("ECHEC_SQL_TEST")
    constructeur.return_value.do_select.side_effect = erreur
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    with app.test_request_context("/", method="POST", data={
        "email_utilisateur": "test@example.invalid", "mdp_utilisateur": "secret-test"
    }):
        with pytest.raises(Error) as capture:
            module.Connection(configuration).execute({})
        assert "user_id" not in session
    assert capture.value is erreur
    constructeur.assert_called_once()
    constructeur.return_value.close.assert_called_once()

def test_retour_connexion_sans_identifiants(app: Flask, monkeypatch: pytest.MonkeyPatch, configuration: dict[str, str]) -> None:
    """Les données du formulaire ne sont jamais renvoyées au routeur."""
    module = import_module("Controllers.public.connection")
    constructeur = Mock()
    constructeur.return_value.do_select.return_value = []
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    donnees = {"email_utilisateur": "test@example.invalid", "mdp_utilisateur": "secret-test"}
    with app.test_request_context("/", method="POST", data=donnees):
        assert module.Connection(configuration).execute(donnees) == ({}, None)
    constructeur.assert_called_once()
