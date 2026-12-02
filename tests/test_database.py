"""Contrat commun des pilotes, testés via la vraie factory sans base réelle."""

from typing import Any
from pathlib import Path
from unittest.mock import MagicMock, Mock
from importlib import import_module
import pytest
from Framework.DatabaseFactory import DatabaseFactory
from Framework.Database import Database
from Framework.DatabaseError import DatabaseError

@pytest.fixture
def base(monkeypatch: pytest.MonkeyPatch, configuration: dict[str, str], db_driver: str) -> tuple[Database, MagicMock, MagicMock, Mock]:
    """Simule le connecteur natif mais conserve la factory et le pilote réels."""
    connexion = MagicMock()
    curseur = connexion.cursor.return_value
    curseur.__enter__.return_value = curseur
    curseur.__exit__.return_value = False
    connect = Mock(return_value=connexion)
    module = import_module("mysql.connector" if db_driver == "mysql" else "psycopg")
    monkeypatch.setattr(module, "connect", connect)
    db = DatabaseFactory.create(configuration)
    return db, connexion, curseur, connect

def verifier_fermeture(curseur: MagicMock, driver: str) -> None:
    """Vérifie close pour MySQL et la sortie du contexte pour Psycopg."""
    if driver == "mysql":
        curseur.close.assert_called_once()
    else:
        curseur.__exit__.assert_called_once()

def test_factory_et_connexion(base: tuple[Database, MagicMock, MagicMock, Mock], configuration: dict[str, str], db_driver: str) -> None:
    """Sélectionne la bonne classe et transmet les paramètres natifs."""
    db, connexion, _, connect = base
    assert isinstance(db, Database)
    assert db.db is connexion
    assert type(db).__name__ == ("DatabaseMysql" if db_driver == "mysql" else "DatabasePostgresql")
    params = dict(host=configuration["HOST"], port=int(configuration["PORT"]),
                  user=configuration["DB_USER"], password=configuration["PASSWORD"])
    params["database" if db_driver == "mysql" else "dbname"] = configuration["DATABASE"]
    connect.assert_called_once_with(**params)

def test_select(base: tuple[Database, MagicMock, MagicMock, Mock], tmp_path: Path, db_driver: str) -> None:
    """Sépare les paramètres du SQL et conserve les résultats en dictionnaires."""
    db, connexion, curseur, _ = base
    fichier = tmp_path / "select.sql"
    sql = "SELECT * FROM utilisateur WHERE email_utilisateur = %s"
    fichier.write_text(sql, encoding="utf-8-sig")
    curseur.fetchall.return_value = [{"id_utilisateur": 7}]
    valeur = "' OR 1=1 --"
    assert db.do_select(fichier, (valeur,)) == [{"id_utilisateur": 7}]
    curseur.execute.assert_called_once_with(sql, (valeur,))
    if db_driver == "mysql":
        connexion.cursor.assert_called_once_with(dictionary=True)
    else:
        from psycopg.rows import dict_row
        connexion.cursor.assert_called_once_with(row_factory=dict_row)
    verifier_fermeture(curseur, db_driver)
    connexion.commit.assert_not_called()

@pytest.mark.parametrize("operation", ["INSERT", "UPDATE", "DELETE"])
def test_ecriture(base: tuple[Database, MagicMock, MagicMock, Mock], tmp_path: Path, db_driver: str, operation: str) -> None:
    """Retourne l'identifiant créé ou le nombre de lignes affectées."""
    db, connexion, curseur, _ = base
    sql = {
        "INSERT": "INSERT INTO film (titre_film) VALUES (%s)",
        "UPDATE": "UPDATE film SET titre_film = %s",
        "DELETE": "DELETE FROM film WHERE id_film = %s",
    }[operation]
    if operation == "INSERT" and db_driver == "postgresql":
        sql += " RETURNING id_film"
    fichier = tmp_path / "ecriture.sql"
    fichier.write_text(sql, encoding="utf-8")
    curseur.lastrowid = 53
    curseur.fetchone.return_value = (53,)
    curseur.rowcount = 1
    attendu = [{"id": 53}] if operation == "INSERT" else [{"nb": 1}]
    assert db.do_exec(fichier, (53,)) == attendu
    curseur.execute.assert_called_once_with(sql, (53,))
    connexion.commit.assert_called_once()
    connexion.rollback.assert_not_called()
    verifier_fermeture(curseur, db_driver)

@pytest.mark.parametrize("methode", ["do_select", "do_exec"])
def test_erreur_sql(base: tuple[Database, MagicMock, MagicMock, Mock], tmp_path: Path, db_driver: str, Error: type[Exception], methode: str) -> None:
    """Propage l'erreur native, libère le curseur et annule les écritures."""
    db, connexion, curseur, _ = base
    fichier = tmp_path / "erreur.sql"
    fichier.write_text("DELETE FROM film WHERE id_film = %s", encoding="utf-8")
    erreur = Error("ECHEC_TEST")
    curseur.execute.side_effect = erreur
    attendu = DatabaseError if methode == "do_exec" else Error
    with pytest.raises(attendu) as capture:
        getattr(db, methode)(fichier, (53,))
    if methode == "do_exec":
        assert capture.value.__cause__ is erreur
    else:
        assert capture.value is erreur
    connexion.commit.assert_not_called()
    if methode == "do_exec":
        connexion.rollback.assert_called_once()
    verifier_fermeture(curseur, db_driver)

def test_aucune_ligne(base: tuple[Database, MagicMock, MagicMock, Mock], tmp_path: Path) -> None:
    """Conserve le résultat zéro pour une suppression sans correspondance."""
    db, _, curseur, _ = base
    fichier = tmp_path / "delete.sql"
    fichier.write_text("DELETE FROM film WHERE id_film = %s", encoding="utf-8")
    curseur.rowcount = 0
    assert db.do_exec(fichier, (999,)) == [{"nb": 0}]

def test_close(base: tuple[Database, MagicMock, MagicMock, Mock]) -> None:
    """Ferme la connexion native."""
    db, connexion, _, _ = base
    db.close()
    connexion.close.assert_called_once()

@pytest.mark.parametrize("methode,sql", [
    ("do_select", "sql/select_films.sql"), ("do_exec", "sql/delete_film.sql"),
])
def test_chemin_sql(base: tuple[Database, MagicMock, MagicMock, Mock], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, methode: str, sql: str, db_driver: str) -> None:
    """Résout les requêtes depuis la racine même si le terminal est ailleurs."""
    db, _, curseur, _ = base
    sql = db_driver + "/" + sql.split("/")[-1]
    attendu = (Path(__file__).resolve().parents[1] / sql).read_text(encoding="utf-8-sig")
    monkeypatch.chdir(tmp_path)
    getattr(db, methode)(sql, (53,))
    curseur.execute.assert_called_once_with(attendu, (53,))

@pytest.mark.parametrize("driver,exception", [("inconnu", ValueError), ("sqlite", NotImplementedError)])
def test_pilote_non_disponible(driver: str, exception: Any) -> None:
    """Refuse clairement un moteur inconnu ou pas encore implémenté."""
    with pytest.raises(exception):
        DatabaseFactory.create({"DB_DRIVER": driver})

def test_normalisation_pilote(base: tuple[Database, MagicMock, MagicMock, Mock], configuration: dict[str, str], db_driver: str) -> None:
    """Accepte les espaces et la casse du nom de pilote."""
    configuration["DB_DRIVER"] = " " + db_driver.upper() + " "
    db = DatabaseFactory.create(configuration)
    assert type(db) is type(base[0])


@pytest.mark.parametrize("occupee", [False, True])
def test_initialisation_atomique(base: tuple[Database, MagicMock, MagicMock, Mock], db_driver: str, occupee: bool) -> None:
    """Vérifie le verrou avant lecture, les paramètres et le commit avant libération."""
    db, connexion, curseur, _ = base
    verification = (Path(__file__).resolve().parents[1] / db_driver / "existe_utilisateur.sql").read_text(encoding="utf-8-sig")
    insertion = (Path(__file__).resolve().parents[1] / db_driver / "insert_premier_utilisateur.sql").read_text(encoding="utf-8-sig")
    evenements = []
    def executer(sql: str, params: tuple[Any, ...] | None=None) -> None:
        evenements.append(("sql", sql, params))
    curseur.execute.side_effect = executer
    connexion.commit.side_effect = lambda: evenements.append(("commit",))
    connexion.rollback.side_effect = lambda: evenements.append(("rollback",))
    # Résultats successifs : acquisition du verrou, présence éventuelle, insertion/libération.
    curseur.fetchone.side_effect = [(1,), (1,) if occupee else None, (1,)]
    valeurs = ("O'Neil", "test@example.com", "hachage-factice")
    assert db.do_insert_si_vide(db_driver + "/existe_utilisateur.sql",
                               db_driver + "/insert_premier_utilisateur.sql", valeurs) is (not occupee)
    lectures = [i for i, e in enumerate(evenements) if e[:2] == ("sql", verification)]
    verrous = [i for i, e in enumerate(evenements) if e[0] == "sql" and ("GET_LOCK" in e[1] or "pg_advisory_xact_lock" in e[1])]
    assert len(lectures) == len(verrous) == 1
    assert verrous[0] < lectures[0]
    ecritures = [i for i, e in enumerate(evenements) if e[:2] == ("sql", insertion)]
    if occupee:
        assert not ecritures
        connexion.commit.assert_not_called()
    else:
        assert len(ecritures) == 1
        assert evenements[ecritures[0]][2] == valeurs
        assert lectures[0] < ecritures[0] < evenements.index(("commit",))
    if db_driver == "mysql":
        liberation = next(i for i, e in enumerate(evenements) if e[0] == "sql" and "RELEASE_LOCK" in e[1])
        assert liberation > lectures[0]
        if not occupee:
            assert liberation > evenements.index(("commit",))
    verifier_fermeture(curseur, db_driver)


@pytest.mark.parametrize("etape", ["verrou", "lecture", "insertion", "commit"])
@pytest.mark.parametrize("native", [True, False])
def test_initialisation_annulation(base: tuple[Database, MagicMock, MagicMock, Mock], db_driver: str, Error: type[Exception], etape: str, native: bool) -> None:
    """Annule les erreurs SQL ou Python sans laisser le verrou MySQL acquis."""
    db, connexion, curseur, _ = base
    erreur = Error("DETAIL_TEST") if native else RuntimeError("DETAIL_TEST")
    def executer(sql: str, params: tuple[Any, ...] | None=None) -> None:
        correspond = {
            "verrou": "GET_LOCK" in sql or "pg_advisory_xact_lock" in sql,
            "lecture": "SELECT 1 AS existe" in sql,
            "insertion": sql.startswith("INSERT"),
        }
        if correspond.get(etape, False):
            raise erreur
    curseur.execute.side_effect = executer
    curseur.fetchone.side_effect = [(1,), None, (1,)]
    if etape == "commit":
        connexion.commit.side_effect = erreur
    with pytest.raises(DatabaseError if native else RuntimeError) as capture:
        db.do_insert_si_vide(db_driver + "/existe_utilisateur.sql",
                            db_driver + "/insert_premier_utilisateur.sql", ("Test", "test@example.com", "hash"))
    if native:
        assert capture.value.__cause__ is erreur
    else:
        assert capture.value is erreur
    assert connexion.rollback.call_count >= 2
    if db_driver == "mysql":
        liberation = [c for c in curseur.execute.call_args_list if "RELEASE_LOCK" in c.args[0]]
        assert bool(liberation) is (etape != "verrou")
    verifier_fermeture(curseur, db_driver)


@pytest.mark.parametrize("resultat", [0, None])
def test_initialisation_verrou_mysql_indisponible(base: tuple[Database, MagicMock, MagicMock, Mock], db_driver: str, resultat: Any) -> None:
    """Ne lit ni n'insère après un délai dépassé ou un refus de verrou MySQL."""
    if db_driver != "mysql":
        pytest.skip("GET_LOCK est propre à MySQL ; les exceptions PostgreSQL sont couvertes séparément.")
    db, connexion, curseur, _ = base
    curseur.fetchone.return_value = (resultat,)
    with pytest.raises(DatabaseError):
        db.do_insert_si_vide("mysql/existe_utilisateur.sql", "mysql/insert_premier_utilisateur.sql", ())
    assert curseur.execute.call_count == 1
    connexion.commit.assert_not_called()
    verifier_fermeture(curseur, db_driver)
