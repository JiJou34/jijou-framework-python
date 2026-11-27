"""Définit le formulaire de création du premier compte utilisateur."""

from flask import current_app
from flask_wtf import FlaskForm

from wtforms import StringField, EmailField, PasswordField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length


def valider_longueur_mot_de_passe(form: FlaskForm, field: PasswordField) -> None:
    """Applique le minimum pédagogique ou celui du déploiement sans tronquer le secret."""
    minimum = current_app.config.get("PASSWORD_MIN_LENGTH", 15)
    Length(min=minimum, max=128, message=f"Utilisez entre {minimum} et 128 caractères.")(form, field)


class InitialisationForm(FlaskForm):
    """Valide les informations du premier utilisateur, sans accès à la base."""

    pseudo_utilisateur = StringField(
        "Pseudo",
        filters=[lambda valeur: valeur.strip() if valeur else valeur],
        validators=[
            DataRequired(message="Le pseudo est obligatoire."),
            Length(max=50, message="Le pseudo ne doit pas dépasser 50 caractères."),
        ],
    )

    # Vérifie le format de l'adresse sans chercher à joindre son serveur de messagerie.
    email_utilisateur = EmailField(
        "Adresse e-mail",
        filters=[lambda valeur: valeur.strip() if valeur else valeur],
        validators=[
            DataRequired(message="L'adresse e-mail est obligatoire."),
            Length(max=50, message="L'adresse e-mail ne doit pas dépasser 50 caractères."),
            Email(message="L'adresse e-mail est invalide.", check_deliverability=False),
        ],
    )

    # Ne transforme jamais le mot de passe saisi : les espaces font partie du secret.
    mdp_utilisateur = PasswordField(
        "Mot de passe",
        validators=[
            DataRequired(message="Le mot de passe est obligatoire."),
            valider_longueur_mot_de_passe,
        ],
    )

    confirmation_mdp = PasswordField(
        "Confirmer le mot de passe",
        validators=[
            DataRequired(message="La confirmation est obligatoire."),
            EqualTo("mdp_utilisateur", message="Les mots de passe ne correspondent pas."),
        ],
    )

    creer_compte = SubmitField("Créer mon compte")
