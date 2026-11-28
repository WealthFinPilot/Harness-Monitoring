"""Tests du critère C1 (jalons 1 et 2) : ingestion rejouable sans doublon, sur le jeu synthétique
v1 puis v2 (deux états successifs du journal, tous deux au schéma 2 de l'export).

Les effectifs attendus sont recalculés ici depuis les CSV avec le module csv, sans passer par
le code d'ingestion : un test qui réutiliserait ses requêtes validerait ses propres erreurs.
C1 modifié le 2026-11-27 (option A) : attendu = v2 + lignes de la session absente, conservée.
Jalon 2, option A du 2026-11-28 : un contrat absent de la v2 est conservé et signalé.
"""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import duckdb
import pytest

from pipeline.ingestion import COLONNES, FILLES, ErreurExport, ingerer
from pipeline.synthetique import C_ABSENT, S_ABSENTE, S_ANTERIEURE, S_DECALEE, S_MODIFIEE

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
    """C1 (option A) : chaque table = v2 + lignes de la session absente ; barrieres = v2."""
    base, _ = base_v1_v2_v2
    attendu = {}
    for table in ["sessions", *FILLES]:
        absente = [l for l in lignes_csv(V1, table) if l["session"] == S_ABSENTE]
        attendu[table] = len(lignes_csv(V2, table)) + len(absente)
    attendu["barrieres"] = len(lignes_csv(V2, "barrieres"))
    attendu["contrats"] = len(lignes_csv(V2, "contrats")) + 1  # C_ABSENT, conservé
    assert effectifs(base) == attendu
    assert attendu["sessions"] == 13


def test_zero_doublon(base_v1_v2_v2):
    """Aucune session en double, ni aucune clé composite de ligne fille."""
    base, _ = base_v1_v2_v2
    cles = {"sessions": "session", "sous_agents": "session, type",
            "modeles": "session, role, modele", "outils": "session, outil",
            "skills": "session, skill", "verdicts": "session, verdict",
            "contrats": "contrat"}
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
            en_base = sorted(r[0] for r in con.execute(
                f"SELECT {colonne} FROM brut.{table} WHERE session = ?", [S_MODIFIEE]).fetchall())
            en_v2 = sorted(l[colonne] for l in lignes_csv(V2, table) if l["session"] == S_MODIFIEE)
            assert en_base == en_v2, table


def test_cout_de_la_session_modifiee_est_celui_de_v2(base_v1_v2_v2):
    """Le coût n'est ni celui de la v1 ni une somme v1 + v2."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        cp, csa = con.execute("SELECT cout_principal, cout_sous_agents FROM brut.sessions "
                              "WHERE session = ?", [S_MODIFIEE]).fetchone()
    ligne = next(l for l in lignes_csv(V2, "sessions") if l["session"] == S_MODIFIEE)
    assert (float(cp), float(csa)) == (float(ligne["cout_principal"]), float(ligne["cout_sous_agents"]))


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
        colonnes = ", ".join(nom for nom, _ in COLONNES["barrieres"])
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


def test_trace_des_ingestions(base_v1_v2_v2):
    """Trois passages tracés, une ligne par table et par passage, sans heure."""
    base, _ = base_v1_v2_v2
    with duckdb.connect(str(base), read_only=True) as con:
        assert con.execute("SELECT count(DISTINCT numero), count(*) FROM brut.ingestions").fetchone() == (3, 27)
        assert con.execute("SELECT typeof(ingere_le) FROM brut.ingestions LIMIT 1").fetchone()[0] == "DATE"


# --- Refus -----------------------------------------------------------------------------------

@pytest.mark.parametrize("cle, valeur, attendu", [
    ("version_schema", 1, "version_schema = 1"),
    ("variante", "complete", "variante = 'complete'"),
])
def test_export_refuse_avec_message_qui_le_nomme(tmp_path: Path, base: Path, cle, valeur, attendu):
    """Version ≠ 2 (export v1 compris) ou variante ≠ public : refus, message explicite, base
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


@pytest.mark.parametrize("cle", ["evaluations", "contrats"])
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
