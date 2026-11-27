"""Validation des films et comportement des contrôleurs sans MySQL."""

from typing import Any
from flask import Flask
from datetime import date
from importlib import import_module
from unittest.mock import Mock
import pytest
from Controllers.private.FilmForm import FilmForm

@pytest.mark.parametrize("duree", ["1", "600"])
def test_film_valide(app: Flask, donnees_film: dict[str, str], duree: Any) -> None:
    """Accepte les limites autorisées et convertit les types."""
    donnees_film["duree_film"] = duree
    with app.test_request_context("/", method="POST", data=donnees_film):
        form = FilmForm()
        assert form.validate_on_submit()
        assert form.date_film.data == date(2024, 2, 29)
        assert form.duree_film.data == int(duree)

@pytest.mark.parametrize("champ,valeur", [
    ("titre_film", ""), ("titre_film", " "), ("titre_film", "x" * 101),
    ("date_film", ""), ("date_film", "2023-02-29"), ("date_film", "29/02/2024"),
    ("duree_film", ""), ("duree_film", "abc"), ("duree_film", "0"),
    ("duree_film", "-1"), ("duree_film", "601"), ("duree_film", "1.5"),
])
def test_film_invalide(app: Flask, donnees_film: dict[str, str], champ: str, valeur: Any) -> None:
    """Refuse chaque champ invalide indépendamment des autres."""
    donnees_film[champ] = valeur
    with app.test_request_context("/", method="POST", data=donnees_film):
        form = FilmForm()
        assert not form.validate_on_submit()
        assert champ in form.errors

@pytest.mark.parametrize("nom,sql,parametres,reponse", [
    ("SaveFilm", "sql/insert_film.sql", ("Un film", date(2024, 2, 29), 120), [{"id": 53}]),
    ("UpdateFilm", "sql/update_film.sql", ("Un film", date(2024, 2, 29), 120, 53), [{"nb": 1}]),
    ("SupprFilm", "sql/delete_film.sql", (53,), [{"nb": 1}]),
])
def test_ecriture_valide(app: Flask, donnees_film: dict[str, str], monkeypatch: pytest.MonkeyPatch, nom: str, sql: str, parametres: Any, reponse: Any, configuration: dict[str, str]) -> None:
    """Transmet les paramètres validés et ferme la connexion."""
    module = import_module("Controllers.private." + nom)
    constructeur = Mock()
    constructeur.return_value.do_exec.return_value = reponse
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    with app.test_request_context("/", method="POST", data=donnees_film):
        resultats, form = getattr(module, nom)(configuration).execute({})
    assert resultats == reponse
    assert not form.errors
    constructeur.return_value.do_exec.assert_called_once_with(configuration["DB_DRIVER"] + "/" + sql.split("/")[-1], parametres)
    constructeur.return_value.close.assert_called_once()

@pytest.mark.parametrize("nom", ["SaveFilm", "UpdateFilm", "SupprFilm"])
@pytest.mark.parametrize("methode", ["GET", "POST"])
def test_aucune_ecriture_sans_formulaire_valide(app: Flask, monkeypatch: pytest.MonkeyPatch, nom: str, methode: str, configuration: dict[str, str]) -> None:
    """Une requête vide ou GET ne doit pas ouvrir de connexion."""
    module = import_module("Controllers.private." + nom)
    constructeur = Mock()
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    with app.test_request_context("/", method=methode):
        _, form = getattr(module, nom)(configuration).execute({})
        assert form is not None
    constructeur.assert_not_called()

@pytest.mark.parametrize("nom", ["SaveFilm", "UpdateFilm", "SupprFilm", "ListeFilm"])
def test_erreur_connexion_mysql(app: Flask, donnees_film: dict[str, str], monkeypatch: pytest.MonkeyPatch, nom: str, Error: type[Exception], configuration: dict[str, str]) -> None:
    """Transforme une erreur de connexion en résultat exploitable."""
    module = import_module("Controllers.private." + nom)
    monkeypatch.setattr(module.DatabaseFactory, "create", Mock(side_effect=Error("Erreur simulée")))
    with app.test_request_context("/", method="POST", data=donnees_film):
        with pytest.raises(Error, match="Erreur"):
            getattr(module, nom)(configuration).execute({})

def test_liste_films(app: Flask, monkeypatch: pytest.MonkeyPatch, configuration: dict[str, str]) -> None:
    """Retourne les lignes trouvées et libère la connexion."""
    module = import_module("Controllers.private.ListeFilm")
    constructeur = Mock()
    constructeur.return_value.do_select.return_value = [{"id_film": 53}]
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    resultats, form = module.ListeFilm(configuration).execute()
    assert resultats == [{"id_film": 53}]
    assert form is None
    constructeur.return_value.do_select.assert_called_once_with(configuration["DB_DRIVER"] + "/select_films.sql", ())
    constructeur.return_value.close.assert_called_once()

def test_gestion_film(app: Flask) -> None:
    """La page de gestion fournit un formulaire vierge sans requête SQL."""
    from Controllers.private.GestionFilm import GestionFilm
    with app.test_request_context("/"):
        resultats, form = GestionFilm({}).execute()
        assert resultats == []
        assert isinstance(form, FilmForm)

@pytest.mark.parametrize("identifiant", ["", "abc", "-1"])
def test_modification_refuse_identifiant_invalide(app: Flask, donnees_film: dict[str, str], monkeypatch: pytest.MonkeyPatch, identifiant: str) -> None:
    """Vérifie que la modification protège aussi son identifiant."""
    module = import_module("Controllers.private.UpdateFilm")
    constructeur = Mock()
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    donnees_film["id_film"] = identifiant
    with app.test_request_context("/", method="POST", data=donnees_film):
        module.UpdateFilm({}).execute({})
    constructeur.assert_not_called()


@pytest.mark.parametrize("nom", ["SaveFilm", "UpdateFilm", "SupprFilm", "ListeFilm"])
def test_fermeture_connexion_apres_erreur(app: Flask, donnees_film: dict[str, str], monkeypatch: pytest.MonkeyPatch, nom: str, Error: type[Exception], configuration: dict[str, str]) -> None:
    """Ferme la connexion et propage la même exception après un échec SQL."""
    module = import_module("Controllers.private." + nom)
    constructeur = Mock()
    erreur = Error("ECHEC_SQL_TEST")
    methode = "do_select" if nom == "ListeFilm" else "do_exec"
    getattr(constructeur.return_value, methode).side_effect = erreur
    monkeypatch.setattr(module.DatabaseFactory, "create", constructeur)
    with app.test_request_context("/", method="POST", data=donnees_film):
        with pytest.raises(Error) as capture:
            getattr(module, nom)(configuration).execute({})
    assert capture.value is erreur
    constructeur.assert_called_once()
    constructeur.return_value.close.assert_called_once()


@pytest.mark.parametrize("longueur", [1, 30, 31, 100])
def test_longueur_titre_acceptee(app: Flask, donnees_film: dict[str, str], longueur: int) -> None:
    """Accepte les titres non vides jusqu'à la nouvelle limite de 100 caractères."""
    donnees_film["titre_film"] = "x" * longueur
    with app.test_request_context("/", method="POST", data=donnees_film):
        assert FilmForm().validate_on_submit()
