"""Tests de validation du formulaire de suppression d'un film."""

# Importe les outils de test.
import pytest

# Importe Flask pour créer une application réservée aux tests.
from flask import Flask

# Importe le formulaire à vérifier.
from Controllers.private.FilmForm import SupprFilmForm


@pytest.fixture
def app() -> Flask:
    """Crée une application minimale pour tester les formulaires."""

    # Crée une application indépendante de l'application principale.
    application = Flask(__name__)

    # Configure les tests sans protection CSRF pour isoler la validation des champs.
    application.config.update(
        TESTING=True,
        SECRET_KEY="cle-reservee-aux-tests",
        WTF_CSRF_ENABLED=False,
    )

    # Fournit l'application aux tests.
    return application


def test_identifiant_valide(app: Flask) -> None:
    """Accepte un identifiant entier positif."""

    # Simule une requête POST contenant un identifiant valide.
    with app.test_request_context("/", method="POST", data={"id_film": "53"}):
        # Construit le formulaire à partir de la requête.
        form = SupprFilmForm()

        # Vérifie que le formulaire est accepté.
        assert form.validate_on_submit() is True

        # Vérifie que la valeur reçue a été convertie en entier.
        assert form.id_film.data == 53


@pytest.mark.parametrize("identifiant", ["", "abc", "0", "-1", "1.5"])
def test_identifiant_invalide(app: Flask, identifiant: str) -> None:
    """Refuse les identifiants vides, non entiers ou non positifs."""

    # Simule une requête POST pour chaque valeur incorrecte.
    with app.test_request_context(
        "/", method="POST", data={"id_film": identifiant}):
        # Construit le formulaire à partir de la requête.
        form = SupprFilmForm()

        # Vérifie que le formulaire est refusé.
        assert form.validate_on_submit() is False

        # Vérifie que l'erreur concerne bien l'identifiant.
        assert "id_film" in form.errors