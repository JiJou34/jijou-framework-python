"""Chargement de configurations factices sans lire le vrai fichier .env."""

from pathlib import Path
import pytest
from Framework.Config import Config

def test_configuration(tmp_path: Path) -> None:
    """Prend en charge les espaces, les accents, le BOM et les signes égal."""
    fichier = tmp_path / "configuration.env"
    fichier.write_text(" PORT = 3308 \nNOM=cinéma\nSECRET=a=b=c\nVIDE=", encoding="utf-8-sig")
    config = Config(fichier)
    assert config["PORT"] == "3308"
    assert config["NOM"] == "cinéma"
    assert config["SECRET"] == "a=b=c"
    assert config["VIDE"] == ""
    with pytest.raises(KeyError):
        config["ABSENT"]

def test_fichier_absent(tmp_path: Path) -> None:
    """Signale un fichier de configuration absent."""
    with pytest.raises(FileNotFoundError):
        Config(tmp_path / "absent.env")


def test_commentaires_et_lignes_vides(tmp_path: Path) -> None:
    """Ignore les commentaires complets sans tronquer les valeurs contenant # ou =."""
    fichier = tmp_path / "commentaires.env"
    fichier.write_text(
        "\n  \t\n# Commentaire\n  # CLE=ignoree\n"
        "NOM=cinema\nSECRET=a#b=c\nVIDE=\n",
        encoding="utf-8-sig",
    )
    config = Config(fichier)
    assert config.CONFIG_ENV == {"NOM": "cinema", "SECRET": "a#b=c", "VIDE": "",
                               "APP_ENV": "production", "INITIALISATION_AUTORISEE": "false"}


def test_utilisateur_systeme_distinct(tmp_path, monkeypatch) -> None:
    """USER du système ne remplace jamais l'identifiant SQL DB_USER."""
    from Framework.Config import Config
    monkeypatch.setenv("USER", "compte_linux")
    fichier = tmp_path / ".env"
    fichier.write_text("DB_USER=compte_sql\n", encoding="utf-8")
    assert Config(fichier)["DB_USER"] == "compte_sql"
