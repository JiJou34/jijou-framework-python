"""Pilote PostgreSQL : requêtes paramétrées et transactions d'initialisation."""

from typing import Any

from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from Framework.DatabaseError import DatabaseError
from Framework.Database import Database

class DatabasePostgresql(Database):
    """Implémente les accès SQL avec Psycopg."""

    def connect(self) -> psycopg.Connection[Any]:
        """Ouvre et retourne une connexion PostgreSQL."""
        return psycopg.connect(
            host=self.config["HOST"],
            port=int(self.config["PORT"]),
            user=self.config["DB_USER"],
            password=self.config["PASSWORD"],
            dbname=self.config["DATABASE"],
        )
    
    def do_select(self, spathSQL: str | Path, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        """Exécute une sélection et ferme le curseur, même en cas d'erreur."""

        with self.db.cursor(row_factory=dict_row) as curseur:
            chemin_sql = Path(__file__).resolve().parent.parent / spathSQL

            requete = chemin_sql.read_text(encoding="utf-8-sig")

            curseur.execute(requete, params)

            return curseur.fetchall()


    def do_exec(self, spathSQL: str | Path, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        """Exécute une écriture et retourne l'identifiant créé ou le nombre de lignes.

        Une requête INSERT doit comporter RETURNING pour fournir l'identifiant.

        Raises:
            DatabaseError: Si PostgreSQL refuse l'opération ; la transaction est annulée.
        """

        with self.db.cursor() as curseur:
            try:
                chemin_sql = Path(__file__).resolve().parent.parent / spathSQL

                requete = chemin_sql.read_text(encoding="utf-8-sig")

                curseur.execute(requete, params)

                if requete.strip().upper().startswith("INSERT"):
                    resultat = curseur.fetchone()
                    self.db.commit()
                    return [{"id": resultat[0] if resultat else None}]

                self.db.commit()

                return [{"nb": curseur.rowcount}]

            except psycopg.Error as erreur:
                self.db.rollback()

                raise DatabaseError(str(erreur)) from erreur


    def do_insert_si_vide(
        self, spath_verification: str | Path, spath_insertion: str | Path, params: tuple[Any, ...]
    ) -> bool:
        """Sérialise la vérification et l'insertion sur une connexion dédiée.

        Returns:
            True si l'insertion est validée, False si la table est déjà occupée.

        Raises:
            DatabaseError: Si le verrou ou la requête PostgreSQL échoue.
        """
        racine = Path(__file__).resolve().parent.parent
        verification = (racine / spath_verification).read_text(encoding="utf-8-sig")
        insertion = (racine / spath_insertion).read_text(encoding="utf-8-sig")

        with self.db.cursor() as curseur:
            try:
                self.db.rollback()

                # Chaque lecture doit voir les écritures validées après l'attente du verrou.
                curseur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

                curseur.execute("SET LOCAL lock_timeout = '10s'")

                # Identifie le verrou d'initialisation JiJou, propre à la base courante.
                curseur.execute("SELECT pg_advisory_xact_lock(1248414319, 1)")
                curseur.fetchone()

                curseur.execute(verification)
                if curseur.fetchone() is not None:
                    self.db.rollback()
                    return False

                curseur.execute(insertion, params)
                curseur.fetchone()

                # Le COMMIT libère aussi le verrou transactionnel PostgreSQL.
                self.db.commit()
                return True

            except psycopg.Error as erreur:
                self.db.rollback()
                raise DatabaseError(str(erreur)) from erreur

            except Exception:
                self.db.rollback()
                raise

    def close(self) -> None:
        """
        Ferme la connexion à la base de données.
        """
        self.db.close()
