"""Vérifie le premier compte sans connexion SQL ni données réelles."""

from typing import Any
from types import ModuleType
from flask import Flask

import re
from unittest.mock import Mock
import pytest
from werkzeug.security import check_password_hash
from Controllers.InitialisationForm import InitialisationForm
from Controllers.public.index import Index
from Framework.DatabaseFactory import DatabaseFactory
from Framework.DatabaseError import DatabaseError


@pytest.fixture
def donnees() -> dict[str, str]:
    """Fournit un mot de passe de quatre caractères, conforme au projet local."""
    return {
        "pseudo_utilisateur": "Stagiaire",
        "email_utilisateur": "eleve@example.com",
        "mdp_utilisateur": "abcd",
        "confirmation_mdp": "abcd",
    }


@pytest.fixture
def base_initialisation(monkeypatch: pytest.MonkeyPatch) -> tuple[Mock, Mock]:
    """Simule la base uniquement pour les tests qui en font la demande."""
    base = Mock()
    base.do_select.return_value = []
    base.do_insert_si_vide.return_value = True
    fabrique = Mock(return_value=base)
    monkeypatch.setattr(DatabaseFactory, "create", fabrique)
    return base, fabrique


@pytest.mark.parametrize("taille,valide", [(3, False), (4, True), (128, True), (129, False)])
def test_longueur_mot_de_passe(app: Flask, donnees: Any, taille: int, valide: bool) -> None:
    """Vérifie les deux limites, y compris les valeurs immédiatement extérieures."""
    donnees.update(mdp_utilisateur="x" * taille, confirmation_mdp="x" * taille)
    with app.test_request_context("/", method="POST", data=donnees):
        assert InitialisationForm().validate_on_submit() is valide


@pytest.mark.parametrize("champ,valeur", [
    ("pseudo_utilisateur", ""), ("pseudo_utilisateur", "   "),
    ("pseudo_utilisateur", "x" * 51),
    ("email_utilisateur", ""), ("email_utilisateur", "invalide"),
    ("email_utilisateur", "a" * 40 + "@example.com"),
    ("mdp_utilisateur", ""), ("confirmation_mdp", ""),
    ("confirmation_mdp", "autre"),
])
def test_champ_invalide(app: Flask, donnees: Any, champ: str, valeur: Any) -> None:
    """Vérifie les champs obligatoires, les longueurs et la confirmation."""
    donnees[champ] = valeur
    with app.test_request_context("/", method="POST", data=donnees):
        form = InitialisationForm()
        assert not form.validate_on_submit()
        assert champ in form.errors


def test_normalisation_sans_alterer_secret(app: Flask, donnees: Any) -> None:
    """Nettoie les champs publics tout en conservant exactement le mot de passe."""
    donnees.update(pseudo_utilisateur=" Stagiaire ", email_utilisateur=" eleve@example.com ",
                   mdp_utilisateur=" ab ", confirmation_mdp=" ab ")
    with app.test_request_context("/", method="POST", data=donnees):
        form = InitialisationForm()
        assert form.validate_on_submit()
        assert form.pseudo_utilisateur.data == "Stagiaire"
        assert form.email_utilisateur.data == "eleve@example.com"
        assert form.mdp_utilisateur.data == " ab "


def test_creation_hachage_et_fermeture(app: Flask, configuration: dict[str, str], base_initialisation: tuple[Mock, Mock], donnees: Any) -> None:
    """Transmet le hachage et les bons SQL au pilote, puis ferme la connexion."""
    base, _ = base_initialisation
    with app.test_request_context("/", method="POST", data=donnees):
        resultat, form = Index(configuration).execute()
    assert form is None
    assert resultat["redirect_page"] == configuration["PAGE_LOGIN"]
    verification, insertion, parametres = base.do_insert_si_vide.call_args.args
    assert verification == configuration["DB_DRIVER"] + "/existe_utilisateur.sql"
    assert insertion == configuration["DB_DRIVER"] + "/insert_premier_utilisateur.sql"
    assert parametres[:2] == ("Stagiaire", "eleve@example.com")
    assert parametres[2] != donnees["mdp_utilisateur"]
    assert check_password_hash(parametres[2], donnees["mdp_utilisateur"])
    assert "mdp_utilisateur" not in resultat
    base.close.assert_called_once()


@pytest.mark.parametrize("methode", ["GET", "POST"])
def test_compte_existant(app: Flask, configuration: dict[str, str], base_initialisation: tuple[Mock, Mock], donnees: Any, methode: str) -> None:
    """Un POST fabriqué ne rouvre pas l'initialisation après création du compte."""
    base, _ = base_initialisation
    base.do_select.return_value = [{"existe": 1}]
    with app.test_request_context("/", method=methode, data=donnees):
        resultat, form = Index(configuration).execute()
    assert resultat["initialisation"] is False
    assert form is None
    assert "redirect_page" not in resultat
    base.do_insert_si_vide.assert_not_called()
    base.close.assert_called_once()


def test_creation_concurrente_refusee(app: Flask, configuration: dict[str, str], base_initialisation: tuple[Mock, Mock], donnees: Any) -> None:
    """Traite le refus du pilote si un autre navigateur a créé le compte entre-temps."""
    base, _ = base_initialisation
    base.do_insert_si_vide.return_value = False
    with app.test_request_context("/", method="POST", data=donnees):
        resultat, form = Index(configuration).execute()
    assert not resultat["initialisation"]
    assert "redirect_page" not in resultat
    assert form is None
    base.close.assert_called_once()


@pytest.mark.parametrize("etape", ["lecture", "insertion"])
def test_fermeture_apres_exception(app: Flask, configuration: dict[str, str], base_initialisation: tuple[Mock, Mock], donnees: Any, etape: str) -> None:
    """Laisse remonter l'erreur centralisée tout en libérant la connexion."""
    base, _ = base_initialisation
    cible = base.do_select if etape == "lecture" else base.do_insert_si_vide
    cible.side_effect = DatabaseError("DETAIL_INTERNE")
    with app.test_request_context("/", method="POST", data=donnees):
        with pytest.raises(DatabaseError):
            Index(configuration).execute()
    base.close.assert_called_once()


@pytest.mark.parametrize("url", ["/", "/index", "/?page=index"])
def test_accueil_vide(routeur: ModuleType, base_initialisation: tuple[Mock, Mock], url: str) -> None:
    """Affiche réellement les quatre champs sans effectuer d'écriture."""
    reponse = routeur.app.test_client().get(url)
    assert reponse.status_code == 200
    for champ in ("pseudo_utilisateur", "email_utilisateur", "mdp_utilisateur", "confirmation_mdp"):
        assert 'name="' + champ + '"' in reponse.text
    base_initialisation[0].do_insert_si_vide.assert_not_called()


def test_formulaire_invalide_sans_fuite(routeur: ModuleType, base_initialisation: tuple[Mock, Mock], donnees: Any) -> None:
    """Conserve le pseudo mais ne réaffiche pas le mot de passe après une erreur."""
    donnees.update(mdp_utilisateur="SECRET_NON_REFLETE", confirmation_mdp="different")
    reponse = routeur.app.test_client().post("/index", data=donnees)
    assert reponse.status_code == 200
    assert "ne correspondent pas" in reponse.text
    assert 'value="Stagiaire"' in reponse.text
    assert "SECRET_NON_REFLETE" not in reponse.text
    base_initialisation[0].do_insert_si_vide.assert_not_called()


def test_redirection_et_actualisation(routeur: ModuleType, base_initialisation: tuple[Mock, Mock], donnees: Any) -> None:
    """Le POST aboutit à un GET de connexion sans seconde insertion."""
    client = routeur.app.test_client()
    reponse = client.post("/index", data=donnees)
    assert reponse.status_code == 303
    assert reponse.location.endswith("/login")
    assert client.get(reponse.location).status_code == 200
    assert client.get(reponse.location).status_code == 200
    base_initialisation[0].do_insert_si_vide.assert_called_once()
    with client.session_transaction() as session:
        assert "user_id" not in session


@pytest.mark.parametrize("jeton", [None, "invalide"])
def test_csrf_refuse(routeur: ModuleType, base_initialisation: tuple[Mock, Mock], donnees: Any, jeton: str | None) -> None:
    """Refuse un POST sans jeton valide avant tout accès SQL."""
    routeur.app.config["WTF_CSRF_ENABLED"] = True
    if jeton is not None:
        donnees["csrf_token"] = jeton
    reponse = routeur.app.test_client().post("/index", data=donnees)
    assert reponse.status_code == 400
    base_initialisation[1].assert_not_called()


def test_csrf_valide(routeur: ModuleType, base_initialisation: tuple[Mock, Mock], donnees: Any) -> None:
    """Utilise un véritable jeton obtenu depuis le formulaire de l'accueil."""
    routeur.app.config["WTF_CSRF_ENABLED"] = True
    client = routeur.app.test_client()
    page = client.get("/index")
    donnees["csrf_token"] = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.text).group(1)
    assert client.post("/index", data=donnees).status_code == 303


def test_erreur_initialisation_publique(routeur: ModuleType, base_initialisation: tuple[Mock, Mock]) -> None:
    """Une erreur SQL reste du HTML sur l'accueil, même avec Accept JSON."""
    base_initialisation[0].do_select.side_effect = DatabaseError("DETAIL_SQL_PRIVE")
    reponse = routeur.app.test_client().get("/index", headers={"Accept": "application/json"})
    assert reponse.status_code == 500
    assert not reponse.is_json
    assert "DETAIL_SQL_PRIVE" not in reponse.text
    base_initialisation[0].close.assert_called_once()


def test_redirection_generique_et_json(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """Une autre page HTML peut rediriger ; une action JSON reste en JSON."""
    from Controllers.public.login import Login
    from Controllers.private.ListeFilm import ListeFilm
    monkeypatch.setattr(Login, "execute", lambda self, args: ({"redirect_page": "index"}, None))
    client = routeur.app.test_client()
    reponse = client.get("/login")
    assert reponse.status_code == 303 and reponse.location.endswith("/index")
    with client.session_transaction() as session:
        session["user_id"] = 1
    monkeypatch.setattr(ListeFilm, "execute", lambda self, args: ({"redirect_page": "index"}, None))
    reponse = client.post("/ListeFilm")
    assert reponse.status_code == 200 and reponse.json == {"redirect_page": "index"}
