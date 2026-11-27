"""Tests TMDB : appels HTTP simulés, aucun secret ni accès à une base réelle."""

from typing import Any
from collections.abc import Callable
from types import ModuleType
from flask import Flask

from datetime import date
from importlib import import_module
from pathlib import Path
from unittest.mock import MagicMock, Mock
import logging

import pytest
import requests

from API.TMDB.TmdbClient import TmdbClient, TmdbError
from API.TMDB.RechercheTmdb import RechercheTmdb
from API.TMDB.DetailTmdb import DetailTmdb
from Framework.GestionErreurs import gerer_erreur_api

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def interdire_tmdb_reel(monkeypatch: pytest.MonkeyPatch) -> None:
    """Interdit toute sortie HTTP pendant ces tests."""
    monkeypatch.setattr(requests.sessions.Session, "request", Mock(
        side_effect=AssertionError("Appel HTTP réel interdit.")))


@pytest.fixture
def http(monkeypatch: pytest.MonkeyPatch) -> tuple[Mock, MagicMock]:
    """Simule une réponse requests et conserve les arguments transmis."""
    reponse = MagicMock()
    reponse.status_code = 200
    reponse.__enter__.return_value = reponse
    appel = Mock(return_value=reponse)
    monkeypatch.setattr(requests, "get", appel)
    return appel, reponse


@pytest.fixture
def client_tmdb() -> TmdbClient:
    """Fournit une clé factice qui ne provient jamais du fichier .env."""
    return TmdbClient({
        "TMDB_API_URL": "https://api.themoviedb.org/3",
        "TMDB_API_KEY": "cle-factice",
    })

@pytest.fixture
def film_tmdb() -> dict[str, Any]:
    """Fournit les champs utiles d'une fiche TMDB."""
    return {
        "id": 42, "title": "Un film", "original_title": "A movie",
        "release_date": "2024-02-29", "overview": "Un résumé.",
        "poster_path": "/abc123.jpg", "genres": [{"name": "Comédie"}],
        "runtime": 100, "vote_average": 7.5, "vote_count": 12,
    }


def test_recherche_et_authentification_cle(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient, film_tmdb: dict[str, Any]) -> None:
    """Vérifie la recherche, le délai, la langue et les données filtrées."""
    appel, reponse = http
    reponse.json.return_value = {"results": [film_tmdb], "total_pages": 3}
    resultat = client_tmdb.rechercher_film(" Un film ", 2)
    args, kwargs = appel.call_args
    assert args == ("https://api.themoviedb.org/3/search/movie",)
    assert kwargs["params"] == {
        "query": "Un film", "page": 2, "include_adult": "false",
        "language": "fr-FR", "api_key": "cle-factice",
    }
    assert kwargs["timeout"] == (3, 8)
    assert kwargs["allow_redirects"] is False
    assert resultat["page"] == 2
    assert resultat["total_pages"] == 3
    assert resultat["results"][0]["id_tmdb"] == 42
    assert resultat["results"][0]["affiche_url"] == "https://image.tmdb.org/t/p/w500/abc123.jpg"
    reponse.__exit__.assert_called_once()


def test_jeton_prioritaire(http: tuple[Mock, MagicMock]) -> None:
    """Ne transmet pas la clé dans l'URL lorsque le jeton est disponible."""
    appel, reponse = http
    reponse.json.return_value = {"results": [], "total_pages": 0}
    client = TmdbClient({
        "TMDB_API_URL": "https://api.themoviedb.org/3",
        "TMDB_API_JETON": "jeton-factice",
        "TMDB_API_KEY": "autre",
        "TMDB_LANGUAGE": "en-US",
    })
    assert client.rechercher_film("Film")["results"] == []
    kwargs = appel.call_args.kwargs
    assert kwargs["headers"]["Authorization"] == "Bearer jeton-factice"
    assert "api_key" not in kwargs["params"]
    assert kwargs["params"]["language"] == "en-US"


def test_configuration_absente() -> None:
    """Signale une configuration manquante uniquement à l'utilisation de TMDB."""
    with pytest.raises(TmdbError, match="configuration"):
        TmdbClient({})


def test_titre_vide_sans_http(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient) -> None:
    """Évite une recherche inutile pour un titre vide."""
    assert client_tmdb.rechercher_film(" ")["results"] == []
    http[0].assert_not_called()


@pytest.mark.parametrize("statut,code", [
    (401, "authentification"), (403, "authentification"), (404, "introuvable"),
    (429, "limite"), (500, "indisponible"), (503, "indisponible"),
    (302, "reponse"), (400, "reponse"),
])
def test_statuts_tmdb(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient, statut: int, code: str) -> None:
    """Traduit les erreurs HTTP en codes sans divulguer la réponse brute."""
    http[1].status_code = statut
    with pytest.raises(TmdbError) as erreur:
        client_tmdb.rechercher_film("Film")
    assert erreur.value.code == code


@pytest.mark.parametrize("exception,code", [
    (requests.Timeout("https://tmdb?api_key=SECRET"), "delai"),
    (requests.ConnectionError("https://tmdb?api_key=SECRET"), "reseau"),
])
def test_exception_reseau_masquee(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient, exception: Any, code: str) -> None:
    """Masque les exceptions requests susceptibles de contenir une clé."""
    http[0].side_effect = exception
    with pytest.raises(TmdbError) as erreur:
        client_tmdb.rechercher_film("Film")
    assert str(erreur.value) == code
    assert erreur.value.__suppress_context__ is True


@pytest.mark.parametrize("donnees", [
    [], None, {"success": False}, {}, {"results": "invalide"},
    {"results": [{"id": "42"}]}, {"results": [None]},
    {"results": [], "total_pages": -1},
])
def test_reponse_invalide(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient, donnees: Any) -> None:
    """Refuse les structures inattendues sans erreur Python exposée au client."""
    http[1].json.return_value = donnees
    with pytest.raises(TmdbError, match="reponse"):
        client_tmdb.rechercher_film("Film")


def test_json_invalide(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient) -> None:
    """Gère une réponse non JSON."""
    http[1].json.side_effect = ValueError("contenu externe")
    with pytest.raises(TmdbError, match="reponse"):
        client_tmdb.rechercher_film("Film")


def test_details(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient, film_tmdb: dict[str, Any]) -> None:
    """Vérifie les détails et l'URL publique construite côté serveur."""
    http[1].json.return_value = film_tmdb
    resultat = client_tmdb.obtenir_details(42)
    assert resultat["genres"] == ["Comédie"]
    assert resultat["duree"] == 100
    assert resultat["note"] == 7.5
    assert resultat["url_tmdb"] == "https://www.themoviedb.org/movie/42"
    assert http[0].call_args.args[0].endswith("/movie/42")


def test_details_champs_facultatifs(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient) -> None:
    """Accepte les films sans affiche, résumé, date ou genres."""
    http[1].json.return_value = {"id": 42}
    resultat = client_tmdb.obtenir_details(42)
    assert resultat["affiche_url"] is None
    assert resultat["resume"] == ""
    assert resultat["genres"] == []
    assert resultat["duree"] is None


@pytest.mark.parametrize("chemin", [None, "", "//evil.test/a.jpg", "/../a.jpg", "/a.jpg?x=1", "javascript:alert(1)"])
def test_images_non_autorisees(chemin: Any) -> None:
    """N'autorise pas de domaine ni de chemin d'image arbitraire."""
    assert TmdbClient._affiche(chemin) is None


def test_detail_identifiant_incoherent(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient) -> None:
    """Refuse une fiche dont l'identifiant diffère de celui demandé."""
    http[1].json.return_value = {"id": 43}
    with pytest.raises(TmdbError, match="reponse"):
        client_tmdb.obtenir_details(42)


def test_pagination_limitee(http: tuple[Mock, MagicMock], client_tmdb: TmdbClient) -> None:
    """Limite la navigation aux 500 pages acceptées par TMDB."""
    http[1].json.return_value = {"results": [], "total_pages": 800}
    assert client_tmdb.rechercher_film("Film")["total_pages"] == 500


@pytest.fixture
def base_tmdb(monkeypatch: pytest.MonkeyPatch) -> tuple[Mock, Mock]:
    """Simule uniquement la lecture du film local."""
    module = import_module("API.TMDB.RechercheTmdb")
    base = Mock()
    base.do_select.return_value = [{
        "id_film": 9, "titre_film": "Titre local", "date_film": date(1983, 1, 15),
    }]
    fabrique = Mock(return_value=base)
    monkeypatch.setattr(module.DatabaseFactory, "create", fabrique)
    return base, fabrique


def test_recherche_lecture_locale(app: Flask, configuration: dict[str, str], base_tmdb: tuple[Mock, Mock], monkeypatch: pytest.MonkeyPatch) -> None:
    """Lit le bon SQL selon le pilote et ferme la connexion avant l'appel TMDB."""
    module = import_module("API.TMDB.RechercheTmdb")
    client = Mock()
    client.rechercher_film.return_value = {"results": [], "page": 1, "total_pages": 0}
    monkeypatch.setattr(module, "TmdbClient", Mock(return_value=client))
    with app.test_request_context("/", method="POST", data={"id_film": "9", "titre_film": "Titre falsifié"}):
        resultat, form = RechercheTmdb(configuration).execute()
    assert not form.errors
    base_tmdb[0].do_select.assert_called_once_with(configuration["DB_DRIVER"] + "/select_film_tmdb.sql", (9,))
    base_tmdb[0].close.assert_called_once()
    client.rechercher_film.assert_called_once_with("Titre local", 1)
    assert resultat["film_local"]["annee"] == "1983"
    base_tmdb[0].do_exec.assert_not_called()


@pytest.mark.parametrize("donnees", [{}, {"id_film": "0"}, {"id_film": "abc"}, {"id_film": "1", "page_tmdb": "501"}])
def test_recherche_validation(app: Flask, configuration: dict[str, str], base_tmdb: tuple[Mock, Mock], donnees: Any) -> None:
    """Rejette les paramètres invalides avant d'ouvrir la base."""
    with app.test_request_context("/", method="POST", data=donnees):
        resultat, form = RechercheTmdb(configuration).execute()
    assert form.errors
    assert resultat == {}
    base_tmdb[1].assert_not_called()


def test_fermeture_base_si_erreur(app: Flask, configuration: dict[str, str], base_tmdb: tuple[Mock, Mock], Error: type[Exception]) -> None:
    """Ferme la connexion même si la lecture SQL échoue."""
    base_tmdb[0].do_select.side_effect = Error("erreur simulée")
    with app.test_request_context("/", method="POST", data={"id_film": "9"}):
        with pytest.raises(Error):
            RechercheTmdb(configuration).execute()
    base_tmdb[0].close.assert_called_once()


def test_film_local_absent(app: Flask, configuration: dict[str, str], base_tmdb: tuple[Mock, Mock]) -> None:
    """Retourne 404 si le film a été supprimé depuis le chargement du tableau."""
    from werkzeug.exceptions import NotFound
    base_tmdb[0].do_select.return_value = []
    with app.test_request_context("/", method="POST", data={"id_film": "9"}):
        with pytest.raises(NotFound):
            RechercheTmdb(configuration).execute()
    base_tmdb[0].close.assert_called_once()


@pytest.mark.parametrize("identifiant", ["", "0", "-1", "x", "2147483648"])
def test_validation_detail(app: Flask, configuration: dict[str, str], identifiant: str) -> None:
    """Refuse les identifiants TMDB invalides avant tout appel HTTP."""
    with app.test_request_context("/", method="POST", data={"id_tmdb": identifiant}):
        resultat, form = DetailTmdb(configuration).execute()
    assert resultat == {}
    assert "id_tmdb" in form.errors


@pytest.mark.parametrize("route", ["RechercheTmdb", "DetailTmdb"])
def test_routes_privees(routeur: ModuleType, route: str) -> None:
    """Exige une session et refuse GET pour les deux contrôleurs."""
    client = routeur.app.test_client()
    assert client.post("/" + route, headers={"Accept": "application/json"}).status_code == 401
    with client.session_transaction() as session:
        session["user_id"] = 1
    reponse = client.get("/" + route)
    assert reponse.status_code == 405
    assert reponse.is_json
    assert "POST" in reponse.headers["Allow"]


@pytest.mark.parametrize("route", ["RechercheTmdb", "DetailTmdb"])
def test_routes_csrf(charger_routeur: Callable[..., ModuleType], route: str) -> None:
    """Conserve le contrôle CSRF global pour les nouveaux appels Ajax."""
    application = charger_routeur().app
    client = application.test_client()
    with client.session_transaction() as session:
        session["user_id"] = 1
    reponse = client.post("/" + route, headers={"Accept": "application/json"})
    assert reponse.status_code == 400
    assert "error_message" in reponse.json


def test_route_recherche_json(routeur: ModuleType, base_tmdb: tuple[Mock, Mock], monkeypatch: pytest.MonkeyPatch) -> None:
    """Teste le contrat JSON complet via le routeur existant."""
    module = import_module("API.TMDB.RechercheTmdb")
    client_tmdb = Mock()
    client_tmdb.rechercher_film.return_value = {"results": [], "page": 1, "total_pages": 0}
    monkeypatch.setattr(module, "TmdbClient", Mock(return_value=client_tmdb))
    client = routeur.app.test_client()
    with client.session_transaction() as session:
        session["user_id"] = 1
    reponse = client.post("/RechercheTmdb", data={"id_film": 9})
    assert reponse.status_code == 200
    assert reponse.json["film_local"]["id_film"] == 9


def test_route_detail_json(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """Teste le détail et les erreurs de formulaire à travers Flask."""
    module = import_module("API.TMDB.DetailTmdb")
    client_tmdb = Mock()
    client_tmdb.obtenir_details.return_value = {"id_tmdb": 42}
    monkeypatch.setattr(module, "TmdbClient", Mock(return_value=client_tmdb))
    client = routeur.app.test_client()
    with client.session_transaction() as session:
        session["user_id"] = 1
    assert client.post("/DetailTmdb", data={"id_tmdb": "x"}).status_code == 400
    reponse = client.post("/DetailTmdb", data={"id_tmdb": "42"})
    assert reponse.json == {"film": {"id_tmdb": 42}}
    client_tmdb.obtenir_details.assert_called_once_with(42)


@pytest.mark.parametrize("code,statut", [
    ("configuration", 503), ("authentification", 503), ("introuvable", 404),
    ("limite", 503), ("indisponible", 503), ("reseau", 503),
    ("delai", 504), ("reponse", 502),
])
def test_erreur_tmdb_centralisee(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, code: str, statut: int) -> None:
    """Vérifie le statut public et l'absence de secrets dans les journaux."""
    module = import_module("API.TMDB.DetailTmdb")
    def echouer(config: Any) -> None:
        try:
            raise requests.ConnectionError("api_key=SECRET")
        except requests.RequestException:
            raise TmdbError(code) from None
    monkeypatch.setattr(module, "TmdbClient", echouer)
    client = routeur.app.test_client()
    with client.session_transaction() as session:
        session["user_id"] = 1
    with caplog.at_level(logging.WARNING):
        reponse = client.post("/DetailTmdb", data={"id_tmdb": "42"})
    assert reponse.status_code == statut
    assert "error_message" in reponse.json
    assert "SECRET" not in reponse.get_data(as_text=True)
    assert "SECRET" not in caplog.text
    assert code in caplog.text


def test_erreur_tmdb_html(routeur: ModuleType) -> None:
    """Préserve une réponse HTML lorsque le contexte ne demande pas de JSON."""
    with routeur.app.test_request_context("/", headers={"Accept": "text/html"}):
        corps, statut = gerer_erreur_api(TmdbError("delai"))
    assert statut == 504
    assert "<html" in corps.lower()


def test_modale_et_requetes_sql(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie le rendu de la modale et les requêtes paramétrées des deux moteurs."""
    module = import_module("Controllers.private.GestionFilm")
    with routeur.app.test_request_context("/"):
        controleur = module.GestionFilm(routeur.CONFIG_ENV)
        resultat, form = controleur.execute({})
        from flask import render_template
        html = render_template("GestionFilm.html", results=resultat, form=form)
    assert 'id="tmdb-modal"' in html
    assert "not endorsed or certified by TMDB" in html
    for moteur in ("mysql", "postgresql"):
        sql = (RACINE / moteur / "select_film_tmdb.sql").read_text(encoding="utf-8-sig")
        assert "WHERE id_film = %s" in sql

@pytest.mark.parametrize("accept", ["application/json", "text/html"])
def test_autre_api_sans_modification_du_routeur(routeur: ModuleType, accept: str, caplog: pytest.LogCaptureFixture) -> None:
    """Une nouvelle API est prise en charge via la classe commune uniquement."""
    from Framework.ApiError import ApiError

    class AutreApiError(ApiError):
        """Spécialise le message public sans modifier le gestionnaire central."""
        MESSAGES = {**ApiError.MESSAGES, "delai": (504, "Service de test trop lent.")}

    @routeur.app.route("/test-autre-api")
    def autre_api() -> None:
        try:
            raise RuntimeError("SECRET-FOURNISSEUR")
        except RuntimeError:
            raise AutreApiError("delai") from None

    with caplog.at_level(logging.WARNING):
        reponse = routeur.app.test_client().get(
            "/test-autre-api", headers={"Accept": accept}
        )
    assert reponse.status_code == 504
    assert reponse.is_json == (accept == "application/json")
    assert "Service de test trop lent." in reponse.get_data(as_text=True)
    assert "SECRET-FOURNISSEUR" not in caplog.text
    assert "SECRET-FOURNISSEUR" not in reponse.get_data(as_text=True)


def test_api_code_inconnu_masque() -> None:
    """Un code non prévu est remplacé par une erreur publique générique."""
    from Framework.ApiError import ApiError
    erreur = ApiError("URL-AVEC-SECRET")
    assert erreur.code == "reponse"
    assert erreur.statut == 502
    assert "SECRET" not in str(erreur)
    assert issubclass(TmdbError, ApiError)
