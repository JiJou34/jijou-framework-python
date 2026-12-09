"""Affiche l'accueil et permet de créer le premier compte si la base est vide."""

from typing import Any
from Framework.Config import Config

from flask import request, abort

from werkzeug.security import generate_password_hash

from Controllers.InitialisationForm import InitialisationForm
from Framework.DatabaseFactory import DatabaseFactory


class Index:
    """Gère l'accueil et l'initialisation, sans ouvrir les inscriptions ordinaires."""

    # Obligatoire : méthodes HTTP autorisées pour ce contrôleur.
    METHODES_HTTP = ("GET", "POST")
    # Obligatoire : format de la réponse produite par ce contrôleur.
    FORMAT_REPONSE = "html"

    def __init__(self, CONFIG_ENV: Config | dict[str, str]) -> None:
        """Conserve la configuration transmise par le routeur."""
        self.CONFIG_ENV = CONFIG_ENV

    def execute(self, arguments: dict[str, Any] | None = None) -> tuple[dict[str, Any], InitialisationForm | None]:
        """Affiche ou initialise le compte, puis retourne les données de la vue.

        Returns:
            tuple: Résultats publics et formulaire éventuel. Après création,
            redirect_page indique au routeur la page de connexion souhaitée.
        """
        driver = self.CONFIG_ENV["DB_DRIVER"].strip().lower()
        requete_existence = driver + "/existe_utilisateur.sql"
        requete_insertion = driver + "/insert_premier_utilisateur.sql"

        database = DatabaseFactory.create(self.CONFIG_ENV)

        try:
            utilisateurs = database.do_select(requete_existence, ())

            if utilisateurs:
                resultats = {"initialisation": False}
                if request.method == "POST":
                    resultats["message"] = "Un compte existe déjà. Vous pouvez vous connecter."
                return resultats, None

            # Fermé par défaut : un visiteur ne doit pas s'attribuer le premier compte.
            if self.CONFIG_ENV.get("INITIALISATION_AUTORISEE", "false").lower() != "true":
                abort(403, description="La création du premier compte doit être ouverte par l'administrateur.")

            form = InitialisationForm()
            if not form.validate_on_submit():
                return {"initialisation": True}, form

            mot_de_passe_hache = generate_password_hash(form.mdp_utilisateur.data)
            parametres = (
                form.pseudo_utilisateur.data,
                form.email_utilisateur.data,
                mot_de_passe_hache,
            )

            # Revérifie l'absence de compte sous verrou avant d'effectuer l'insertion.
            compte_cree = database.do_insert_si_vide(
                requete_existence, requete_insertion, parametres
            )

            if not compte_cree:
                return {
                    "initialisation": False,
                    "message": "Un compte vient déjà d'être créé. Vous pouvez vous connecter.",
                }, None

            return {
                "initialisation": False,
                "message": "Votre compte a été créé. Vous pouvez maintenant vous connecter.",
                "redirect_page": self.CONFIG_ENV["PAGE_LOGIN"],
            }, None

        finally:
            database.close()
