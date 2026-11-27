"""Validation des champs du CRUD des films avec Flask-WTF."""

from flask_wtf import FlaskForm

from wtforms import HiddenField, StringField, IntegerField, DateField

from wtforms.validators import InputRequired, DataRequired, Length, NumberRange

from wtforms.widgets import HiddenInput


class FilmForm(FlaskForm):
    """Valide le titre, la date et la durée d'un film."""

    id_film = HiddenField("")

    titre_film = StringField(
        "Titre",
        validators=[DataRequired(), Length(max=100)]
    )

    duree_film = IntegerField(
        "Durée",
        validators=[DataRequired(), NumberRange(min=1, max=600)]
    )

    date_film = DateField(
        "Date",
        validators=[DataRequired()]
    )

class SupprFilmForm(FlaskForm):
    """Valide l'identifiant du film à supprimer."""

    id_film = IntegerField(
        "Identifiant du film",
        widget=HiddenInput(),
        validators=[
            InputRequired(message="L'identifiant du film est obligatoire."),
            NumberRange(min=1, message="L'identifiant doit être un entier positif.")
        ]
    )


class UpdateFilmForm(FilmForm):
    """Valide les données nécessaires à la modification d'un film."""

    # Remplace le champ hérité par un identifiant entier obligatoire.
    id_film = IntegerField(
        "Identifiant du film",
        widget=HiddenInput(),
        validators=[
            InputRequired(message="L'identifiant du film est obligatoire."),
            NumberRange(
                min=1,
                message="L'identifiant doit être un entier positif."
            ),
        ],
    )