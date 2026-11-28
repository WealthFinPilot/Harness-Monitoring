"""Tests du critère C1 : ingestion rejouable sans doublon, sur le jeu synthétique v1 puis v2.

Les effectifs attendus sont recalculés ici depuis les CSV avec le module csv, sans passer par
le code d'ingestion : un test qui réutiliserait ses requêtes validerait ses propres erreurs.
C1 modifié le 2026-11-27 (option A) : attendu = v2 + lignes de la session absente, conservée.
"""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import duckdb
import pytest

from pipeline.ingestion import COLONNES, FILLES, ErreurExport, ingerer
from pipeline.synthetique import S_ABSENTE, S_MODIFIEE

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
    assert effectifs(base) == attendu
    assert attendu["sessions"] == 11


def test_zero_doublon(base_v1_v2_v2):
    """Aucune session en double, ni aucune clé composite de ligne fille."""
    base, _ = base_v1_v2_v2
    cles = {"sessions": "session", "sous_agents": "session, type",
            "modeles": "session, role, modele", "outils": "session, outil",
            "skills": "session, skill", "verdicts": "session, verdict"}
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
    assert rapport.nouvelles == 0 and rapport.remplacees == 10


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
        assert con.execute("SELECT count(DISTINCT numero), count(*) FROM brut.ingestions").fetchone() == (3, 21)
        assert con.execute("SELECT typeof(ingere_le) FROM brut.ingestions LIMIT 1").fetchone()[0] == "DATE"


# --- Refus -----------------------------------------------------------------------------------

@pytest.mark.parametrize("cle, valeur, attendu", [
    ("version_schema", 2, "version_schema = 2"),
    ("variante", "complete", "variante = 'complete'"),
])
def test_export_refuse_avec_message_qui_le_nomme(tmp_path: Path, base: Path, cle, valeur, attendu):
    """Version ≠ 1 ou variante ≠ public : refus, message explicite, base intacte."""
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
    with pytest.raises(ErreurExport, match="export.json annonce 99"):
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
