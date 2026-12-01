"""Teste le circuit privé de génération, avec CSRF et fichiers isolés."""

from pathlib import Path
from types import ModuleType
from unittest.mock import Mock
import re
import shutil

import pytest
import generer_catalogue as catalogue
from Controllers.private import GenererSite as controleur


@pytest.fixture
def export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, configuration: dict[str, str]) -> tuple[Path, Mock]:
    """Prépare les vrais templates et un accès SQL simulé pour le générateur."""
    origine = Path(__file__).resolve().parents[1]
    for dossier in ("templates/catalogue", "static/catalogue"):
        shutil.copytree(origine / dossier, tmp_path / dossier)
    monkeypatch.setattr(catalogue, "RACINE_PROJET", tmp_path)
    monkeypatch.setattr(catalogue, "Config", Mock(return_value=configuration))
    base = Mock()
    base.do_select.return_value = []
    monkeypatch.setattr(catalogue.DatabaseFactory, "create", Mock(return_value=base))
    return tmp_path, base


def connecter(routeur: ModuleType):
    """Simule une session valide sans passer par une base utilisateurs."""
    client = routeur.app.test_client()
    with client.session_transaction() as session:
        session.update(user_id=1, pseudo_utilisateur="Test")
    return client


def test_visiteur_refuse(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    generation = Mock()
    monkeypatch.setattr(controleur, "generer_catalogue", generation)
    response = routeur.app.test_client().post("/GenererSite", headers={"Accept": "application/json"})
    assert response.status_code == 401 and response.is_json
    generation.assert_not_called()


def test_get_refuse(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    generation = Mock()
    monkeypatch.setattr(controleur, "generer_catalogue", generation)
    response = connecter(routeur).get("/GenererSite")
    assert response.status_code == 405
    assert response.headers["Allow"] == "POST"
    generation.assert_not_called()


@pytest.mark.parametrize("jeton", [None, "faux"])
def test_csrf_refuse(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch, jeton: str | None) -> None:
    routeur.app.config["WTF_CSRF_ENABLED"] = True
    generation = Mock()
    monkeypatch.setattr(controleur, "generer_catalogue", generation)
    donnees = {} if jeton is None else {"csrf_token": jeton}
    response = connecter(routeur).post("/GenererSite", data=donnees, headers={"Accept": "application/json"})
    assert response.status_code == 400 and response.is_json
    generation.assert_not_called()


def test_circuit_complet_et_evolutions(routeur: ModuleType, export) -> None:
    """Le bouton et son jeton permettent l'export vide, l'ajout, la modification et la suppression."""
    racine, base = export
    routeur.app.config["WTF_CSRF_ENABLED"] = True
    client = connecter(routeur)
    page = client.get("/GestionFilm")
    assert 'id="form-generer-site"' in page.text
    assert 'Générer mon site' in page.text
    formulaire = re.search(r'<form id="form-generer-site"[\s\S]*?</form>', page.text).group(0)
    jeton = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', formulaire).group(1)
    for films,attendu in [([], "Aucun film"),
                           ([{"id_film": 1, "titre_film": "Ajout"}], "Ajout"),
                           ([{"id_film": 1, "titre_film": "Modification"}], "Modification"),
                           ([], "Aucun film")]:
        base.do_select.return_value = films
        response = client.post("/GenererSite", data={"csrf_token": jeton}, headers={"Accept": "application/json"})
        assert response.status_code == 200
        assert response.json == {"nb_films": len(films)}
        html = (racine / "dist/index.html").read_text(encoding="utf-8")
        assert attendu in html
        if attendu != "Ajout":
            assert "Ajout" not in html
    assert base.close.call_count == 4


def test_erreur_journalisee(routeur: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(controleur, "generer_catalogue", Mock(side_effect=PermissionError("DETAIL_TECHNIQUE_TEST")))
    response = connecter(routeur).post("/GenererSite")
    assert response.status_code == 500 and response.is_json
    assert response.json["error_message"]
    assert "DETAIL_TECHNIQUE_TEST" not in response.text
    journal = (routeur.dossier_logs_test / "app.log").read_text(encoding="utf-8")
    assert journal.count("DETAIL_TECHNIQUE_TEST") == 1


def test_verrou_commun_terminal_interface(routeur: ModuleType, export) -> None:
    racine, _ = export
    (racine / "dist/.generation-en-cours").mkdir(parents=True)
    (racine / "dist/index.html").write_text("Ancien export", encoding="utf-8")
    response = connecter(routeur).post("/GenererSite")
    assert response.status_code == 500
    assert (racine / "dist/index.html").read_text() == "Ancien export"
    assert (racine / "dist/.generation-en-cours").is_dir()
    assert catalogue.main() == 1


def test_terminal_toujours_utilisable(export, capsys) -> None:
    racine, base = export
    base.do_select.return_value = [{"id_film": 1, "titre_film": "Terminal"}]
    assert catalogue.main() == 0
    assert "1 film(s)" in capsys.readouterr().out
    assert "Terminal" in (racine / "dist/index.html").read_text()


def test_bouton_absent_page_publique(routeur: ModuleType) -> None:
    page = routeur.app.test_client().get("/login")
    assert 'id="form-generer-site"' not in page.text


def test_apercu_catalogue(routeur: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """L'aperçu protège la session, sert les ressources et refuse les autres fichiers."""
    from Controllers.private import ConsulterCatalogue
    monkeypatch.setattr(ConsulterCatalogue, "RACINE_PROJET", tmp_path)
    dossier = tmp_path / "dist"
    (dossier / "assets/images").mkdir(parents=True)
    for fichier, contenu in [("index.html", "Catalogue"), ("assets/catalogue.css", "body {}"),
                              ("assets/images/sans-affiche.svg", "<svg/>"), ("secret.txt", "secret")]:
        (dossier / fichier).write_text(contenu, encoding="utf-8")
    assert routeur.app.test_client().get("/catalogue/index.html").status_code == 302
    client = connecter(routeur)
    for fichier in ["index.html", "assets/catalogue.css", "assets/images/sans-affiche.svg"]:
        response = client.get("/catalogue/" + fichier)
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
    for fichier in ["secret.txt", "../.env", "assets/images/../../secret.txt", "assets/images/absent.png"]:
        assert client.get("/catalogue/" + fichier).status_code == 404
    (tmp_path / "externe.png").write_bytes(b"secret")
    (dossier / "assets/images/lien.png").symlink_to(tmp_path / "externe.png")
    assert client.get("/catalogue/assets/images/lien.png").status_code == 404


def test_lien_apercu_onglet_nomme(routeur: ModuleType) -> None:
    page = connecter(routeur).get("/GestionFilm")
    assert 'href="/catalogue/index.html"' in page.text
    assert 'target="target_catalogue" hidden' in page.text


def test_points_entree_local_et_gunicorn(monkeypatch: pytest.MonkeyPatch) -> None:
    """Les deux lancements enregistrent le Blueprint sur la même application."""
    import runpy
    import sys
    from flask import Flask

    racine = Path(__file__).resolve().parents[1]
    noyau = ModuleType("Framework.Route")
    noyau.app = Flask("test_entree")
    noyau.CONFIG_ENV = {"PAGE_LOGIN": "connexion_personnalisee"}
    monkeypatch.setitem(sys.modules, "Framework.Route", noyau)
    demarrer = Mock()
    monkeypatch.setattr(noyau.app, "run", demarrer)
    # Exécuter le vrai point d'entrée local, sans démarrer de serveur réseau.
    runpy.run_path(str(racine / "app.py"), run_name="__main__")
    demarrer.assert_called_once()
    assert "catalogue" in noyau.app.blueprints
    assert noyau.app.config["PAGE_LOGIN"] == "connexion_personnalisee"
    regles = [regle.rule for regle in noyau.app.url_map.iter_rules()]
    assert regles.count("/catalogue/<path:fichier>") == 1

    # Gunicorn charge docker_app, qui importe le même point d'entrée app.py.
    noyau.app = Flask("test_gunicorn")
    monkeypatch.delitem(sys.modules, "app", raising=False)
    try:
        wsgi = runpy.run_path(str(racine / "docker_app.py"))
        assert wsgi["app"] is noyau.app
        assert "catalogue" in noyau.app.blueprints
        regles = [regle.rule for regle in noyau.app.url_map.iter_rules()]
        assert regles.count("/catalogue/<path:fichier>") == 1
    finally:
        sys.modules.pop("app", None)
