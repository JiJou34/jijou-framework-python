"""Vérifie l'export public avec une base simulée et des fichiers temporaires."""

from datetime import date
from pathlib import Path
import shutil
from unittest.mock import Mock

import pytest
import generer_catalogue as catalogue


@pytest.fixture
def projet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Mock]:
    """Isole les fichiers de sortie et réutilise les vrais template et ressources."""
    origine = Path(__file__).resolve().parents[1]
    for dossier in ("templates/catalogue", "static/catalogue"):
        shutil.copytree(origine / dossier, tmp_path / dossier)
    monkeypatch.setattr(catalogue, "RACINE_PROJET", tmp_path)
    monkeypatch.setattr(catalogue, "Config", Mock(return_value={"DB_DRIVER": "mysql"}))
    base = Mock()
    base.do_select.return_value = []
    monkeypatch.setattr(catalogue.DatabaseFactory, "create", Mock(return_value=base))
    return tmp_path, base


@pytest.mark.parametrize("driver", ["mysql", "postgresql"])
def test_lecture_et_fermeture(projet, driver: str) -> None:
    _, base = projet
    base.do_select.return_value = [{"id_film": 3}]
    assert catalogue.lire_films({"DB_DRIVER": driver}) == [{"id_film": 3}]
    base.do_select.assert_called_once_with(driver + "/select_catalogue.sql", ())
    base.close.assert_called_once()


def test_erreur_sql_preserve_export(projet) -> None:
    racine, base = projet
    (racine / "dist").mkdir()
    (racine / "dist/index.html").write_text("Ancien catalogue", encoding="utf-8")
    base.do_select.side_effect = RuntimeError("secret-SQL")
    with pytest.raises(RuntimeError):
        catalogue.generer_catalogue()
    base.close.assert_called_once()
    assert (racine / "dist/index.html").read_text() == "Ancien catalogue"


def test_catalogue_vide(projet) -> None:
    racine, _ = projet
    assert catalogue.generer_catalogue() == 0
    html = (racine / "dist/index.html").read_text(encoding="utf-8")
    assert "Aucun film" in html
    assert 'href="assets/catalogue.css"' in html
    assert (racine / "dist/assets/images/sans-affiche.svg").is_file()


def test_export_limite_echappement_et_dates(projet) -> None:
    racine, base = projet
    base.do_select.return_value = [
        {"id_film": 1, "titre_film": '<script>alert("XSS")</script> Cinéma',
         "date_film": date(2024, 2, 29), "duree_film": 0,
         "email_utilisateur": "PRIVE", "PASSWORD": "SECRET"},
        {"id_film": 2, "titre_film": None, "date_film": None, "duree_film": None},
    ]
    assert catalogue.generer_catalogue() == 2
    html = (racine / "dist/index.html").read_text(encoding="utf-8")
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "29/02/2024" in html and "0 min" in html
    assert "non renseignée" in html and "Titre non renseigné" in html
    assert "PRIVE" not in html and "SECRET" not in html
    assert "url_for" not in html and "csrf" not in html
    assert sorted(p.relative_to(racine / "dist").as_posix() for p in (racine / "dist").rglob('*') if p.is_file()) == [
        'assets/catalogue.css', 'assets/images/sans-affiche.svg', 'index.html']


def test_remplacement_supprime_anciens_fichiers(projet) -> None:
    racine, base = projet
    catalogue.generer_catalogue()
    (racine / "dist/ancien.txt").write_text("ancienne donnée")
    (racine / "dist/assets/images/film-99.jpg").write_bytes(b"ancien")
    catalogue.generer_catalogue()
    assert not (racine / "dist/ancien.txt").exists()
    assert not (racine / "dist/assets/images/film-99.jpg").exists()


def test_erreur_template_preserve_export(projet) -> None:
    racine, _ = projet
    catalogue.generer_catalogue()
    ancien = (racine / "dist/index.html").read_bytes()
    (racine / "templates/catalogue/index.html").write_text("{{ inconnu }}")
    with pytest.raises(Exception):
        catalogue.generer_catalogue()
    assert (racine / "dist/index.html").read_bytes() == ancien
    assert not (racine / "dist/.generation-en-cours").exists()


@pytest.mark.parametrize("chemin", [None, "absente.jpg", "../../../../.env", "fausse.jpg", "image.svg"])
def test_affiche_refusee_ou_absente(projet, chemin: str | None) -> None:
    racine, base = projet
    dossier = racine / "static/images/affiches"
    dossier.mkdir(parents=True)
    (dossier / "fausse.jpg").write_text("MOT_DE_PASSE_PRIVE")
    (dossier / "image.svg").write_text("<svg><script/></svg>")
    base.do_select.return_value = [{"id_film": 5, "titre_film": "Test", "chemin_affiche": chemin}]
    catalogue.generer_catalogue()
    assert not (racine / "dist/assets/images/film-5.jpg").exists()
    assert 'src="assets/images/sans-affiche.svg"' in (racine / "dist/index.html").read_text()


def test_image_locale(projet) -> None:
    racine, base = projet
    dossier = racine / "static/images/affiches"
    dossier.mkdir(parents=True)
    import base64
    image = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")
    (dossier / "affiche.png").write_bytes(image)
    base.do_select.return_value = [{"id_film": 5, "titre_film": "Test", "chemin_affiche": "affiche.png"}]
    catalogue.generer_catalogue()
    assert (racine / "dist/assets/images/film-5.png").read_bytes() == image


def test_liens_symboliques(projet) -> None:
    racine, base = projet
    prive = racine / "prive.jpg"
    prive.write_bytes(b"\xff\xd8\xffSECRET")
    dossier = racine / "static/images/affiches"
    dossier.mkdir(parents=True)
    (dossier / "fuite.jpg").symlink_to(prive)
    base.do_select.return_value = [{"id_film": 1, "chemin_affiche": "fuite.jpg"}]
    catalogue.generer_catalogue()
    assert not (racine / "dist/assets/images/film-1.jpg").exists()
    shutil.rmtree(racine / "dist")
    (racine / "dist").symlink_to(dossier, target_is_directory=True)
    with pytest.raises(ValueError):
        catalogue.generer_catalogue()
    assert prive.is_file()


def test_generation_concurrente_refusee(projet) -> None:
    racine, _ = projet
    (racine / "dist/.generation-en-cours").mkdir(parents=True)
    with pytest.raises(FileExistsError):
        catalogue.generer_catalogue()
    assert (racine / "dist/.generation-en-cours").exists()


def test_erreur_cli_sans_secret(projet, capsys) -> None:
    _, base = projet
    base.do_select.side_effect = RuntimeError("MOT_DE_PASSE_PRIVE")
    assert catalogue.main() == 1
    message = capsys.readouterr()
    assert "MOT_DE_PASSE_PRIVE" not in message.err
    assert "Ne publie pas dist" in message.err


def test_echec_copie_preserve_ancien_catalogue(projet, monkeypatch: pytest.MonkeyPatch) -> None:
    """Une ressource illisible empêche la préparation sans détruire l'ancien export."""
    racine, _ = projet
    catalogue.generer_catalogue()
    ancien = (racine / "dist/index.html").read_bytes()
    monkeypatch.setattr(catalogue.shutil, "copyfile", Mock(side_effect=PermissionError("interdit")))
    with pytest.raises(PermissionError):
        catalogue.generer_catalogue()
    assert (racine / "dist/index.html").read_bytes() == ancien
    assert not (racine / "dist/.generation-en-cours").exists()


def test_marqueur_clone_conserve(projet) -> None:
    """Une génération n'efface pas le marqueur qui garantit dist après clonage."""
    racine, _ = projet
    (racine / "dist").mkdir()
    marqueur = racine / "dist/.gitkeep"
    marqueur.write_text("", encoding="utf-8")
    catalogue.generer_catalogue()
    assert marqueur.is_file()
    assert (racine / "dist/index.html").is_file()
