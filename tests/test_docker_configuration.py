"""Verifie les adaptations de configuration reservees a Docker."""

from pathlib import Path

import pytest
from Framework.Config import Config


@pytest.mark.parametrize("driver,host,port", [
    ("mysql", "mysql", "3306"),
    ("postgresql", "postgres", "5432"),
])
def test_adresses_internes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                          driver: str, host: str, port: str) -> None:
    """Le mode Docker remplace les adresses locales sans modifier le fichier."""
    fichier = tmp_path / ".env"
    contenu = f"DB_DRIVER={driver}\nCOMPOSE_PROFILES={driver}\nHOST=localhost\nPORT=3308\nDEBUG=True\nPASSWORD=secret-test\n"
    fichier.write_text(contenu, encoding="utf-8")
    monkeypatch.setenv("CINEMA_DOCKER", "1")
    config = Config(fichier)
    assert config["HOST"] == host
    assert config["PORT"] == port
    assert config["DEBUG"] == "False"
    assert config["PASSWORD"] == "secret-test"
    assert fichier.read_text(encoding="utf-8") == contenu


def test_moteur_invalide(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Refuse une configuration Docker sans moteur pris en charge."""
    fichier = tmp_path / ".env"
    fichier.write_text("DB_DRIVER=sqlite", encoding="utf-8")
    monkeypatch.setenv("CINEMA_DOCKER", "1")
    with pytest.raises(ValueError, match="DB_DRIVER"):
        Config(fichier)
