"""Ingestion d'un export public du harness (version 5) dans la base DuckDB, rejouable sans doublon.

Règles (CLAUDE.md, « Règles de modélisation ») :
  - clé d'ingestion `session` : une session présente dans l'export remplace celle de la base,
    avec toutes ses lignes filles (sous_agents, modeles, outils, skills, verdicts, evaluations,
    efforts, sessions_contrats) ;
  - `contrats` est remplacé par sa clé `contrat`, `barrieres` par `evenement`, `hooks` par `hook`,
    `changements` par `changement` ; une ligne de la base absente de l'export est conservée et
    signalée : le journal du harness ne fait que s'allonger ;
  - `revues`, `decisions` et `connaissances` se remplacent en bloc : l'exporteur les recalcule en
    entier à chaque export, et une décision d'hier n'est plus une proposition d'aujourd'hui ;
  - une barrière dont la session manque à sessions.csv (session en cours au moment de l'export)
    est chargée et signalée, jamais refusée : ce n'est pas une ligne fille de la session ;
  - une session de la base absente de l'export est conservée et signalée. Ses évaluations sont
    conservées, mais leur `passage` devient NULL : l'exporteur calcule le rang sur l'ensemble des
    passages qu'il voit, et sans cette session il a renuméroté le contrat ;
  - tout se fait dans une seule transaction : un export illisible au milieu laisse la base
    exactement dans son état précédent ;
  - une base écrite par un schéma antérieur est refusée sans être touchée : ses montants sont
    dans une autre unité, elle se reconstruit (`python -m pipeline --reconstruire`).

Les tables brutes sont typées dès l'ingestion (colonnes déclarées, aucune détection
automatique) : sur un petit export, la détection devinerait VARCHAR pour une colonne entièrement
vide ou INTEGER pour un montant sans décimale.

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

VERSION_SCHEMA, VARIANTE = 5, "public"

# Schéma de la variante publique (en-tête d'exporter.py, version 5), dans l'ordre des CSV. Une
# seule définition sert au contrôle des en-têtes, à la lecture et à la création des tables.
# Montants en dollars (équivalent au tarif de l'API) : l'exporteur les arrondit à 6 décimales, le
# DECIMAL(18,6) les garde exacts, donc les sommes n'accumulent pas d'erreur de virgule flottante.
# `part` (rattachement d'une session à un contrat) est un quotient publié en entier : DOUBLE.
USD = "DECIMAL(18,6)"
JETONS = [("jetons_entree", "BIGINT"), ("jetons_cache_ecrit", "BIGINT"),
          ("jetons_cache_relu", "BIGINT"), ("jetons_sortie", "BIGINT")]
COLONNES: dict[str, list[tuple[str, str]]] = {
    "sessions": [("session", "VARCHAR"), ("projet", "VARCHAR"), ("jour", "DATE"),
                 ("duree_min", "BIGINT"), ("prompts", "BIGINT"), ("appels_api", "BIGINT"),
                 ("jetons_bruts", "BIGINT"), *JETONS, ("actif_min", "BIGINT"), ("nature", "VARCHAR"),
                 ("usd_principal", USD), ("usd_sous_agents", USD), ("usd_interne", USD),
                 ("interventions", "BIGINT"), ("appels_conduite", "BIGINT"),
                 ("contexte_somme", "BIGINT"), ("prefixe", "BIGINT")],
    "sous_agents": [("session", "VARCHAR"), ("type", "VARCHAR"), ("lancements", "BIGINT"),
                    ("appels_api", "BIGINT"), ("jetons_bruts", "BIGINT"), *JETONS, ("usd", USD),
                    ("relances", "BIGINT")],
    # role : principal | sous-agent | interne (appels que Claude Code n'écrit pas : ni appels ni jetons).
    "modeles": [("session", "VARCHAR"), ("role", "VARCHAR"), ("modele", "VARCHAR"),
                ("appels", "BIGINT"), ("jetons_bruts", "BIGINT"), ("usd", USD)],
    "outils": [("session", "VARCHAR"), ("outil", "VARCHAR"), ("appels", "BIGINT")],
    "skills": [("session", "VARCHAR"), ("skill", "VARCHAR"), ("appels", "BIGINT")],
    "verdicts": [("session", "VARCHAR"), ("verdict", "VARCHAR"), ("nombre", "BIGINT")],
    "barrieres": [("jour", "DATE"), ("hook", "VARCHAR"), ("decision", "VARCHAR"),
                  ("outil", "VARCHAR"), ("agent", "VARCHAR"), ("projet", "VARCHAR"),
                  ("session", "VARCHAR"), ("evenement", "VARCHAR"), ("categorie", "VARCHAR"),
                  ("reponse", "VARCHAR")],
    # contrat et passage vides si le lancement ne nomme aucun contrat ; verdict vide s'il est illisible.
    "evaluations": [("session", "VARCHAR"), ("contrat", "VARCHAR"), ("passage", "BIGINT"),
                    ("verdict", "VARCHAR"), ("jour", "DATE")],
    "contrats": [("contrat", "VARCHAR"), ("projet", "VARCHAR"), ("ouvert", "DATE"),
                 ("statut", "VARCHAR"), ("modifications", "BIGINT"), ("clos", "DATE"),
                 ("successeur", "VARCHAR"), ("defauts_echappes", "BIGINT"), ("criteres", "BIGINT")],
    "efforts": [("session", "VARCHAR"), ("effort", "VARCHAR"), ("usd", USD)],
    "sessions_contrats": [("session", "VARCHAR"), ("contrat", "VARCHAR"), ("part", "DOUBLE")],
    # La page de decider.py, une mesure par ligne. Valeur vide : non mesurable, jamais zéro.
    "revues": [("mois", "VARCHAR"), ("partiel", "VARCHAR"), ("mesure", "VARCHAR"),
               ("valeur", "DOUBLE"), ("bas", "DOUBLE"), ("haut", "DOUBLE"), ("effectif", "BIGINT"),
               ("changement", "VARCHAR")],
    # Décisions proposées (jamais décidées), dernier mois clos et mois en cours seulement.
    "decisions": [("mois", "VARCHAR"), ("rang", "BIGINT"), ("regle", "VARCHAR"),
                  ("action", "VARCHAR"), ("preuve", "VARCHAR"), ("effet", "VARCHAR"),
                  ("controle", "DATE")],
    "hooks": [("hook", "VARCHAR"), ("decisions", "VARCHAR"), ("journalise_depuis", "DATE"),
              ("actif", "VARCHAR")],
    "changements": [("changement", "VARCHAR"), ("jour", "DATE"), ("objet", "VARCHAR"),
                    ("identifiant", "VARCHAR"), ("nature", "VARCHAR"), ("decision", "VARCHAR")],
    "connaissances": [("jour", "DATE"), ("type", "VARCHAR"), ("notes", "BIGINT")],
}
FILLES = ["sous_agents", "modeles", "outils", "skills", "verdicts", "evaluations", "efforts",
          "sessions_contrats"]
# Tables recalculées en entier par l'exporteur : remplacées en bloc.
BLOCS = ["revues", "decisions"]
# Effectifs annoncés par export.json : clé d'export.json -> table comptée.
ANNONCES = {"sessions": "sessions", "barrieres": "barrieres", "evaluations": "evaluations",
            "contrats": "contrats", "hooks": "hooks", "changements": "changements",
            "liens": "sessions_contrats"}
# Effectifs qu'export.json met à null quand leur source (historique git) manquait à l'export.
SOURCES = {"changements": "changements", "notes": "connaissances"}
# Seuils des règles de decider.py : lus dans export.json, jamais recopiés dans le projet.
SEUILS = [("materialite", "DOUBLE"), ("plafond_outillage", "DOUBLE"), ("jalons_premier_passage", "BIGINT"),
          ("reussites_minimum", "BIGINT"), ("demandes_sans_refus", "BIGINT"), ("decisions_max", "BIGINT"),
          ("jalons_indice_minimum", "BIGINT")]
# Dernier export ingéré : une ligne.
EXPORT = [("genere_le", "DATE"), ("periode_debut", "DATE"), ("periode_fin", "DATE"),
          ("barrieres_depuis", "DATE"), ("notes", "BIGINT"), ("revue_au", "DATE"),
          ("plafond_boucle_pct", "DOUBLE"), *SEUILS]
# Mesures de revues.csv. Les onze premières sont recalculées en dbt et recoupées ; les deux
# dernières sont lues telles quelles.
MESURES_CALCULEES = ["total", "indice", "indice_avant", "defauts_echappes", "interventions", "prefixe",
                     "contexte", "cout_appel", "effort_fort", "hors_jalon", "outillage"]
MESURES_LUES = ["premier_passage", "decisions_en_attente"]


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
        if self.barrieres_session_absente:
            lignes.append(f"SIGNAL : {self.barrieres_session_absente} barrière(s) dont la session manque à "
                          f"sessions.csv (session en cours à l'export) ; chargée(s), non rattachée(s).")
        lignes.append("Effectifs en base : " + ", ".join(f"{t} {n}" for t, n in self.effectifs.items()))
        return lignes


def lire_metadonnees(dossier: Path) -> dict:
    """Lit export.json et refuse tout export autre que la version 5, variante publique.

    Un export v4 ou antérieur est refusé : ses montants sont dans l'ancienne unité et il lui manque
    les fichiers de l'analyse (revues, décisions, rattachements). La variante est contrôlée en plus
    de la version : `complete` et `public` partagent version_schema avec des colonnes différentes.
    Les seuils des règles doivent tous être là : le rapport les lit, il ne les connaît pas."""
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
    seuils = meta.get("seuils") or {}
    manquants = [cle for cle, _ in SEUILS if seuils.get(cle) is None]
    if manquants or meta.get("revue_au") is None or meta.get("plafond_boucle_pct") is None:
        absents = manquants + [c for c in ("revue_au", "plafond_boucle_pct") if meta.get(c) is None]
        raise ErreurExport(f"export refusé : export.json ne porte pas {', '.join(absents)}")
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


def tables_attendues() -> dict[str, list[tuple[str, str]]]:
    """Toutes les tables du schéma `brut`, avec leurs colonnes dans l'ordre."""
    return {**COLONNES,
            "ingestions": [("numero", "BIGINT"), ("genere_le", "DATE"), ("ingere_le", "DATE"),
                           ("table_nom", "VARCHAR"), ("lignes_export", "BIGINT"), ("lignes_base", "BIGINT")],
            "export": EXPORT}


def creer_tables(con: duckdb.DuckDBPyConnection) -> None:
    """Crée le schéma `brut` et ses tables si la base est neuve ; refuse une base d'un autre schéma.

    Le refus a lieu avant toute écriture : une base plus ancienne a les mêmes noms de tables avec
    d'autres colonnes, et l'ajouter colonne par colonne mélangerait deux unités de coût.

    Pas de PRIMARY KEY : l'unicité de `session` est contrôlée avant l'écriture et testée par
    dbt ; une contrainte d'index DuckDB gênerait le DELETE puis INSERT d'une même clé dans une
    seule transaction, qui est précisément le mécanisme de remplacement."""
    existantes: dict[str, list[str]] = {}
    for table, colonne in con.execute(
            "SELECT table_name, column_name FROM information_schema.columns "
            "WHERE table_schema = 'brut' ORDER BY table_name, ordinal_position").fetchall():
        existantes.setdefault(table, []).append(colonne)
    attendues = tables_attendues()
    autres = sorted(t for t, colonnes in existantes.items()
                    if t in attendues and colonnes != [nom for nom, _ in attendues[t]])
    if autres:
        raise ErreurExport(f"base d'un schéma antérieur (tables {', '.join(autres)}), laissée intacte : "
                           f"relancer avec --reconstruire")
    con.execute("CREATE SCHEMA IF NOT EXISTS brut")
    for table, colonnes in attendues.items():
        ddl = ", ".join(f"{nom} {typ}" for nom, typ in colonnes)
        con.execute(f"CREATE TABLE IF NOT EXISTS brut.{table} ({ddl})")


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
    effectifs différents de ceux d'export.json, clé vide ou en double, ligne fille orpheline,
    évaluation ou rattachement d'un contrat inconnu, parts d'une session qui ne somment pas à 1,
    rang de passage en double, barrière d'un hook absent de hooks.csv, mesure inconnue ou
    manquante dans revues.csv, décision au-delà du maximum. Ces cas signalent un export tronqué ou
    un défaut de l'exporteur. Une barrière sans session connue n'en est pas un : la session était
    en cours au moment de l'export."""
    def compte(requete: str, parametres: list | None = None) -> int:
        return con.execute(requete, parametres or []).fetchone()[0]

    lus = {cle: compte(f"SELECT count(*) FROM nouv_{table}") for cle, table in ANNONCES.items()}
    # `notes` est un total de pages, pas un nombre de lignes de connaissances.csv.
    lus["notes"] = compte("SELECT coalesce(sum(notes), 0) FROM nouv_connaissances")
    # null dans export.json : la source git manquait à l'export ; le CSV est alors vide.
    annonces = {t: 0 if t in SOURCES and t in meta and meta[t] is None else meta.get(t) for t in lus}
    if lus != annonces:
        ecarts = ", ".join(f"{t} {lus[t]} lu(es) pour {annonces[t]}" for t in lus if lus[t] != annonces[t])
        raise ErreurExport(f"export refusé : effectifs différents de ceux qu'export.json annonce ({ecarts})")
    for table, cles in (("sessions", "session"), ("contrats", "contrat"), ("barrieres", "evenement"),
                        ("hooks", "hook"), ("changements", "changement"), ("revues", "mois, mesure"),
                        ("decisions", "mois, rang"), ("efforts", "session, effort"),
                        ("sessions_contrats", "session, contrat")):
        vides = " OR ".join(f"{c.strip()} IS NULL" for c in cles.split(","))
        fautes = compte(f"SELECT count(*) FROM (SELECT 1 FROM nouv_{table} GROUP BY {cles} "
                        f"HAVING count(*) > 1) ") + compte(f"SELECT count(*) FROM nouv_{table} WHERE {vides}")
        if fautes:
            raise ErreurExport(f"export refusé : identifiant {cles} en double ou vide dans {table}.csv")
    # connaissances n'a pas d'identifiant : une ligne par jour et par type (type vide admis).
    if compte("SELECT count(*) FROM (SELECT 1 FROM nouv_connaissances GROUP BY jour, type HAVING count(*) > 1)"):
        raise ErreurExport("export refusé : couple (jour, type) en double dans connaissances.csv")
    hooks_inconnus = compte("SELECT count(*) FROM nouv_barrieres "
                            "WHERE hook IS NULL OR hook NOT IN (SELECT hook FROM nouv_hooks)")
    if hooks_inconnus:
        raise ErreurExport(f"export refusé : {hooks_inconnus} barrière(s) d'un hook absent de hooks.csv")
    for table, quoi in (("evaluations", "évaluation(s)"), ("sessions_contrats", "rattachement(s)")):
        inconnus = compte(f"SELECT count(*) FROM nouv_{table} WHERE contrat IS NOT NULL "
                          "AND contrat NOT IN (SELECT contrat FROM nouv_contrats)")
        if inconnus:
            raise ErreurExport(f"export refusé : {inconnus} {quoi} d'un contrat absent de contrats.csv")
    if compte("SELECT count(*) FROM (SELECT session FROM nouv_sessions_contrats GROUP BY session "
              "HAVING abs(sum(part) - 1) > 1e-6 OR min(part) < 0)"):
        raise ErreurExport("export refusé : les parts d'une session de sessions_contrats.csv ne somment pas à 1")
    doubles = compte("SELECT count(*) FROM (SELECT contrat, passage FROM nouv_evaluations "
                     "WHERE contrat IS NOT NULL GROUP BY ALL HAVING count(*) > 1)")
    if doubles:
        raise ErreurExport(f"export refusé : {doubles} couple(s) (contrat, passage) en double dans evaluations.csv")
    for table in FILLES:
        orphelines = compte(f"SELECT count(*) FROM nouv_{table} "
                            "WHERE session IS NULL OR session NOT IN (SELECT session FROM nouv_sessions)")
        if orphelines:
            raise ErreurExport(f"export refusé : {orphelines} ligne(s) de {table}.csv sans session connue")
    connues = MESURES_CALCULEES + MESURES_LUES
    inconnues = [m for (m,) in con.execute(
        "SELECT DISTINCT mesure FROM nouv_revues WHERE NOT list_contains(?, mesure) ORDER BY 1", [connues]).fetchall()]
    if inconnues:
        raise ErreurExport(f"export refusé : mesure(s) inconnue(s) dans revues.csv : {', '.join(inconnues)}")
    # Chaque mois qui a des sessions porte sa revue complète.
    incomplets = [m for (m,) in con.execute(
        "SELECT s.mois FROM (SELECT DISTINCT strftime(jour, '%Y-%m') AS mois FROM nouv_sessions) AS s "
        "LEFT JOIN nouv_revues AS r USING (mois) GROUP BY s.mois HAVING count(r.mesure) <> ? ORDER BY 1",
        [len(connues)]).fetchall()]
    if incomplets:
        raise ErreurExport(f"export refusé : revues.csv incomplet pour {', '.join(incomplets)}")
    maximum = meta["seuils"]["decisions_max"]
    if compte("SELECT count(*) FROM nouv_decisions WHERE rang < 1 OR rang > ?", [maximum]):
        raise ErreurExport(f"export refusé : decisions.csv porte un rang hors de 1 à {maximum}")


def ingerer(dossier: Path, base: Path = BASE_DEFAUT) -> Rapport:
    """Ingère l'export de `dossier` dans `base` (créée si absente) et rend le rapport.

    Ordre : contrôles sans connexion (export.json, en-têtes), puis une transaction qui lit les
    CSV, contrôle leur cohérence, remplace les sessions de l'export et leurs lignes filles,
    remplace les contrats, les barrières, les hooks et les changements par leur clé, les revues,
    les décisions et les connaissances en bloc, et trace l'ingestion. Toute erreur annule tout."""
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
            # Remplacement par clé : les absents sont relevés avant le DELETE, qui ne les touche pas.
            def par_cle(table: str, cle: str) -> list[str]:
                absents = [c for (c,) in con.execute(
                    f"SELECT {cle} FROM brut.{table} EXCEPT SELECT {cle} FROM nouv_{table} ORDER BY 1").fetchall()]
                con.execute(f"DELETE FROM brut.{table} WHERE {cle} IN (SELECT {cle} FROM nouv_{table})")
                con.execute(f"INSERT INTO brut.{table} SELECT * FROM nouv_{table}")
                return absents

            rapport.contrats_absents = par_cle("contrats", "contrat")
            rapport.evenements_absents = par_cle("barrieres", "evenement")
            rapport.hooks_absents = par_cle("hooks", "hook")
            rapport.barrieres_session_absente = con.execute("""SELECT count(*) FROM nouv_barrieres
                WHERE session IS NULL OR session NOT IN (SELECT session FROM nouv_sessions)""").fetchone()[0]
            # Source absente (null) : la table est vide dans l'export, mais la base garde ce qu'elle
            # sait déjà. Un effacement ferait passer « non lu » pour « rien ».
            rapport.sources_absentes = [t for cle, t in SOURCES.items() if meta[cle] is None]
            if "changements" not in rapport.sources_absentes:
                rapport.changements_absents = par_cle("changements", "changement")
            blocs = BLOCS + ([] if "connaissances" in rapport.sources_absentes else ["connaissances"])
            for table in blocs:
                con.execute(f"DELETE FROM brut.{table}")
                con.execute(f"INSERT INTO brut.{table} SELECT * FROM nouv_{table}")
            con.execute("DELETE FROM brut.export")
            periode = meta.get("periode") or [None, None]
            valeurs = [meta.get("genere_le"), periode[0], periode[1], meta.get("barrieres_depuis"),
                       meta["notes"], meta["revue_au"], meta["plafond_boucle_pct"],
                       *(meta["seuils"][cle] for cle, _ in SEUILS)]
            con.execute(f"INSERT INTO brut.export VALUES ({', '.join('?' * len(valeurs))})", valeurs)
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
