"""Ingestion d'un export public du harness dans la base DuckDB, rejouable sans doublon.

Règles (CLAUDE.md, « Règles de modélisation ») :
  - clé d'ingestion `session` : une session présente dans l'export remplace celle de la base,
    avec toutes ses lignes filles (sous_agents, modeles, outils, skills, verdicts) ;
  - `barrieres` n'a pas de clé naturelle (deux déclenchements identiques le même jour sont deux
    lignes légitimes) : elle est remplacée en bloc ;
  - une session de la base absente de l'export est conservée et signalée : le journal du harness
    est cumulatif, sa disparition est un défaut amont, pas une suppression à reproduire ;
  - tout se fait dans une seule transaction : un export illisible au milieu laisse la base
    exactement dans son état précédent.

Les tables brutes sont typées dès l'ingestion (colonnes déclarées, aucune détection
automatique) : sur un petit export, la détection devinerait VARCHAR pour une colonne entièrement
vide (duree_min) ou INTEGER pour un coût sans décimale.

Usage : .venv/Scripts/python -m pipeline.ingestion <dossier d'export> [--base <fichier .duckdb>]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import duckdb

RACINE = Path(__file__).resolve().parents[1]
BASE_DEFAUT = RACINE / "donnees" / "harness.duckdb"

VERSION_SCHEMA, VARIANTE = 1, "public"

# Schéma de la variante publique (en-tête d'exporter.py, version 1), dans l'ordre des CSV.
# Une seule définition sert au contrôle des en-têtes, à la lecture et à la création des tables.
# Coûts en DECIMAL(18,2) : l'exporteur les arrondit à 2 décimales, le décimal garde des sommes
# exactes (pas de dérive de virgule flottante entre DuckDB et Power BI, critère C3).
COLONNES: dict[str, list[tuple[str, str]]] = {
    "sessions": [("session", "VARCHAR"), ("projet", "VARCHAR"), ("jour", "DATE"),
                 ("duree_min", "BIGINT"), ("prompts", "BIGINT"), ("appels_api", "BIGINT"),
                 ("jetons_bruts", "BIGINT"), ("cout_principal", "DECIMAL(18,2)"),
                 ("cout_sous_agents", "DECIMAL(18,2)")],
    "sous_agents": [("session", "VARCHAR"), ("type", "VARCHAR"), ("lancements", "BIGINT"),
                    ("cout", "DECIMAL(18,2)"), ("appels_api", "BIGINT"), ("jetons_bruts", "BIGINT")],
    "modeles": [("session", "VARCHAR"), ("role", "VARCHAR"), ("modele", "VARCHAR"),
                ("appels", "BIGINT")],
    "outils": [("session", "VARCHAR"), ("outil", "VARCHAR"), ("appels", "BIGINT")],
    "skills": [("session", "VARCHAR"), ("skill", "VARCHAR"), ("appels", "BIGINT")],
    "verdicts": [("session", "VARCHAR"), ("verdict", "VARCHAR"), ("nombre", "BIGINT")],
    "barrieres": [("jour", "DATE"), ("hook", "VARCHAR"), ("decision", "VARCHAR"),
                  ("outil", "VARCHAR"), ("agent", "VARCHAR"), ("projet", "VARCHAR"),
                  ("session", "VARCHAR")],
}
FILLES = ["sous_agents", "modeles", "outils", "skills", "verdicts"]


class ErreurExport(Exception):
    """Export refusé avant toute écriture : version, variante, en-tête ou cohérence."""


@dataclass
class Rapport:
    """Ce qu'une ingestion a fait, pour le message de fin et pour les tests."""
    numero: int
    genere_le: str
    nouvelles: int = 0
    remplacees: int = 0
    absentes: list[str] = field(default_factory=list)
    effectifs: dict[str, int] = field(default_factory=dict)

    def messages(self) -> list[str]:
        """Lignes à afficher ; la session absente est nommée, pas seulement comptée."""
        lignes = [f"Ingestion n° {self.numero} (export du {self.genere_le}) : "
                  f"{self.nouvelles} session(s) nouvelle(s), {self.remplacees} remplacée(s)."]
        lignes += [f"SIGNAL : session {s} présente en base, absente de l'export ; conservée "
                   f"(défaut amont probable, à demander au harness)." for s in self.absentes]
        lignes.append("Effectifs en base : " + ", ".join(f"{t} {n}" for t, n in self.effectifs.items()))
        return lignes


def lire_metadonnees(dossier: Path) -> dict:
    """Lit export.json et refuse tout export autre que la version 1, variante publique.

    La variante est contrôlée en plus de la version : `complete` et `public` partagent
    version_schema = 1 avec des colonnes différentes (debut/fin contre jour/duree_min)."""
    fichier = dossier / "export.json"
    if not fichier.is_file():
        raise ErreurExport(f"export.json introuvable dans {dossier}")
    meta = json.loads(fichier.read_text(encoding="utf-8"))
    if meta.get("version_schema") != VERSION_SCHEMA:
        raise ErreurExport(f"export refusé : version_schema = {meta.get('version_schema')!r}, "
                           f"attendu {VERSION_SCHEMA}")
    if meta.get("variante") != VARIANTE:
        raise ErreurExport(f"export refusé : variante = {meta.get('variante')!r}, "
                           f"attendu {VARIANTE!r} (seule la variante --public est admise)")
    return meta


def verifier_entetes(dossier: Path) -> None:
    """Refuse un CSV absent ou dont l'en-tête diffère du schéma, colonnes et ordre compris."""
    for table, colonnes in COLONNES.items():
        fichier = dossier / f"{table}.csv"
        if not fichier.is_file():
            raise ErreurExport(f"export refusé : {table}.csv absent")
        with fichier.open(encoding="utf-8", newline="") as f:
            entete = next(csv.reader(f), [])
        attendu = [nom for nom, _ in colonnes]
        if entete != attendu:
            raise ErreurExport(f"export refusé : en-tête de {table}.csv = {entete}, attendu {attendu}")


def creer_tables(con: duckdb.DuckDBPyConnection) -> None:
    """Crée le schéma `brut` et ses tables si la base est neuve.

    Pas de PRIMARY KEY : l'unicité de `session` est contrôlée avant l'écriture et testée par
    dbt ; une contrainte d'index DuckDB gênerait le DELETE puis INSERT d'une même clé dans une
    seule transaction, qui est précisément le mécanisme de remplacement."""
    con.execute("CREATE SCHEMA IF NOT EXISTS brut")
    for table, colonnes in COLONNES.items():
        ddl = ", ".join(f"{nom} {typ}" for nom, typ in colonnes)
        con.execute(f"CREATE TABLE IF NOT EXISTS brut.{table} ({ddl})")
    con.execute("""CREATE TABLE IF NOT EXISTS brut.ingestions (
        numero BIGINT, genere_le DATE, ingere_le DATE, table_nom VARCHAR,
        lignes_export BIGINT, lignes_base BIGINT)""")


def charger_temporaires(con: duckdb.DuckDBPyConnection, dossier: Path) -> None:
    """Lit chaque CSV dans une table temporaire `nouv_<table>`, avec les types déclarés.

    read_csv : auto_detect désactivé, colonnes imposées ; nullstr '' fait d'un champ vide un
    NULL (contrat : valeur absente = champ vide) ; une valeur non conforme au type fait échouer
    la lecture, donc la transaction."""
    for table, colonnes in COLONNES.items():
        types = ", ".join(f"'{nom}': '{typ}'" for nom, typ in colonnes)
        chemin = (dossier / f"{table}.csv").as_posix()
        con.execute(f"""CREATE OR REPLACE TEMP TABLE nouv_{table} AS
            SELECT * FROM read_csv(?, header = true, auto_detect = false, delim = ',',
                                   quote = '"', escape = '"', nullstr = '',
                                   columns = {{{types}}})""", [chemin])


def controler_coherence(con: duckdb.DuckDBPyConnection, meta: dict) -> None:
    """Refuse un export incohérent avec lui-même avant d'écrire quoi que ce soit en base :
    effectifs différents de ceux d'export.json, session en double ou vide, ligne fille
    orpheline. Ces cas signalent un export tronqué ou un défaut de l'exporteur."""
    n_sessions, n_distinctes, n_vides = con.execute(
        "SELECT count(*), count(DISTINCT session), count(*) FILTER (session IS NULL) "
        "FROM nouv_sessions").fetchone()
    n_barrieres = con.execute("SELECT count(*) FROM nouv_barrieres").fetchone()[0]
    if (n_sessions, n_barrieres) != (meta.get("sessions"), meta.get("barrieres")):
        raise ErreurExport(f"export refusé : {n_sessions} sessions et {n_barrieres} barrières lues, "
                           f"export.json annonce {meta.get('sessions')} et {meta.get('barrieres')}")
    if n_distinctes != n_sessions or n_vides:
        raise ErreurExport("export refusé : identifiant de session en double ou vide dans sessions.csv")
    for table in FILLES:
        orphelines = con.execute(f"""SELECT count(*) FROM nouv_{table}
            WHERE session IS NULL OR session NOT IN (SELECT session FROM nouv_sessions)""").fetchone()[0]
        if orphelines:
            raise ErreurExport(f"export refusé : {orphelines} ligne(s) de {table}.csv sans session connue")


def ingerer(dossier: Path, base: Path = BASE_DEFAUT) -> Rapport:
    """Ingère l'export de `dossier` dans `base` (créée si absente) et rend le rapport.

    Ordre : contrôles sans connexion (export.json, en-têtes), puis une transaction qui lit les
    CSV, contrôle leur cohérence, remplace les sessions de l'export et leurs lignes filles,
    remplace les barrières en bloc et trace l'ingestion. Toute erreur annule la transaction."""
    dossier = Path(dossier)
    meta = lire_metadonnees(dossier)
    verifier_entetes(dossier)
    base.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(base))
    try:
        creer_tables(con)
        con.begin()
        try:
            charger_temporaires(con, dossier)
            controler_coherence(con, meta)
            numero = con.execute("SELECT coalesce(max(numero), 0) + 1 FROM brut.ingestions").fetchone()[0]
            rapport = Rapport(numero=numero, genere_le=str(meta.get("genere_le")))
            rapport.remplacees = con.execute(
                "SELECT count(*) FROM nouv_sessions WHERE session IN (SELECT session FROM brut.sessions)"
            ).fetchone()[0]
            rapport.nouvelles = con.execute("SELECT count(*) FROM nouv_sessions").fetchone()[0] - rapport.remplacees
            rapport.absentes = [s for (s,) in con.execute(
                "SELECT session FROM brut.sessions EXCEPT SELECT session FROM nouv_sessions ORDER BY 1"
            ).fetchall()]
            # Remplacement par session : supprimer d'abord TOUTES les lignes des sessions de
            # l'export, dans chaque table, puis insérer ; une ligne fille disparue en v2 (type
            # de sous-agent abandonné) ne survit donc pas.
            for table in ["sessions", *FILLES]:
                con.execute(f"DELETE FROM brut.{table} WHERE session IN (SELECT session FROM nouv_sessions)")
                con.execute(f"INSERT INTO brut.{table} SELECT * FROM nouv_{table}")
            con.execute("DELETE FROM brut.barrieres")
            con.execute("INSERT INTO brut.barrieres SELECT * FROM nouv_barrieres")
            ingere_le = datetime.now(timezone.utc).date()  # jour UTC : aucune heure, nulle part
            for table in COLONNES:
                lignes_export = con.execute(f"SELECT count(*) FROM nouv_{table}").fetchone()[0]
                lignes_base = con.execute(f"SELECT count(*) FROM brut.{table}").fetchone()[0]
                rapport.effectifs[table] = lignes_base
                con.execute("INSERT INTO brut.ingestions VALUES (?, ?, ?, ?, ?, ?)",
                            [numero, meta.get("genere_le"), ingere_le, table, lignes_export, lignes_base])
            con.commit()
        except BaseException:
            con.rollback()
            raise
    finally:
        con.close()
    return rapport


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée en ligne de commande : code 0 si l'export est ingéré, 1 s'il est refusé."""
    if isinstance(sys.stdout, io.TextIOWrapper):  # console Windows en cp1252 : accents illisibles sinon
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Ingestion de l'export public du harness dans DuckDB.")
    p.add_argument("dossier", type=Path)
    p.add_argument("--base", type=Path, default=BASE_DEFAUT)
    args = p.parse_args(argv)
    try:
        rapport = ingerer(args.dossier, args.base)
    except ErreurExport as e:
        print(e, file=sys.stderr)
        return 1
    print(*rapport.messages(), sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
