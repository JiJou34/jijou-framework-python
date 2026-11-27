"""Client HTTP TMDB : recherche, détails et erreurs sans divulgation des secrets."""

from typing import Any
from Framework.Config import Config

import re
import requests
from Framework.ApiError import ApiError


class TmdbError(ApiError):
    """Spécialise les messages publics de l'erreur API commune pour TMDB."""

    MESSAGES = {
        "configuration": (503, "La consultation TMDB n'est pas configurée."),
        "authentification": (503, "La consultation TMDB est indisponible."),
        "introuvable": (404, "Ce film est introuvable sur TMDB."),
        "limite": (503, "TMDB reçoit trop de demandes. Réessayez plus tard."),
        "indisponible": (503, "TMDB est temporairement indisponible."),
        "reseau": (503, "Impossible de joindre TMDB. Réessayez plus tard."),
        "delai": (504, "TMDB met trop de temps à répondre. Réessayez."),
        "reponse": (502, "La réponse de TMDB n'a pas pu être exploitée."),
    }


class TmdbClient:
    """Interroge l'API TMDB v3 et retourne uniquement les champs utilisés par la vue."""

    def __init__(self, config: Config | dict[str, str]) -> None:
        """Lit les paramètres TMDB sans exiger de configuration au démarrage global."""
        def valeur(nom: str, defaut: str="") -> str:
            try:
                return str(config[nom]).strip()
            except KeyError:
                return defaut

        self.base_url = valeur("TMDB_API_URL").rstrip("/")
        if not self.base_url:
            raise TmdbError("configuration")

        self.jeton = valeur("TMDB_API_JETON")
        self.cle = valeur("TMDB_API_KEY")
        self.langue = valeur("TMDB_LANGUAGE", "fr-FR") or "fr-FR"
        if not self.jeton and not self.cle:
            raise TmdbError("configuration")

    def _get(self, chemin: str, **parametres: Any) -> dict[str, Any]:
        """Effectue un GET borné et transforme les erreurs HTTP en codes publics sûrs."""
        parametres["language"] = self.langue
        entetes = {"Accept": "application/json"}
        if self.jeton:
            entetes["Authorization"] = "Bearer " + self.jeton
        else:
            parametres["api_key"] = self.cle

        try:
            # Refuse les redirections pour ne pas transmettre les identifiants ailleurs.
            with requests.get(
                self.base_url + chemin,
                params=parametres,
                headers=entetes,
                timeout=(3, 8),
                allow_redirects=False,
            ) as reponse:
                if reponse.status_code in (401, 403):
                    raise TmdbError("authentification")
                if reponse.status_code == 404:
                    raise TmdbError("introuvable")
                if reponse.status_code == 429:
                    raise TmdbError("limite")
                if reponse.status_code >= 500:
                    raise TmdbError("indisponible")
                if reponse.status_code != 200:
                    raise TmdbError("reponse")
                try:
                    donnees = reponse.json()
                except ValueError:
                    raise TmdbError("reponse") from None
        except requests.Timeout:
            raise TmdbError("delai") from None
        except requests.RequestException:
            # Les exceptions requests peuvent contenir la clé dans leur URL.
            raise TmdbError("reseau") from None

        if not isinstance(donnees, dict) or donnees.get("success") is False:
            raise TmdbError("reponse")
        return donnees

    @staticmethod
    def _texte(valeur: Any) -> str:
        return valeur if isinstance(valeur, str) else ""

    @staticmethod
    def _affiche(chemin: Any) -> str | None:
        """Construit une URL d'image uniquement depuis un chemin TMDB valide."""
        if isinstance(chemin, str) and re.fullmatch(r"/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp)", chemin):
            return "https://image.tmdb.org/t/p/w500" + chemin
        return None

    def _film(self, film: Any) -> dict[str, Any]:
        """Filtre les données communes à la recherche et à la fiche."""
        if not isinstance(film, dict) or type(film.get("id")) is not int or film["id"] <= 0:
            raise TmdbError("reponse")
        return {
            "id_tmdb": film["id"],
            "titre": self._texte(film.get("title")),
            "titre_original": self._texte(film.get("original_title")),
            "date_sortie": self._texte(film.get("release_date")),
            "resume": self._texte(film.get("overview")),
            "affiche_url": self._affiche(film.get("poster_path")),
        }

    def rechercher_film(self, titre: str, page: int = 1) -> dict[str, Any]:
        """Recherche les correspondances d'un titre sans modifier les données locales.

        Returns:
            Les films filtrés, la page courante et le nombre de pages accessibles.

        Raises:
            TmdbError: Si l'appel échoue ou si sa réponse est inexploitable.
        """
        if not isinstance(titre, str) or not titre.strip():
            return {"results": [], "page": 1, "total_pages": 0}
        donnees = self._get("/search/movie", query=titre.strip(), page=page, include_adult="false")
        if not isinstance(donnees.get("results"), list):
            raise TmdbError("reponse")
        total = donnees.get("total_pages", 1)
        if type(total) is not int or total < 0:
            raise TmdbError("reponse")
        return {
            "results": [self._film(film) for film in donnees["results"]],
            "page": page,
            "total_pages": min(total, 500),
        }

    def obtenir_details(self, id_tmdb: int) -> dict[str, Any]:
        """Consulte la fiche du film choisi dans les résultats de recherche.

        Raises:
            TmdbError: Si l'identifiant, l'appel ou la réponse ne peut pas être exploité.
        """
        if type(id_tmdb) is not int or id_tmdb <= 0:
            raise TmdbError("introuvable")
        donnees = self._get(f"/movie/{id_tmdb}")
        film = self._film(donnees)
        if film["id_tmdb"] != id_tmdb:
            raise TmdbError("reponse")
        genres = donnees.get("genres") or []
        if not isinstance(genres, list):
            raise TmdbError("reponse")
        film.update({
            "genres": [g["name"] for g in genres if isinstance(g, dict) and isinstance(g.get("name"), str)],
            "duree": donnees.get("runtime") if type(donnees.get("runtime")) is int else None,
            "note": donnees.get("vote_average") if type(donnees.get("vote_average")) in (int, float) else None,
            "nombre_votes": donnees.get("vote_count") if type(donnees.get("vote_count")) is int else None,
            "url_tmdb": f"https://www.themoviedb.org/movie/{id_tmdb}",
        })
        return film
