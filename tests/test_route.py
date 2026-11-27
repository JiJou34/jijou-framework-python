"""Vérifie les routes avec leurs vrais templates et des accès SQL simulés."""

from types import ModuleType
from flask.testing import FlaskClient
from importlib import import_module
from unittest.mock import Mock
import pytest

@pytest.fixture
def client_connecte(routeur: ModuleType) -> FlaskClient:
    """Ouvre une session de test pour accéder aux contrôleurs privés."""
    client = routeur.app.test_client()
    with client.session_transaction() as session:
        session.update(user_id=7, pseudo_utilisateur="Test")
    return client

@pytest.mark.parametrize("url", ["/", "/index", "/login", "/?page=login"])
def test_pages_publiques(routeur: ModuleType, url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Les pages publiques sont rendues dans un document HTML complet."""
    # L'accueil consulte maintenant la base pour detecter le premier compte.
    from Framework.DatabaseFactory import DatabaseFactory
    base = Mock()
    base.do_select.return_value = [{"existe": 1}]
    monkeypatch.setattr(DatabaseFactory, "create", Mock(return_value=base))
    reponse = routeur.app.test_client().get(url)
    assert reponse.status_code == 200
    assert "<!DOCTYPE html>" in reponse.text
    assert reponse.mimetype == "text/html"

@pytest.mark.parametrize("url", ["/inconnue", "/_interne", "/nom.invalide"])
@pytest.mark.parametrize("json", [False, True])
def test_page_introuvable(routeur: ModuleType, url: str, json: bool) -> None:
    """Une adresse inconnue produit une vraie erreur 404 dans le bon format."""
    reponse = routeur.app.test_client().get(url, headers={"Accept": "application/json" if json else "text/html"})
    assert reponse.status_code == 404
    assert reponse.is_json is json
    assert "introuvable" in (reponse.get_json()["error_message"] if json else reponse.text)

def test_authentification_requise(routeur: ModuleType) -> None:
    """Un navigateur est redirigé et un appel JSON reçoit une erreur 401."""
    client = routeur.app.test_client()
    reponse = client.get("/GestionFilm")
    assert reponse.status_code == 302
    assert reponse.location.endswith("/login")
    reponse = client.post("/ListeFilm", headers={"Accept": "application/json"})
    assert reponse.status_code == 401
    assert reponse.is_json

def test_page_gestion(client_connecte: FlaskClient) -> None:
    """Le vrai template de gestion reçoit son formulaire."""
    reponse = client_connecte.get("/GestionFilm")
    assert reponse.status_code == 200
    assert 'id="table_films"' in reponse.text
    assert 'name="titre_film"' in reponse.text

@pytest.mark.parametrize("nom", ["SaveFilm", "UpdateFilm", "SupprFilm", "ListeFilm"])
def test_action_refuse_get(client_connecte: FlaskClient, monkeypatch: pytest.MonkeyPatch, nom: str) -> None:
    """Les méthodes déclarées bloquent l'action avant l'exécution du contrôleur."""
    module = import_module("Controllers.private." + nom)
    execute = Mock()
    monkeypatch.setattr(getattr(module, nom), "execute", execute)
    reponse = client_connecte.get("/" + nom)
    assert reponse.status_code == 405
    assert reponse.headers["Allow"] == "POST"
    assert reponse.is_json
    execute.assert_not_called()

@pytest.mark.parametrize("nom", ["SaveFilm", "UpdateFilm", "SupprFilm"])
def test_validation_json(client_connecte: FlaskClient, nom: str) -> None:
    """Les actions JSON transmettent les erreurs de champs avec le statut 400."""
    reponse = client_connecte.post("/" + nom, data={"id_film": "abc"})
    assert reponse.status_code == 400
    assert reponse.get_json()["errors"]

def test_liste_json_sans_entete(client_connecte: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """La déclaration du contrôleur suffit à imposer le format JSON."""
    module = import_module("Controllers.private.ListeFilm")
    constructeur = Mock()
    constructeur.return_value.do_select.return_value = [{"id_film": 53}]
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    reponse = client_connecte.post("/ListeFilm")
    assert reponse.status_code == 200
    assert reponse.get_json() == [{"id_film": 53}]

def test_erreur_database_centralisee(routeur: ModuleType, client_connecte: FlaskClient, monkeypatch: pytest.MonkeyPatch, Error: type[Exception]) -> None:
    """Une exception réelle du contrôleur est journalisée sans fuite au client."""
    module = import_module("Controllers.private.ListeFilm")
    constructeur = Mock()
    constructeur.return_value.do_select.side_effect = Error("DETAIL_SQL_RESERVE")
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    reponse = client_connecte.post("/ListeFilm")
    assert reponse.status_code == 500
    assert reponse.get_json()["error_message"]
    assert "DETAIL_SQL_RESERVE" not in reponse.text
    constructeur.return_value.close.assert_called_once()
    journal = routeur.dossier_logs_test.joinpath("app.log").read_text(encoding="utf-8")
    assert journal.count("DETAIL_SQL_RESERVE") == 1
    assert "Traceback" in journal

def test_ancien_message_erreur(client_connecte: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Un ancien dictionnaire d'erreur ne devient pas un succès JSON."""
    from Controllers.private.ListeFilm import ListeFilm
    monkeypatch.setattr(ListeFilm, "execute", lambda self, args: ({"error_message": "Indisponible"}, None))
    reponse = client_connecte.post("/ListeFilm")
    assert reponse.status_code == 500
    assert reponse.get_json() == {"error_message": "Indisponible"}

def test_deconnexion(client_connecte: FlaskClient) -> None:
    """La déconnexion vide la session et redirige vers l'accueil."""
    reponse = client_connecte.post("/logout")
    assert reponse.status_code == 303
    with client_connecte.session_transaction() as session:
        assert "user_id" not in session

@pytest.mark.parametrize("json", [False, True])
def test_csrf_absent(routeur: ModuleType, client_connecte: FlaskClient, json: bool) -> None:
    """Le refus CSRF respecte le format demandé avant la résolution du contrôleur."""
    routeur.app.config["WTF_CSRF_ENABLED"] = True
    reponse = client_connecte.post("/SupprFilm", data={"id_film": "53"},
        headers={"Accept": "application/json" if json else "text/html"})
    assert reponse.status_code == 400
    assert reponse.is_json is json
    assert "Location" not in reponse.headers

def test_csrf_valide(routeur: ModuleType, client_connecte: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Un vrai jeton issu du formulaire autorise la requête suivante."""
    import re
    module = import_module("Controllers.private.SupprFilm")
    constructeur = Mock()
    constructeur.return_value.do_exec.return_value = [{"nb": 1}]
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    routeur.app.config["WTF_CSRF_ENABLED"] = True
    page = client_connecte.get("/GestionFilm")
    jeton = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.text).group(1)
    reponse = client_connecte.post("/SupprFilm", data={"id_film": "53", "csrf_token": jeton})
    assert reponse.status_code == 200
    assert reponse.get_json() == [{"nb": 1}]

def test_configuration_prioritaire(routeur: ModuleType) -> None:
    """L'indisponibilité est détectée avant le contrôle CSRF."""
    routeur.error_message = "Configuration indisponible."
    routeur.app.config["WTF_CSRF_ENABLED"] = True
    reponse = routeur.app.test_client().post("/SupprFilm", headers={"Accept": "application/json"})
    assert reponse.status_code == 503
    assert reponse.get_json()["error_message"] == "Configuration indisponible."

def test_connexion_ne_reflete_pas_identifiants(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """La connexion garde son format HTML et ne renvoie aucun mot de passe."""
    module = import_module("Controllers.public.connection")
    constructeur = Mock()
    constructeur.return_value.do_select.return_value = []
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    reponse = routeur.app.test_client().post("/connection",
        headers={"Accept": "application/json"},
        data={"email_utilisateur": "test@example.invalid", "mdp_utilisateur": "SECRET_TEST"})
    assert reponse.status_code == 302
    assert reponse.location.endswith("/login")
    assert "SECRET_TEST" not in reponse.text
    constructeur.assert_called_once()

