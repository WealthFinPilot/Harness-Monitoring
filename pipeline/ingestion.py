"""Ingestion d'un export public du harness dans la base DuckDB, rejouable sans doublon.

Règles (CLAUDE.md, « Règles de modélisation ») :
  - clé d'ingestion `session` : une session présente dans l'export remplace celle de la base,
    avec toutes ses lignes filles (sous_agents, modeles, outils, skills, verdicts, evaluations) ;
  - `contrats` est remplacé par sa clé `contrat` ; un contrat de la base absent de l'export est
    conservé et signalé (option A du jalon 2, même raison que pour une session) ;
  - `barrieres` est remplacée par sa clé `evenement` (version 3 : hachage de l'horodatage exact,
    du hook, de la session et du rang, stable d'un export à l'autre). Un événement de la base
    absent de l'export est conservé et signalé : le journal ne fait que s'allonger. Les barrières
    sans `evenement` (base d'une ingestion v2) sont remplacées en bloc à la première ingestion v3 ;
  - `hooks` est remplacée par sa clé `hook`, `changements` par sa clé `changement` ; une ligne de
    la base absente de l'export est conservée et signalée, comme un contrat ;
  - `connaissances` est remplacée en bloc : c'est un compte par jour et par type, sans identifiant
    de note, que l'exporteur recalcule en entier à chaque export ;
  - une barrière dont la session manque à sessions.csv (session en cours au moment de l'export)
    est chargée et signalée, jamais refusée : ce n'est pas une ligne fille de la session ;
  - une session de la base absente de l'export est conservée et signalée : le journal du harness
    est cumulatif, sa disparition est un défaut amont, pas une suppression à reproduire. Ses
    évaluations sont conservées, mais leur `passage` devient NULL : l'exporteur calcule le rang
    sur l'ensemble des passages qu'il voit, et sans cette session il a renuméroté le contrat ;
    l'ancien rang entrerait en collision avec le nouveau (deux « passage 1 ») ;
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

VERSION_SCHEMA, VARIANTE = 4, "public"

# Schéma de la variante publique (en-tête d'exporter.py, version 4), dans l'ordre des CSV. Les
# colonnes de la version 4 sont toujours en fin de ligne : une base v3 les reçoit par ALTER TABLE
# ADD COLUMN sans changer l'ordre des autres (voir creer_tables).
# Une seule définition sert au contrôle des en-têtes, à la lecture et à la création des tables.
# Coûts en DECIMAL(18,2) : l'exporteur les arrondit à 2 décimales, le décimal garde des sommes
# exactes (pas de dérive de virgule flottante entre DuckDB et Power BI, critère C3).
JETONS = [("jetons_entree", "BIGINT"), ("jetons_cache_ecrit", "BIGINT"),
          ("jetons_cache_relu", "BIGINT"), ("jetons_sortie", "BIGINT")]
COLONNES: dict[str, list[tuple[str, str]]] = {
    "sessions": [("session", "VARCHAR"), ("projet", "VARCHAR"), ("jour", "DATE"),
                 ("duree_min", "BIGINT"), ("prompts", "BIGINT"), ("appels_api", "BIGINT"),
                 ("jetons_bruts", "BIGINT"), ("cout_principal", "DECIMAL(18,2)"),
                 ("cout_sous_agents", "DECIMAL(18,2)"), *JETONS, ("actif_min", "BIGINT"),
                 ("nature", "VARCHAR")],
    "sous_agents": [("session", "VARCHAR"), ("type", "VARCHAR"), ("lancements", "BIGINT"),
                    ("cout", "DECIMAL(18,2)"), ("appels_api", "BIGINT"), ("jetons_bruts", "BIGINT"),
                    *JETONS],
    "modeles": [("session", "VARCHAR"), ("role", "VARCHAR"), ("modele", "VARCHAR"),
                ("appels", "BIGINT"), ("cout", "DECIMAL(18,2)"), ("jetons_bruts", "BIGINT")],
    "outils": [("session", "VARCHAR"), ("outil", "VARCHAR"), ("appels", "BIGINT")],
    "skills": [("session", "VARCHAR"), ("skill", "VARCHAR"), ("appels", "BIGINT")],
    "verdicts": [("session", "VARCHAR"), ("verdict", "VARCHAR"), ("nombre", "BIGINT")],
    "barrieres": [("jour", "DATE"), ("hook", "VARCHAR"), ("decision", "VARCHAR"),
                  ("outil", "VARCHAR"), ("agent", "VARCHAR"), ("projet", "VARCHAR"),
                  ("session", "VARCHAR"), ("evenement", "VARCHAR"), ("categorie", "VARCHAR"),
                  ("reponse", "VARCHAR")],
    # Version 2. contrat et passage vides si le lancement ne nomme aucun contrat ; verdict vide
    # s'il est illisible ; modifications vide pour un contrat « introuvable ».
    "evaluations": [("session", "VARCHAR"), ("contrat", "VARCHAR"), ("passage", "BIGINT"),
                    ("verdict", "VARCHAR"), ("cout", "DECIMAL(18,2)"), ("jour", "DATE")],
    "contrats": [("contrat", "VARCHAR"), ("projet", "VARCHAR"), ("ouvert", "DATE"),
                 ("statut", "VARCHAR"), ("modifications", "BIGINT"), ("clos", "DATE"),
                 ("successeur", "VARCHAR"), ("defauts_echappes", "BIGINT")],
    # Version 3. decisions : décisions possibles du hook, séparées par « | » ; actif : oui | non.
    "hooks": [("hook", "VARCHAR"), ("decisions", "VARCHAR"), ("journalise_depuis", "DATE"),
              ("actif", "VARCHAR")],
    # Version 4. changements : un objet du harness changé par un commit (identifiant vide s'il
    # portait un nom de projet réel) ; connaissances : pages créées par jour et par type.
    "changements": [("changement", "VARCHAR"), ("jour", "DATE"), ("objet", "VARCHAR"),
                    ("identifiant", "VARCHAR"), ("nature", "VARCHAR"), ("decision", "VARCHAR")],
    "connaissances": [("jour", "DATE"), ("type", "VARCHAR"), ("notes", "BIGINT")],
}
FILLES = ["sous_agents", "modeles", "outils", "skills", "verdicts", "evaluations"]
# Effectifs annoncés par export.json pour chaque table qui en a un.
ANNONCES = ["sessions", "barrieres", "evaluations", "contrats", "hooks", "changements"]
# Effectifs qu'export.json met à null quand leur source (historique git) manquait à l'export.
SOURCES = {"changements": "changements", "notes": "connaissances"}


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
    contrats_absents: list[str] = field(default_factory=list)
    rangs_annules: int = 0
    evenements_absents: list[str] = field(default_factory=list)
    hooks_absents: list[str] = field(default_factory=list)
    changements_absents: list[str] = field(default_factory=list)
    sources_absentes: list[str] = field(default_factory=list)
    barrieres_v2_remplacees: int = 0
    barrieres_session_absente: int = 0
    effectifs: dict[str, int] = field(default_factory=dict)

    def messages(self) -> list[str]:
        """Lignes à afficher ; la session absente est nommée, pas seulement comptée."""
        lignes = [f"Ingestion n° {self.numero} (export du {self.genere_le}) : "
                  f"{self.nouvelles} session(s) nouvelle(s), {self.remplacees} remplacée(s)."]
        lignes += [f"SIGNAL : session {s} présente en base, absente de l'export ; conservée "
                   f"(défaut amont probable, à demander au harness)." for s in self.absentes]
        if self.rangs_annules:
            lignes.append(f"SIGNAL : {self.rangs_annules} passage(s) de session(s) absente(s) gardé(s) "
                          f"sans rang (passage NULL) : l'export a renuméroté leurs contrats.")
        lignes += [f"SIGNAL : contrat {c} présent en base, absent de l'export ; conservé avec son "
                   f"dernier statut connu." for c in self.contrats_absents]
        lignes += [f"SIGNAL : événement de barrière {e} présent en base, absent de l'export ; "
                   f"conservé (le journal ne fait que s'allonger)." for e in self.evenements_absents]
        lignes += [f"SIGNAL : hook {h} présent en base, absent de l'export ; conservé." for h in self.hooks_absents]
        lignes += [f"SIGNAL : changement {c} présent en base, absent de l'export ; conservé."
                   for c in self.changements_absents]
        lignes += [f"SIGNAL : source « {s} » absente de l'export (null dans export.json) ; "
                   f"rien n'est mesuré, ce n'est pas un zéro." for s in self.sources_absentes]
        if self.barrieres_v2_remplacees:
            lignes.append(f"Migration : {self.barrieres_v2_remplacees} barrière(s) sans `evenement` "
                          f"(ingestion v2) remplacée(s) en bloc par celles de l'export.")
        if self.barrieres_session_absente:
            lignes.append(f"SIGNAL : {self.barrieres_session_absente} barrière(s) dont la session manque à "
                          f"sessions.csv (session en cours à l'export) ; chargée(s), non rattachée(s).")
        lignes.append("Effectifs en base : " + ", ".join(f"{t} {n}" for t, n in self.effectifs.items()))
        return lignes


def lire_metadonnees(dossier: Path) -> dict:
    """Lit export.json et refuse tout export autre que la version 4, variante publique.

    Un export v1 à v3 est refusé : il lui manque des fichiers (evaluations.csv, contrats.csv,
    hooks.csv, changements.csv, connaissances.csv) ou des colonnes, et l'ingérer viderait une page
    sans erreur. La variante est contrôlée en plus de la version : `complete` et
    `public` partagent version_schema avec des colonnes différentes (debut/fin contre jour)."""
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
    # Base créée par une ingestion plus ancienne : les colonnes ajoutées depuis (v3 pour
    # barrieres, v4 pour presque toutes) manquent. Elles sont ajoutées vides, donc « inconnu »
    # pour une session conservée que l'export ne porte plus.
    existantes = set(con.execute("SELECT table_name, column_name FROM information_schema.columns "
                                 "WHERE table_schema = 'brut'").fetchall())
    for table, colonnes in COLONNES.items():
        for nom, typ in colonnes:
            if (table, nom) not in existantes:
                con.execute(f"ALTER TABLE brut.{table} ADD COLUMN {nom} {typ}")
    con.execute("""CREATE TABLE IF NOT EXISTS brut.ingestions (
        numero BIGINT, genere_le DATE, ingere_le DATE, table_nom VARCHAR,
        lignes_export BIGINT, lignes_base BIGINT)""")
    # Bornes du dernier export ingéré (une ligne, remplacée à chaque ingestion) : la fin de
    # `periode` borne la collecte des barrières ; sans elle, une semaine sans aucun événement en
    # fin de période disparaîtrait au lieu de valoir zéro.
    con.execute("""CREATE TABLE IF NOT EXISTS brut.export (
        genere_le DATE, periode_debut DATE, periode_fin DATE, barrieres_depuis DATE, notes BIGINT)""")
    # `notes` (v4) : total des pages de la base de connaissances, NULL si la source n'a pas été lue.
    con.execute("ALTER TABLE brut.export ADD COLUMN IF NOT EXISTS notes BIGINT")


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
    effectifs différents de ceux d'export.json, session ou contrat en double ou vide, ligne
    fille orpheline, évaluation d'un contrat inconnu, rang de passage en double, événement de
    barrière vide ou en double, barrière d'un hook absent de hooks.csv. Ces cas signalent un
    export tronqué ou un défaut de l'exporteur. Une barrière sans session connue n'en est pas
    un : la session était en cours au moment de l'export."""
    lus = {t: con.execute(f"SELECT count(*) FROM nouv_{t}").fetchone()[0] for t in ANNONCES}
    # `notes` est un total de pages, pas un nombre de lignes de connaissances.csv.
    lus["notes"] = con.execute("SELECT coalesce(sum(notes), 0) FROM nouv_connaissances").fetchone()[0]
    # null dans export.json : la source git manquait à l'export ; le CSV est alors vide.
    annonces = {t: 0 if t in SOURCES and t in meta and meta[t] is None else meta.get(t) for t in lus}
    if lus != annonces:
        ecarts = ", ".join(f"{t} {lus[t]} lu(es) pour {annonces[t]}" for t in lus if lus[t] != annonces[t])
        raise ErreurExport(f"export refusé : effectifs différents de ceux qu'export.json annonce ({ecarts})")
    for table, cle in (("sessions", "session"), ("contrats", "contrat"), ("barrieres", "evenement"),
                       ("hooks", "hook"), ("changements", "changement")):
        n, n_distinctes, n_vides = con.execute(
            f"SELECT count(*), count(DISTINCT {cle}), count(*) FILTER ({cle} IS NULL) "
            f"FROM nouv_{table}").fetchone()
        if n_distinctes != n or n_vides:
            raise ErreurExport(f"export refusé : identifiant {cle} en double ou vide dans {table}.csv")
    # connaissances n'a pas d'identifiant : une ligne par jour et par type (type vide admis).
    if con.execute("""SELECT count(*) FROM (SELECT 1 FROM nouv_connaissances
        GROUP BY jour, type HAVING count(*) > 1)""").fetchone()[0]:
        raise ErreurExport("export refusé : couple (jour, type) en double dans connaissances.csv")
    hooks_inconnus = con.execute("""SELECT count(*) FROM nouv_barrieres
        WHERE hook IS NULL OR hook NOT IN (SELECT hook FROM nouv_hooks)""").fetchone()[0]
    if hooks_inconnus:
        raise ErreurExport(f"export refusé : {hooks_inconnus} barrière(s) d'un hook absent de hooks.csv")
    inconnus = con.execute("""SELECT count(*) FROM nouv_evaluations WHERE contrat IS NOT NULL
        AND contrat NOT IN (SELECT contrat FROM nouv_contrats)""").fetchone()[0]
    if inconnus:
        raise ErreurExport(f"export refusé : {inconnus} évaluation(s) d'un contrat absent de contrats.csv")
    doubles = con.execute("""SELECT count(*) FROM (SELECT contrat, passage FROM nouv_evaluations
        WHERE contrat IS NOT NULL GROUP BY ALL HAVING count(*) > 1)""").fetchone()[0]
    if doubles:
        raise ErreurExport(f"export refusé : {doubles} couple(s) (contrat, passage) en double dans evaluations.csv")
    for table in FILLES:
        orphelines = con.execute(f"""SELECT count(*) FROM nouv_{table}
            WHERE session IS NULL OR session NOT IN (SELECT session FROM nouv_sessions)""").fetchone()[0]
        if orphelines:
            raise ErreurExport(f"export refusé : {orphelines} ligne(s) de {table}.csv sans session connue")


def ingerer(dossier: Path, base: Path = BASE_DEFAUT) -> Rapport:
    """Ingère l'export de `dossier` dans `base` (créée si absente) et rend le rapport.

    Ordre : contrôles sans connexion (export.json, en-têtes), puis une transaction qui lit les
    CSV, contrôle leur cohérence, remplace les sessions de l'export et leurs lignes filles,
    remplace les contrats, les barrières, les hooks et les changements par leur clé, les
    connaissances en bloc, et trace l'ingestion. Toute erreur annule la transaction."""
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
            # Passages des sessions absentes : conservés, rang retiré (voir l'en-tête). Compté
            # avant la mise à jour pour que le signal ne nomme que les rangs encore présents.
            rapport.rangs_annules = con.execute("""SELECT count(*) FROM brut.evaluations
                WHERE passage IS NOT NULL AND session NOT IN (SELECT session FROM nouv_sessions)""").fetchone()[0]
            con.execute("""UPDATE brut.evaluations SET passage = NULL
                WHERE session NOT IN (SELECT session FROM nouv_sessions)""")
            rapport.contrats_absents = [c for (c,) in con.execute(
                "SELECT contrat FROM brut.contrats EXCEPT SELECT contrat FROM nouv_contrats ORDER BY 1"
            ).fetchall()]
            con.execute("DELETE FROM brut.contrats WHERE contrat IN (SELECT contrat FROM nouv_contrats)")
            con.execute("INSERT INTO brut.contrats SELECT * FROM nouv_contrats")
            # Barrières : celles d'une ingestion v2 (sans clé) partent en bloc, puis remplacement
            # par `evenement`. Les événements absents sont relevés avant le DELETE, qui ne les
            # touche pas : ils restent en base.
            rapport.barrieres_v2_remplacees = con.execute(
                "SELECT count(*) FROM brut.barrieres WHERE evenement IS NULL").fetchone()[0]
            con.execute("DELETE FROM brut.barrieres WHERE evenement IS NULL")
            rapport.evenements_absents = [e for (e,) in con.execute(
                "SELECT evenement FROM brut.barrieres EXCEPT SELECT evenement FROM nouv_barrieres ORDER BY 1"
            ).fetchall()]
            con.execute("DELETE FROM brut.barrieres WHERE evenement IN (SELECT evenement FROM nouv_barrieres)")
            con.execute("INSERT INTO brut.barrieres SELECT * FROM nouv_barrieres")
            rapport.barrieres_session_absente = con.execute("""SELECT count(*) FROM nouv_barrieres
                WHERE session IS NULL OR session NOT IN (SELECT session FROM nouv_sessions)""").fetchone()[0]
            rapport.hooks_absents = [h for (h,) in con.execute(
                "SELECT hook FROM brut.hooks EXCEPT SELECT hook FROM nouv_hooks ORDER BY 1").fetchall()]
            con.execute("DELETE FROM brut.hooks WHERE hook IN (SELECT hook FROM nouv_hooks)")
            con.execute("INSERT INTO brut.hooks SELECT * FROM nouv_hooks")
            # Source absente (null) : la table est vide dans l'export, mais la base garde ce qu'elle
            # sait déjà. Un effacement ferait passer « non lu » pour « rien ».
            rapport.sources_absentes = [t for cle, t in SOURCES.items() if meta[cle] is None]
            if "changements" not in rapport.sources_absentes:
                rapport.changements_absents = [c for (c,) in con.execute(
                    "SELECT changement FROM brut.changements EXCEPT SELECT changement FROM nouv_changements "
                    "ORDER BY 1").fetchall()]
                con.execute("DELETE FROM brut.changements WHERE changement IN "
                            "(SELECT changement FROM nouv_changements)")
                con.execute("INSERT INTO brut.changements SELECT * FROM nouv_changements")
            if "connaissances" not in rapport.sources_absentes:
                con.execute("DELETE FROM brut.connaissances")
                con.execute("INSERT INTO brut.connaissances SELECT * FROM nouv_connaissances")
            con.execute("DELETE FROM brut.export")
            periode = meta.get("periode") or [None, None]
            con.execute("INSERT INTO brut.export VALUES (?, ?, ?, ?, ?)",
                        [meta.get("genere_le"), periode[0], periode[1], meta.get("barrieres_depuis"),
                         meta["notes"]])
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
