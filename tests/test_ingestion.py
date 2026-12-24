"""Ingestion rejouable sans doublon, sur le jeu synthétique v1 puis v2 (deux états successifs du
journal, tous deux au schéma 5 de l'export), et refus de tout autre export.

Les effectifs attendus sont recalculés ici depuis les CSV avec le module csv, sans passer par
le code d'ingestion : un test qui réutiliserait ses requêtes validerait ses propres erreurs.
C1 modifié le 2026-11-27 (option A) : attendu = v2 + lignes de la session absente, conservée.
Jalon 2, option A du 2026-11-28 : un contrat absent de la v2 est conservé et signalé.
Jalon 3 : barrières par `evenement` et hooks par `hook`, absents conservés et signalés.
Jalon 5 : changements par `changement` (absent conservé), connaissances en bloc.
Jalon 7 : export v5, rattachements et efforts filles de la session, revues et décisions en bloc,
refus de la v4 et de toute autre version, base d'un ancien schéma laissée intacte.
"""
from __future__ import annotations

import csv
import json
import shutil
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from pipeline.__main__ import reconstruire
from pipeline.ingestion import BLOCS, COLONNES, FILLES, ErreurExport, ingerer
from pipeline.synthetique import (B_ABSENTE, C_ABSENT, CH_ABSENT, H_ABSENT, S_ABSENTE, S_ANTERIEURE, S_DECALEE,
                                  S_EN_COURS, S_MODIFIEE)

SYNTH = Path(__file__).resolve().parents[1] / "donnees" / "synthetique"
V1, V2 = SYNTH / "v1", SYNTH / "v2"


def lignes_csv(dossier: Path, table: str) -> list[dict]:
    """Lignes d'un CSV du jeu synthétique, en dictionnaires de chaînes."""
    with (dossier / f"{table}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def effectifs(base: Path) -> dict[str, int]:
    """Nombre de lignes de chaque table brute."""
    with duckdb.connect(str(base), read_only=True) as con:
        return {t: con.execute(f"SELECT count(*) FROM brut.{t}").fetchone()[0] for t in COLONNES}


def contenu(base: Path) -> dict[str, list[tuple]]:
    """Contenu trié de chaque table brute, pour comparer deux états de la base."""
    with duckdb.connect(str(base), read_only=True) as con:
        return {t: con.execute(f"SELECT * FROM brut.{t} ORDER BY ALL").fetchall() for t in COLONNES}


@pytest.fixture
def base(tmp_path: Path) -> Path:
    """Chemin d'une base vide, propre à chaque test."""
    return tmp_path / "test.duckdb"


@pytest.fixture
def base_v1_v2_v2(base: Path):
    """Base après la séquence de C1 : v1, v2, v2 ; rend la base et les trois rapports."""
    rapports = [ingerer(V1, base), ingerer(V2, base), ingerer(V2, base)]
    return base, rapports


def copie_export(source: Path, cible: Path, **modifs) -> Path:
    """Copie un export synthétique et modifie des clés de son export.json."""
    shutil.copytree(source, cible)
    meta = json.loads((cible / "export.json").read_text(encoding="utf-8"))
    meta.update(modifs)
    (cible / "export.json").write_text(json.dumps(meta), encoding="utf-8")
    return cible


# --- Séquence v1, v2, v2 ---------------------------------------------------------------------

def test_jeu_synthetique_porte_les_cas_pieges():
    """Garde-fou : sans ces cas dans les données, les tests suivants ne prouveraient rien."""
    s1 = {l["session"] for l in lignes_csv(V1, "sessions")}
    s2 = {l["session"] for l in lignes_csv(V2, "sessions")}
    assert S_ABSENTE in s1 - s2
    assert S_MODIFIEE in s1 & s2
    sa1 = {l["type"] for l in lignes_csv(V1, "sous_agents") if l["session"] == S_MODIFIEE}
    sa2 = {l["type"] for l in lignes_csv(V2, "sous_agents") if l["session"] == S_MODIFIEE}
    assert sa1 != sa2


def test_effectifs_egaux_a_v2_plus_session_absente(base_v1_v2_v2):
    """C1 (option A) : chaque table = v2 + lignes de la session absente ; barrières et hooks =
    v2 + l'élément disparu de la v2, conservé."""
    base, _ = base_v1_v2_v2
    attendu = {}
    for table in ["sessions", *FILLES]:
        absente = [l for l in lignes_csv(V1, table) if l["session"] == S_ABSENTE]
        attendu[table] = len(lignes_csv(V2, table)) + len(absente)
    attendu["barrieres"] = len(lignes_csv(V2, "barrieres")) + 1  # B_ABSENTE, conservée
    attendu["hooks"] = len(lignes_csv(V2, "hooks")) + 1          # H_ABSENT, conservé
    attendu["contrats"] = len(lignes_csv(V2, "contrats")) + 1  # C_ABSENT, conservé
    attendu["changements"] = len(lignes_csv(V2, "changements")) + 1  # CH_ABSENT, conservé
    for table in [*BLOCS, "connaissances"]:                        # remplacées en bloc
        attendu[table] = len(lignes_csv(V2, table))
    assert effectifs(base) == attendu
    assert attendu["sessions"] == 13


def test_zero_doublon(base_v1_v2_v2):
    """Aucune session en double, ni aucune clé composite de ligne fille."""
    base, _ = base_v1_v2_v2
    cles = {"sessions": "session", "sous_agents": "session, type",
            "modeles": "session, role, modele", "outils": "session, outil",
            "skills": "session, skill", "verdicts": "session, verdict",
            "contrats": "contrat", "barrieres": "evenement", "hooks": "hook",
            "changements": "changement", "connaissances": "jour, type", "efforts": "session, effort",
            "sessions_contrats": "session, contrat", "revues": "mois, mesure", "decisions": "mois, rang"}
    with duckdb.connect(str(base), read_only=True) as con:
        for table, cle in cles.items():
            doublons = con.execute(f"SELECT count(*) FROM (SELECT {cle} FROM brut.{table} "
                                   f"GROUP BY ALL HAVING count(*) > 1)").fetchone()[0]
            assert doublons == 0, table


def test_lignes_filles_de_la_session_modifiee_remplacees(base_v1_v2_v2):
    """La session modifiée porte exactement ses lignes v2, dans chaque table fille."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        for table in FILLES:
            colonne = COLONNES[table][1][0]
            en_base = sorted(str(r[0]) for r in con.execute(
                f"SELECT {colonne} FROM brut.{table} WHERE session = ?", [S_MODIFIEE]).fetchall())
            en_v2 = sorted(l[colonne] for l in lignes_csv(V2, table) if l["session"] == S_MODIFIEE)
            assert en_base == en_v2, table


def test_montants_de_la_session_modifiee_sont_ceux_de_v2(base_v1_v2_v2):
    """Les montants ne sont ni ceux de la v1 ni une somme v1 + v2, exacts à 6 décimales."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        en_base = con.execute("SELECT usd_principal, usd_sous_agents, usd_interne FROM brut.sessions "
                              "WHERE session = ?", [S_MODIFIEE]).fetchone()
    ligne = next(l for l in lignes_csv(V2, "sessions") if l["session"] == S_MODIFIEE)
    assert en_base == tuple(Decimal(ligne[c]) for c in ("usd_principal", "usd_sous_agents", "usd_interne"))


def test_decisions_et_revues_remplacees_en_bloc(base_v1_v2_v2):
    """La proposition de la v1 ne survit pas à la v2 : la base porte exactement les blocs v2."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        regles = [r for (r,) in con.execute("SELECT regle FROM brut.decisions ORDER BY ALL").fetchall()]
        mesures = con.execute("SELECT count(*) FROM brut.revues").fetchone()[0]
    assert [l["regle"] for l in lignes_csv(V1, "decisions")] != [l["regle"] for l in lignes_csv(V2, "decisions")]
    assert regles == [l["regle"] for l in lignes_csv(V2, "decisions")]
    assert mesures == len(lignes_csv(V2, "revues"))


def test_session_absente_signalee_et_conservee(base_v1_v2_v2):
    """Signalée à chaque ingestion de la v2, nommée dans le message, toujours en base."""
    base, (r1, r2, r3) = base_v1_v2_v2
    assert r1.absentes == []
    assert r2.absentes == r3.absentes == [S_ABSENTE]
    assert any(S_ABSENTE in m and "SIGNAL" in m for m in r2.messages())
    with duckdb.connect(str(base), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM brut.sessions WHERE session = ?",
                           [S_ABSENTE]).fetchone()[0] == 1


def test_seconde_ingestion_v2_ne_change_rien(base: Path):
    """Rejouer le même export laisse la base identique, ligne pour ligne."""
    ingerer(V1, base)
    ingerer(V2, base)
    avant = contenu(base)
    rapport = ingerer(V2, base)
    assert contenu(base) == avant
    assert rapport.nouvelles == 0 and rapport.remplacees == 12


def test_barrieres_identiques_le_meme_jour_gardees(base_v1_v2_v2):
    """Deux déclenchements identiques le même jour sont deux lignes, pas un doublon."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        colonnes = ", ".join(nom for nom, _ in COLONNES["barrieres"] if nom not in ("evenement", "categorie"))
        maximum = con.execute(f"SELECT max(n) FROM (SELECT count(*) n FROM brut.barrieres "
                              f"GROUP BY {colonnes})").fetchone()[0]
    assert maximum == 2


def test_valeur_absente_lue_comme_null(base: Path):
    """Champ vide = NULL, jamais 0 ni chaîne vide (une absence n'est pas un zéro)."""
    ingerer(V2, base)
    with duckdb.connect(str(base), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM brut.sessions WHERE duree_min IS NULL").fetchone()[0] == 1
        assert con.execute("SELECT count(*) FROM brut.barrieres WHERE agent = ''").fetchone()[0] == 0
        assert con.execute("SELECT count(*) FROM brut.barrieres WHERE session IS NULL").fetchone()[0] == 1
        assert con.execute("SELECT count(*) FROM brut.barrieres WHERE evenement IS NULL").fetchone()[0] == 0


def test_trace_des_ingestions(base_v1_v2_v2):
    """Trois passages tracés, une ligne par table (seize) et par passage, sans heure."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        assert con.execute("SELECT count(DISTINCT numero), count(*) FROM brut.ingestions").fetchone() == (3, 3 * len(COLONNES)) == (3, 48)
        assert con.execute("SELECT typeof(ingere_le) FROM brut.ingestions LIMIT 1").fetchone()[0] == "DATE"


# --- Refus -----------------------------------------------------------------------------------

@pytest.mark.parametrize("cle, valeur, attendu", [
    ("version_schema", 1, "version_schema = 1"),
    ("version_schema", 3, "version_schema = 3"),
    ("version_schema", 4, "version_schema = 4"),
    ("version_schema", 6, "version_schema = 6"),
    ("variante", "complete", "variante = 'complete'"),
])
def test_export_refuse_avec_message_qui_le_nomme(tmp_path: Path, base: Path, cle, valeur, attendu):
    """Version ≠ 5 (l'export v4 compris) ou variante ≠ public : refus, message explicite, base
    intacte."""
    ingerer(V1, base)
    avant = contenu(base)
    export = copie_export(V2, tmp_path / "export", **{cle: valeur})
    with pytest.raises(ErreurExport, match=attendu.replace("(", r"\(")):
        ingerer(export, base)
    assert contenu(base) == avant


def test_entete_de_la_variante_complete_refusee(tmp_path: Path, base: Path):
    """Un sessions.csv à debut/fin (variante complète) étiqueté public est refusé."""
    export = copie_export(V2, tmp_path / "export")
    texte = (export / "sessions.csv").read_text(encoding="utf-8")
    (export / "sessions.csv").write_text(texte.replace("jour,duree_min", "debut,fin", 1), encoding="utf-8")
    with pytest.raises(ErreurExport, match="en-tête de sessions.csv"):
        ingerer(export, base)


def test_effectifs_incoherents_avec_export_json_refuses(tmp_path: Path, base: Path):
    """Un export tronqué (effectifs ≠ export.json) est refusé."""
    export = copie_export(V2, tmp_path / "export", sessions=99)
    with pytest.raises(ErreurExport, match="sessions 12 lu.es. pour 99"):
        ingerer(export, base)


def test_echec_en_cours_de_lecture_annule_tout(tmp_path: Path, base: Path):
    """Valeur non numérique dans une table fille : la transaction est annulée en entier."""
    ingerer(V1, base)
    avant = contenu(base)
    export = copie_export(V2, tmp_path / "export")
    lignes = (export / "outils.csv").read_text(encoding="utf-8").splitlines()
    lignes[1] = lignes[1].rsplit(",", 1)[0] + ",beaucoup"
    (export / "outils.csv").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    with pytest.raises(duckdb.Error):
        ingerer(export, base)
    assert contenu(base) == avant


# --- Jalon 2 : évaluations et contrats ------------------------------------------------------

def passages(base: Path, session: str) -> list[tuple]:
    """(contrat, passage, verdict) d'une session en base, triés."""
    with duckdb.connect(str(base), read_only=True) as con:
        return con.execute("SELECT contrat, passage, verdict FROM brut.evaluations WHERE session = ? "
                           "ORDER BY ALL", [session]).fetchall()


def passages_csv(dossier: Path, session: str) -> list[tuple]:
    """Même relevé, lu dans le CSV avec le module csv (champ vide → None)."""
    return sorted((l["contrat"] or None, int(l["passage"]) if l["passage"] else None, l["verdict"] or None)
                  for l in lignes_csv(dossier, "evaluations") if l["session"] == session)


def test_jeu_synthetique_porte_les_cas_pieges_v2():
    """Garde-fou du jalon 2 : rang décalé, collision de rang, contrat disparu, statut changé."""
    assert passages_csv(V1, S_DECALEE) == [("P02-C01", 1, "ACCEPTÉ")]
    assert passages_csv(V2, S_DECALEE) == [("P02-C01", 2, "ACCEPTÉ")]
    assert S_ANTERIEURE not in {l["session"] for l in lignes_csv(V1, "sessions")}
    assert passages_csv(V1, S_ABSENTE) == [("P03-C01", 1, "REFUSÉ")]
    assert ("P03-C01", "1") in {(l["contrat"], l["passage"]) for l in lignes_csv(V2, "evaluations")}
    assert C_ABSENT in {l["contrat"] for l in lignes_csv(V1, "contrats")} - {l["contrat"] for l in lignes_csv(V2, "contrats")}
    assert len(passages_csv(V1, S_MODIFIEE)) == 1 and len(passages_csv(V2, S_MODIFIEE)) == 2


def test_evaluations_de_la_session_modifiee_remplacees(base_v1_v2_v2):
    """(a) S_MODIFIEE porte exactement ses deux passages v2, sans copie du passage v1."""
    base, _ = base_v1_v2_v2
    assert passages(base, S_MODIFIEE) == passages_csv(V2, S_MODIFIEE)


def test_zero_doublon_contrat_passage(base_v1_v2_v2):
    """Aucun couple (contrat, passage) en double, malgré la session absente conservée."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        assert con.execute("""SELECT count(*) FROM (SELECT contrat, passage FROM brut.evaluations
            WHERE contrat IS NOT NULL AND passage IS NOT NULL GROUP BY ALL HAVING count(*) > 1)""").fetchone()[0] == 0


def test_rang_decale_repris_de_v2(base_v1_v2_v2):
    """(b) Session inchangée dont le passage passe du rang 1 au rang 2 : rang de la v2."""
    base, _ = base_v1_v2_v2
    assert passages(base, S_DECALEE) == [("P02-C01", 2, "ACCEPTÉ")]
    assert passages(base, S_ANTERIEURE) == [("P02-C01", 1, "REFUSÉ")]


def test_passage_de_la_session_absente_garde_sans_rang(base_v1_v2_v2):
    """Session absente : son passage reste en base, rang NULL, et la collision est signalée."""
    base, (r1, r2, r3) = base_v1_v2_v2
    assert passages(base, S_ABSENTE) == [("P03-C01", None, "REFUSÉ")]
    assert (r1.rangs_annules, r2.rangs_annules, r3.rangs_annules) == (0, 1, 0)
    assert any("sans rang" in m for m in r2.messages())


def test_contrats_remplaces_par_cle(base_v1_v2_v2):
    """(c) Statut mis à jour par la v2 ; contrat absent de la v2 conservé et signalé."""
    base, (r1, r2, r3) = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        statuts = dict(con.execute("SELECT contrat, statut FROM brut.contrats").fetchall())
    attendu = {l["contrat"]: l["statut"] for l in lignes_csv(V2, "contrats")}
    attendu[C_ABSENT] = next(l["statut"] for l in lignes_csv(V1, "contrats") if l["contrat"] == C_ABSENT)
    assert statuts == attendu
    assert statuts["harness-C02"] == "accepté"  # « ouvert » en v1
    assert r1.contrats_absents == [] and r2.contrats_absents == r3.contrats_absents == [C_ABSENT]
    assert any(C_ABSENT in m and "SIGNAL" in m for m in r2.messages())


def test_passage_sans_contrat_lu_comme_null(base: Path):
    """Passage sans contrat nommé : contrat, passage et verdict NULL, jamais chaîne vide ni 0."""
    ingerer(V2, base)
    with duckdb.connect(str(base), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM brut.evaluations WHERE contrat IS NULL "
                           "AND passage IS NULL AND verdict IS NULL").fetchone()[0] == 1
        assert con.execute("SELECT count(*) FROM brut.contrats WHERE modifications IS NULL").fetchone()[0] == 1


def reecrire_csv(export: Path, table: str, transformer) -> None:
    """Applique `transformer` à la liste des lignes (en-tête compris) d'un CSV copié."""
    fichier = export / f"{table}.csv"
    lignes = transformer(fichier.read_text(encoding="utf-8").splitlines())
    fichier.write_text("\n".join(lignes) + "\n", encoding="utf-8")


@pytest.mark.parametrize("cle", ["evaluations", "contrats", "liens"])
def test_effectif_v2_incoherent_refuse(tmp_path: Path, base: Path, cle):
    """Effectif evaluations ou contrats ≠ export.json : refus qui nomme la table."""
    export = copie_export(V2, tmp_path / "export", **{cle: 99})
    with pytest.raises(ErreurExport, match=f"{cle} .* pour 99"):
        ingerer(export, base)


def test_evaluation_d_un_contrat_inconnu_refusee(tmp_path: Path, base: Path):
    """Évaluation dont le contrat manque à contrats.csv : export tronqué, refusé."""
    export = copie_export(V2, tmp_path / "export")
    supprime = []
    def sans_p04(lignes):
        garde = [l for l in lignes if not l.startswith("P04-C01,")]
        supprime.append(len(lignes) - len(garde))
        return garde
    reecrire_csv(export, "contrats", sans_p04)
    meta = json.loads((export / "export.json").read_text(encoding="utf-8"))
    meta["contrats"] -= supprime[0]
    (export / "export.json").write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ErreurExport, match="contrat absent de contrats.csv"):
        ingerer(export, base)


def test_evaluation_orpheline_refusee(tmp_path: Path, base: Path):
    """Évaluation dont la session manque à sessions.csv : refusée."""
    export = copie_export(V2, tmp_path / "export")
    reecrire_csv(export, "evaluations", lambda l: l[:1] + ["ffffffffffff" + l[1][12:]] + l[2:])
    with pytest.raises(ErreurExport, match="evaluations.csv sans session connue"):
        ingerer(export, base)


def test_rang_en_double_refuse(tmp_path: Path, base: Path):
    """Deux passages au même rang d'un contrat : défaut de l'exporteur, refusé."""
    export = copie_export(V2, tmp_path / "export")
    reecrire_csv(export, "evaluations", lambda l: [x.replace("harness-C01,2,", "harness-C01,1,") for x in l])
    with pytest.raises(ErreurExport, match=r"\(contrat, passage\) en double"):
        ingerer(export, base)


# --- Jalon 3 : barrières par `evenement`, hooks par `hook` ---------------------------------------

def barrieres_csv(dossier: Path) -> dict[str, dict]:
    """Barrières d'un état synthétique, indexées par `evenement`."""
    return {l["evenement"]: l for l in lignes_csv(dossier, "barrieres")}


def evenement_absent() -> str:
    """`evenement` de B_ABSENTE, lu dans le CSV v1 (et non recalculé par le code testé)."""
    cle = B_ABSENTE[:7]
    return next(e for e, l in barrieres_csv(V1).items()
                if [l["jour"], l["hook"], l["decision"], l["outil"], l["agent"] or None,
                    l["projet"], l["session"] or None] == cle)


def test_jeu_synthetique_porte_les_cas_pieges_v3():
    """Garde-fou du jalon 3 : événement disparu, événements communs, session en cours, hook à
    zéro, actif qui change, hook disparu."""
    b1, b2 = barrieres_csv(V1), barrieres_csv(V2)
    assert evenement_absent() in set(b1) - set(b2)
    assert len(set(b1) & set(b2)) == len(b1) - 1
    sessions_v2 = {l["session"] for l in lignes_csv(V2, "sessions")}
    assert S_EN_COURS in {l["session"] for l in b2.values()} - sessions_v2
    h1 = {l["hook"]: l for l in lignes_csv(V1, "hooks")}
    h2 = {l["hook"]: l for l in lignes_csv(V2, "hooks")}
    assert (h1["protect-transcripts"]["actif"], h2["protect-transcripts"]["actif"]) == ("oui", "non")
    assert H_ABSENT in set(h1) - set(h2)
    assert "barriere-suppression" not in {l["hook"] for l in b2.values()}


def test_barrieres_remplacees_par_evenement(base_v1_v2_v2):
    """(a) Chaque événement de la v2 est en base une seule fois, avec ses valeurs v2."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        en_base = {e: (str(j), h, c) for e, j, h, c in con.execute(
            "SELECT evenement, jour, hook, categorie FROM brut.barrieres").fetchall()}
        assert con.execute("SELECT count(*) - count(DISTINCT evenement) FROM brut.barrieres").fetchone()[0] == 0
    for e, l in barrieres_csv(V2).items():
        assert en_base[e] == (l["jour"], l["hook"], l["categorie"])


def test_evenement_absent_conserve_et_signale(base_v1_v2_v2):
    """(b) B_ABSENTE, disparue de la v2, reste en base et est nommée à chaque ingestion v2."""
    base, (r1, r2, r3) = base_v1_v2_v2
    e = evenement_absent()
    assert r1.evenements_absents == [] and r2.evenements_absents == r3.evenements_absents == [e]
    assert any(e in m and "SIGNAL" in m for m in r2.messages())
    with duckdb.connect(str(base), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM brut.barrieres WHERE evenement = ?", [e]).fetchone()[0] == 1


def test_hooks_remplaces_par_cle(base_v1_v2_v2):
    """(d) `actif` mis à jour par la v2 ; hook absent de la v2 conservé et signalé."""
    base, (r1, r2, r3) = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        actifs = dict(con.execute("SELECT hook, actif FROM brut.hooks").fetchall())
    attendu = {l["hook"]: l["actif"] for l in lignes_csv(V2, "hooks")}
    attendu[H_ABSENT] = next(l["actif"] for l in lignes_csv(V1, "hooks") if l["hook"] == H_ABSENT)
    assert actifs == attendu
    assert actifs["protect-transcripts"] == "non"
    assert r1.hooks_absents == [] and r2.hooks_absents == r3.hooks_absents == [H_ABSENT]


def test_barriere_de_session_absente_chargee_et_signalee(base: Path):
    """Barrière d'une session en cours (absente de sessions.csv) ou sans session : chargée,
    comptée, signalée ; l'export n'est pas refusé."""
    rapport = ingerer(V2, base)
    attendu = sum(1 for l in lignes_csv(V2, "barrieres")
                  if l["session"] not in {s["session"] for s in lignes_csv(V2, "sessions")})
    assert rapport.barrieres_session_absente == attendu == 2
    assert any("session manque" in m for m in rapport.messages())
    with duckdb.connect(str(base), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM brut.barrieres WHERE session = ?", [S_EN_COURS]).fetchone()[0] == 1


@pytest.mark.parametrize("cle", ["barrieres", "hooks"])
def test_effectif_v3_incoherent_refuse(tmp_path: Path, base: Path, cle):
    """Effectif barrieres ou hooks ≠ export.json : refus qui nomme la table."""
    export = copie_export(V2, tmp_path / "export", **{cle: 99})
    with pytest.raises(ErreurExport, match=f"{cle} .* pour 99"):
        ingerer(export, base)


@pytest.mark.parametrize("cas", ["vide", "double"])
def test_evenement_vide_ou_en_double_refuse(tmp_path: Path, base: Path, cas):
    """`evenement` vide ou répété : la clé d'ingestion n'est plus fiable, l'export est refusé."""
    export = copie_export(V2, tmp_path / "export")
    def alterer(lignes):
        champs = [l.split(",") for l in lignes]
        champs[1][7] = "" if cas == "vide" else champs[2][7]
        return [",".join(c) for c in champs]
    reecrire_csv(export, "barrieres", alterer)
    with pytest.raises(ErreurExport, match="evenement en double ou vide dans barrieres.csv"):
        ingerer(export, base)


def test_barriere_d_un_hook_inconnu_refusee(tmp_path: Path, base: Path):
    """Barrière dont le hook manque à hooks.csv : inventaire incomplet, refusé."""
    export = copie_export(V2, tmp_path / "export")
    reecrire_csv(export, "barrieres", lambda l: [x.replace(",check-python,", ",hook-fantome,") for x in l])
    with pytest.raises(ErreurExport, match="hook absent de hooks.csv"):
        ingerer(export, base)


# --- Jalon 5 : changements et base de connaissances ----------------------------------------------

def somme(valeurs) -> Decimal:
    """Somme de champs CSV numériques, champ vide exclu."""
    return sum((Decimal(v) for v in valeurs if v != ""), Decimal(0))


def test_jeux_synthetiques_coherents_avec_eux_memes():
    """Garde-fou : les égalités que l'export réel respecte tiennent aussi dans les jeux (somme des
    quatre jetons, montants par modèle égaux à ceux de la session, parts d'une session à 1)."""
    for dossier in (V1, V2, SYNTH / "cas"):
        modeles = lignes_csv(dossier, "modeles")
        for s in lignes_csv(dossier, "sessions"):
            assert somme(s[c] for c in ("jetons_entree", "jetons_cache_ecrit", "jetons_cache_relu",
                                        "jetons_sortie")) == Decimal(s["jetons_bruts"])
            du_role = lambda role: somme(m["usd"] for m in modeles if m["session"] == s["session"] and m["role"] == role)
            assert du_role("sous-agent") == Decimal(s["usd_sous_agents"])
            assert du_role("interne") == Decimal(s["usd_interne"])
            if any(m["session"] == s["session"] and m["role"] == "principal" for m in modeles):
                assert du_role("principal") == Decimal(s["usd_principal"])
        parts: dict[str, float] = {}
        for l in lignes_csv(dossier, "sessions_contrats"):
            parts[l["session"]] = parts.get(l["session"], 0) + float(l["part"])
        assert all(abs(v - 1) < 1e-9 for v in parts.values())


def test_changements_par_cle_absent_conserve_et_signale(base_v1_v2_v2):
    """Un changement disparu de l'export reste en base et est nommé ; l'identifiant retiré par
    l'exporteur reste NULL."""
    base, (r1, r2, r3) = base_v1_v2_v2
    assert r1.changements_absents == [] and r2.changements_absents == r3.changements_absents == [CH_ABSENT]
    assert any(CH_ABSENT in m and "SIGNAL" in m for m in r2.messages())
    with duckdb.connect(str(base), read_only=True) as con:
        en_base = {r[0] for r in con.execute("SELECT changement FROM brut.changements").fetchall()}
        assert con.execute("SELECT count(*) FROM brut.changements WHERE identifiant IS NULL").fetchone()[0] == 1
    assert en_base == {l["changement"] for l in lignes_csv(V2, "changements")} | {CH_ABSENT}


def test_connaissances_remplacees_en_bloc(base_v1_v2_v2):
    """Compte corrigé et ligne disparue : la base porte exactement la v2, jamais v1 + v2."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        en_base = {(str(j), t or "", n) for j, t, n in con.execute("SELECT * FROM brut.connaissances").fetchall()}
    assert en_base == {(l["jour"], l["type"], int(l["notes"])) for l in lignes_csv(V2, "connaissances")}


@pytest.mark.parametrize("cle", ["changements", "notes"])
def test_effectif_de_source_incoherent_refuse(tmp_path: Path, base: Path, cle):
    """Changements (lignes) ou notes (somme des pages) ≠ export.json : refus."""
    export = copie_export(V2, tmp_path / "export", **{cle: 99})
    with pytest.raises(ErreurExport, match=f"{cle} .* pour 99"):
        ingerer(export, base)


def test_couple_jour_type_en_double_refuse(tmp_path: Path, base: Path):
    """Une ligne de connaissances répétée doublerait un compte : refus. Les deux lignes se
    partagent le total, donc l'effectif `notes` seul ne le verrait pas."""
    export = copie_export(V2, tmp_path / "export")
    reecrire_csv(export, "connaissances", lambda l: [x if ",lecon,4" not in x else x.replace(",4", ",2") + "\n"
                                                     + x.replace(",4", ",2") for x in l])
    with pytest.raises(ErreurExport, match=r"\(jour, type\) en double"):
        ingerer(export, base)


def test_source_absente_garde_la_base_et_le_dit(tmp_path: Path, base: Path):
    """changements et notes à null (historique git introuvable à l'export) : « non lu » n'est pas
    « rien ». La base garde ses lignes et le signale."""
    ingerer(V2, base)
    avant = contenu(base)
    export = copie_export(V2, tmp_path / "export", changements=None, notes=None)
    for table in ("changements", "connaissances"):
        reecrire_csv(export, table, lambda l: l[:1])
    rapport = ingerer(export, base)
    assert rapport.sources_absentes == ["changements", "connaissances"]
    assert contenu(base) == avant


# --- Jalon 7 : version 5 -------------------------------------------------------------------------

def test_export_v4_refuse_sans_toucher_la_base(tmp_path: Path, base: Path):
    """C2 : un export v4 est refusé, y compris avec --reconstruire, et la base reste intacte."""
    ingerer(V2, base)
    avant = contenu(base)
    octets = base.read_bytes()
    export = copie_export(V2, tmp_path / "export", version_schema=4)
    with pytest.raises(ErreurExport, match="version_schema = 4"):
        ingerer(export, base)
    with pytest.raises(ErreurExport, match="version_schema = 4"):
        reconstruire(export, base)
    assert contenu(base) == avant
    assert base.read_bytes() == octets
    assert not list(tmp_path.glob("*.neuve*"))


def test_reconstruire_garde_la_base_si_l_export_est_incoherent(tmp_path: Path, base: Path):
    """Un export v5 refusé pour incohérence ne détruit pas la base en place."""
    ingerer(V1, base)
    avant = contenu(base)
    export = copie_export(V2, tmp_path / "export", sessions=99)
    with pytest.raises(ErreurExport):
        reconstruire(export, base)
    assert contenu(base) == avant


def test_reconstruire_part_d_une_base_neuve(base: Path):
    """Après v1 puis reconstruction sur v2, la session disparue n'est plus là : base neuve."""
    ingerer(V1, base)
    rapport = reconstruire(V2, base)
    assert rapport.numero == 1 and rapport.absentes == []
    assert effectifs(base)["sessions"] == len(lignes_csv(V2, "sessions"))


def test_base_d_un_schema_anterieur_refusee_et_intacte(base: Path):
    """Base v4 (colonnes cout_*) : refus qui renvoie à --reconstruire, rien n'est écrit."""
    with duckdb.connect(str(base)) as con:
        con.execute("CREATE SCHEMA brut")
        con.execute("CREATE TABLE brut.sessions (session VARCHAR, projet VARCHAR, cout_principal DECIMAL(18,2))")
        con.execute("INSERT INTO brut.sessions VALUES ('aaaaaaaaaaaa', 'P01', 12.00)")
    octets = base.read_bytes()
    with pytest.raises(ErreurExport, match="--reconstruire"):
        ingerer(V2, base)
    assert base.read_bytes() == octets
    reconstruire(V2, base)
    assert effectifs(base)["sessions"] == len(lignes_csv(V2, "sessions"))


@pytest.mark.parametrize("cle", ["seuils", "revue_au", "plafond_boucle_pct"])
def test_export_sans_seuil_refuse(tmp_path: Path, base: Path, cle):
    """Le rapport lit les seuils dans export.json : sans eux, refus, jamais une valeur par défaut."""
    export = copie_export(V2, tmp_path / "export", **{cle: None})
    with pytest.raises(ErreurExport, match="ne porte pas"):
        ingerer(export, base)


def test_parts_qui_ne_somment_pas_a_un_refusees(tmp_path: Path, base: Path):
    """Une session partagée dont les parts font plus de 1 serait comptée deux fois : refus."""
    export = copie_export(V2, tmp_path / "export")
    reecrire_csv(export, "sessions_contrats", lambda l: l[:1] + [l[1].rsplit(",", 1)[0] + ",0.7"] + l[2:])
    with pytest.raises(ErreurExport, match="ne somment pas à 1"):
        ingerer(export, base)


@pytest.mark.parametrize("cas, motif", [("inconnue", "mesure\\(s\\) inconnue"), ("manquante", "revues.csv incomplet")])
def test_revue_incomplete_ou_inconnue_refusee(tmp_path: Path, base: Path, cas, motif):
    """Une mesure de plus ou de moins signale un harness qui a changé : refus."""
    export = copie_export(V2, tmp_path / "export")
    if cas == "inconnue":
        reecrire_csv(export, "revues", lambda l: [x.replace(",total,", ",nouvelle_mesure,") for x in l])
    else:
        reecrire_csv(export, "revues", lambda l: [x for x in l if ",total," not in x])
    with pytest.raises(ErreurExport, match=motif):
        ingerer(export, base)


def test_decision_au_dela_du_maximum_refusee(tmp_path: Path, base: Path):
    export = copie_export(V2, tmp_path / "export")
    reecrire_csv(export, "decisions", lambda l: l[:1] + [l[1].replace(",1,", ",4,", 1)] + l[2:])
    with pytest.raises(ErreurExport, match="rang hors de 1"):
        ingerer(export, base)
