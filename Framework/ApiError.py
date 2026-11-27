"""Définit le contrat commun des erreurs des API externes."""


class ApiError(Exception):
    """Porte un code contrôlé, un message public et un statut HTTP.

    Une API peut spécialiser MESSAGES dans une sous-classe.
    Les messages doivent être fixes et ne jamais contenir la réponse brute,
    une URL authentifiée ou les identifiants du fournisseur.
    """

    MESSAGES = {
        "configuration": (503, "Le service externe n'est pas configuré."),
        "authentification": (503, "Le service externe est indisponible."),
        "introuvable": (404, "La ressource externe est introuvable."),
        "limite": (503, "Le service externe reçoit trop de demandes. Réessayez plus tard."),
        "indisponible": (503, "Le service externe est temporairement indisponible."),
        "reseau": (503, "Impossible de joindre le service externe. Réessayez plus tard."),
        "delai": (504, "Le service externe met trop de temps à répondre. Réessayez."),
        "reponse": (502, "La réponse du service externe n'a pas pu être exploitée."),
    }

    def __init__(self, code: str = "reponse") -> None:
        """Normalise le code et sélectionne une réponse publique sans secret."""
        # Un code inconnu ne doit pas finir dans la réponse ou les journaux.
        self.code = code if code in self.MESSAGES else "reponse"
        self.statut, self.message_public = self.MESSAGES.get(
            self.code, ApiError.MESSAGES["reponse"]
        )
        super().__init__(self.code)
