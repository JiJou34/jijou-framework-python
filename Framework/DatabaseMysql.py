"""Pilote MySQL : requêtes paramétrées et transactions d'initialisation."""

from typing import Any

import sys
from hashlib import sha256

import mysql.connector
from mysql.connector import Error as MySQLGeneralError

from pathlib import Path

from Framework.DatabaseError import DatabaseError

from Framework.Database import Database

class DatabaseMysql(Database):
    """Implémente les accès SQL avec MySQL Connector/Python."""

    def connect(self) -> Any:
        """Ouvre la connexion native configurée pour MySQL."""
        return mysql.connector.connect(
            host=self.config["HOST"],
            port=int(self.config["PORT"]),
            user=self.config["DB_USER"],
            password=self.config["PASSWORD"],
            database=self.config["DATABASE"],
        )

    
    def do_select(self, spathSQL: str | Path, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        """Exécute une sélection et ferme le curseur, même en cas d'erreur."""

        curseur = self.db.cursor(dictionary=True)

        try:
            chemin_sql = Path(__file__).resolve().parent.parent / spathSQL

            requete = chemin_sql.read_text(encoding="utf-8-sig")

            curseur.execute(requete, params)

            return curseur.fetchall()

        finally:
            curseur.close()


    def do_exec(self, spathSQL: str | Path, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        """Exécute une écriture et retourne l'identifiant créé ou le nombre de lignes.

        Raises:
            DatabaseError: Si MySQL refuse l'opération ; la transaction est annulée.
        """

        curseur = self.db.cursor()

        try:
            chemin_sql = Path(__file__).resolve().parent.parent / spathSQL

            requete = chemin_sql.read_text(encoding="utf-8-sig")

            curseur.execute(requete, params)

            self.db.commit()

            if requete.strip().upper().startswith("INSERT"):
                return [{"id": curseur.lastrowid}]

            return [{"nb": curseur.rowcount}]

        except mysql.connector.Error as erreur:
            self.db.rollback()
            raise DatabaseError(str(erreur)) from erreur

        finally:
            curseur.close()


    def do_insert_si_vide(
        self, spath_verification: str | Path, spath_insertion: str | Path, params: tuple[Any, ...]
    ) -> bool:
        """Sérialise la vérification et l'insertion sur une connexion dédiée.

        Returns:
            True si l'insertion est validée, False si la table est déjà occupée.

        Raises:
            DatabaseError: Si le verrou n'est pas acquis ou si MySQL refuse l'opération.
        """
        racine = Path(__file__).resolve().parent.parent
        verification = (racine / spath_verification).read_text(encoding="utf-8-sig")
        insertion = (racine / spath_insertion).read_text(encoding="utf-8-sig")

        # Distingue les bases hébergées par le même serveur, dans la limite de 64 caractères.
        nom_base = self.config["DATABASE"].encode("utf-8")
        nom_verrou = "jijou:init:" + sha256(nom_base).hexdigest()[:48]
        verrou_obtenu = False
        curseur = self.db.cursor()

        try:
            # Abandonne la lecture préalable pour ne pas conserver une ancienne vue des données.
            self.db.rollback()

            curseur.execute("SELECT GET_LOCK(%s, 10)", (nom_verrou,))
            verrou_obtenu = curseur.fetchone()[0] == 1
            if not verrou_obtenu:
                raise DatabaseError("Le verrou d'initialisation MySQL est indisponible.")

            # Le verrou MySQL reste acquis malgré le changement de transaction.
            self.db.rollback()
            self.db.start_transaction(isolation_level="READ COMMITTED")

            # Relit la table après acquisition du verrou, et non avant.
            curseur.execute(verification)
            if curseur.fetchone() is not None:
                self.db.rollback()
                return False

            curseur.execute(insertion, params)
            self.db.commit()
            return True

        except mysql.connector.Error as erreur:
            self.db.rollback()
            raise DatabaseError(str(erreur)) from erreur

        except Exception:
            self.db.rollback()
            raise

        finally:
            # GET_LOCK n'est pas libéré par COMMIT : il faut le relâcher explicitement.
            try:
                if verrou_obtenu:
                    curseur.execute("SELECT RELEASE_LOCK(%s)", (nom_verrou,))
                    curseur.fetchone()
            finally:
                curseur.close()

    def close(self) -> None:
        """
        Ferme la connexion à la base de données.
        """

        self.db.close()