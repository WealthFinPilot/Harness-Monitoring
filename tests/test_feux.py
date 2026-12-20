"""Critère C1 du jalon 4 : les feux sont justes sur cas connus, et leurs poids ne se lisent qu'à
un endroit (dbt/seeds/reglage_feux.csv).

Une seule exécution du pipeline sur la v2 synthétique, partagée par le module (une vingtaine de
secondes). Les probabilités SQL (lgamma) sont confrontées à un calcul Python d'une autre méthode :
fractions exactes pour la binomiale, récurrence des termes pour la loi de Poisson."""
from __future__ import annotations

import csv
import json
import math
import os
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import duckdb
import pytest

from pipeline.__main__ import executable_dbt, main

RACINE = Path(__file__).resolve().parents[1]
V2 = RACINE / "donnees" / "synthetique" / "v2"
DBT = RACINE / "dbt"


@pytest.fixture(scope="module")
def execution(tmp_path_factory):
    """Pipeline complet sur la v2 synthétique, dans un dossier temporaire."""
    dossier = tmp_path_factory.mktemp("feux")
    base, mart = dossier / "t.duckdb", dossier / "mart"
    mart.mkdir()
    code = main(["--export", str(V2), "--base", str(base), "--mart", str(mart), "--reconstruire"])
    assert code == 0
    return dossier, base, mart


def binom_inf(x: int, n: int, p: Fraction) -> float:
    return float(sum((math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(0, min(x, n) + 1)), Fraction(0)))


def binom_sup(x: int, n: int, p: Fraction) -> float:
    return float(sum((math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(max(x, 0), n + 1)), Fraction(0)))


def poisson_sup(x: int, mu: float) -> float:
    terme, somme = math.exp(-mu), 0.0
    for k in range(x):
        if k:
            terme *= mu / k
        somme += terme
    return max(0.0, 1.0 - somme)


def cas_calcules(base: Path) -> list[tuple]:
    with duckdb.connect(str(base), read_only=True) as con:
        return con.execute("SELECT cas, loi, sens, x, n, cible, probabilite, feu, feu_attendu "
                           "FROM verif.verif_cas_feux ORDER BY cas").fetchall()


def test_chaque_cas_de_reference_donne_le_feu_attendu(execution):
    """1 sur 1 → vert ; 200 sur 200 → rouge ; 192 sur 200 à 96 % → vert ; limites de part et
    d'autre pour la loi de Poisson et pour le rapport à la médiane : 19 cas, tous conformes."""
    cas = cas_calcules(execution[1])
    assert len(cas) == 19
    ecarts = [(c[0], c[7], c[8]) for c in cas if c[7] != c[8]]
    assert ecarts == []


def test_probabilites_sql_egales_au_calcul_exact(execution):
    """Chaque probabilité du SQL (lgamma) égale le calcul exact Python à 1e−9 près."""
    for cas, loi, sens, x, n, cible, proba, *_ in cas_calcules(execution[1]):
        if loi == "ratio":
            assert proba is None
            continue
        x = int(x)
        if loi == "binomiale":
            p = Fraction(str(cible))
            attendu = (min(binom_inf(x, int(n), p), binom_sup(x, int(n), p)) if sens == "bilateral"
                       else binom_inf(x, int(n), p))
        else:
            attendu = poisson_sup(x, float(cible))
        assert abs(proba - attendu) <= 1e-9, (cas, proba, attendu)


def test_probabilites_de_la_synthese_egales_au_calcul_exact(execution):
    """La probabilité du feu Contrôle du mart égale le calcul exact, à 1e−9 près."""
    _, _, mart = execution
    with duckdb.connect(":memory:") as con:
        ligne = con.execute(
            "SELECT premier_coup, apres_correction, tranche, probabilite FROM read_parquet(?) "
            "WHERE tuile = 'controle'", [(mart / "fait_synthese.parquet").as_posix()]).fetchone()
    assert ligne is not None
    pc, ac, tr, proba = ligne
    n, p0 = pc + ac + tr, Fraction(3, 4)
    assert abs(proba - min(binom_inf(pc, n, p0), binom_sup(pc, n, p0))) <= 1e-9


def test_maintenant_est_la_date_d_arret_de_l_export(execution):
    """dim_maintenant porte genere_le de l'export, pas la date du jour."""
    _, _, mart = execution
    attendu = json.loads((V2 / "export.json").read_text(encoding="utf-8"))["genere_le"]
    with duckdb.connect(":memory:") as con:
        lignes = con.execute("SELECT CAST(maintenant AS VARCHAR) FROM read_parquet(?)",
                             [(mart / "dim_maintenant.parquet").as_posix()]).fetchall()
    assert lignes == [(attendu,)]


def test_changer_un_poids_change_le_feu_sans_toucher_au_code(execution, tmp_path):
    """Seule la ligne controle_cible_premier_coup du seed passe de 0.75 à 0.99 : le feu Contrôle
    de la v2 synthétique (2 du premier coup sur 6) passe de vert à rouge. Le SQL de la copie est
    identique octet pour octet à celui du dépôt."""
    _, base, mart = execution
    copie = tmp_path / "dbt"
    shutil.copytree(DBT, copie, ignore=shutil.ignore_patterns("target", "logs"))
    seed = copie / "seeds" / "reglage_feux.csv"
    with seed.open(encoding="utf-8", newline="") as f:
        lignes = list(csv.DictReader(f))
    for l in lignes:
        if l["cle"] == "controle_cible_premier_coup":
            l["valeur"] = "0.99"
    with seed.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)
    for sql in DBT.rglob("*.sql"):
        if "target" in sql.parts or "logs" in sql.parts:
            continue
        assert (copie / sql.relative_to(DBT)).read_bytes() == sql.read_bytes()

    base2, mart2 = tmp_path / "t.duckdb", tmp_path / "mart"
    mart2.mkdir()
    shutil.copy(base, base2)
    env = {**os.environ, "HM_BASE": str(base2), "HM_MART": mart2.as_posix(), "DBT_USE_COLORS": "false"}
    commande = [executable_dbt(), "build", "--project-dir", str(copie), "--profiles-dir", str(copie),
                "--select", "reglage_feux+", "--exclude", "test_type:data"]
    assert subprocess.run(commande, env=env, cwd=copie, capture_output=True).returncode == 0

    def feu(dossier: Path) -> str:
        with duckdb.connect(":memory:") as con:
            ligne = con.execute("SELECT feu FROM read_parquet(?) WHERE tuile = 'controle'",
                                [(dossier / "fait_synthese.parquet").as_posix()]).fetchone()
        assert ligne is not None
        return ligne[0]
    assert (feu(mart), feu(mart2)) == ("vert", "rouge")


def feux_du_mart(mart: Path) -> dict[str, str]:
    """Feu de chaque tuile de fait_synthese.parquet, par nom de tuile."""
    with duckdb.connect(":memory:") as con:
        return dict(con.execute("SELECT tuile, feu FROM read_parquet(?)",
                                [(mart / "fait_synthese.parquet").as_posix()]).fetchall())


def synthese_variante(tmp_path: Path, genere_le: str | None = None, sans_contrat: bool = False) -> dict[str, str]:
    """Pipeline complet sur une copie de la v2 synthétique, modifiée seulement là où le cas l'exige.
    genere_le : date d'arrêt avancée ou reculée ; l'export reste cohérent, comme l'aurait produit
    l'exporteur ce jour-là (sessions, barrières, passages et contrats postérieurs retirés, lignes
    filles suivant leur session). sans_contrat : contrats et passages vidés. Les effectifs de
    export.json suivent, pour passer le recoupement d'ingestion."""
    export = tmp_path / "export"
    shutil.copytree(V2, export)
    meta = json.loads((export / "export.json").read_text(encoding="utf-8"))

    def lire(nom: str) -> tuple[list[str], list[dict[str, str]]]:
        with (export / f"{nom}.csv").open(encoding="utf-8", newline="") as f:
            lecteur = csv.DictReader(f)
            return list(lecteur.fieldnames or []), list(lecteur)

    def ecrire(nom: str, colonnes: list[str], lignes: list[dict[str, str]]) -> None:
        with (export / f"{nom}.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=colonnes, lineterminator="\n")
            w.writeheader()
            w.writerows(lignes)

    def garder(nom: str, condition) -> list[dict[str, str]]:
        colonnes, lignes = lire(nom)
        gardees = [l for l in lignes if condition(l)]
        ecrire(nom, colonnes, gardees)
        if nom in meta and isinstance(meta[nom], int):
            meta[nom] = len(gardees)
        return gardees

    if genere_le:
        meta["genere_le"] = genere_le
        meta["periode"][1] = genere_le
        sessions = {l["session"] for l in garder("sessions", lambda l: l["jour"] <= genere_le)}
        for fille in ("sous_agents", "modeles", "outils", "skills", "verdicts"):
            garder(fille, lambda l: l["session"] in sessions)
        garder("barrieres", lambda l: l["jour"] <= genere_le)
        contrats = {l["contrat"] for l in garder("contrats", lambda l: l["ouvert"] <= genere_le)}
        garder("evaluations", lambda l: l["jour"] <= genere_le and l["session"] in sessions
               and (not l["contrat"] or l["contrat"] in contrats))
    if sans_contrat:
        garder("contrats", lambda l: False)
        garder("evaluations", lambda l: False)
    (export / "export.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    base, mart = tmp_path / "t.duckdb", tmp_path / "mart"
    mart.mkdir()
    assert main(["--export", str(export), "--base", str(base), "--mart", str(mart), "--reconstruire"]) == 0
    return feux_du_mart(mart)


def test_gris_de_la_v2_consommation_sous_5_semaines_et_entretien(execution):
    """La v2 s'arrête le 2026-11-21 : 4 semaines closes et couvertes (S43 à S46), sous les 5
    qu'exige la tuile 1 → gris. La tuile 4 est grise tant que l'export ne distingue pas
    l'entretien. Les quatre tuiles sont présentes."""
    feux = feux_du_mart(execution[2])
    assert set(feux) == {"consommation", "controle", "barrieres", "entretien"}
    assert feux["consommation"] == "gris"
    assert feux["entretien"] == "gris"


def test_consommation_sort_du_gris_a_5_semaines_closes(tmp_path):
    """Même v2 arrêtée au lundi 2026-11-23 : S47 devient close, 5 semaines → la tuile 1 a un feu
    calculé (ni gris, ni absent). Limite franchie d'un jour, rien d'autre ne change."""
    feux = synthese_variante(tmp_path, genere_le="2026-11-23")
    assert feux["consommation"] in {"vert", "orange", "rouge"}


def test_consommation_grise_sans_aucune_semaine_close(tmp_path):
    """Arrêt au 2026-10-20 : aucune semaine close et couverte. La tuile 1 reste présente, en gris,
    au lieu de disparaître de la synthèse."""
    feux = synthese_variante(tmp_path, genere_le="2026-10-20")
    assert feux.get("consommation") == "gris"


def test_controle_gris_sans_contrat(tmp_path):
    """Aucun contrat ni passage d'évaluateur : la tuile 2 est grise (branche n = 0), jamais verte."""
    feux = synthese_variante(tmp_path, sans_contrat=True)
    assert feux["controle"] == "gris"
    assert feux["entretien"] == "gris"


def test_recoupement_synthese_sans_ecart(execution):
    """C2 sur le synthétique : chaque indicateur de la synthèse est égal entre CSV et Parquet."""
    from outils.recoupement_synthese import main as recouper
    _, _, mart = execution
    assert recouper(["--export", str(V2), "--mart", str(mart)]) == 0


def test_recoupement_echoue_sur_un_defaut_plante(execution, tmp_path):
    """Témoin : un feu falsifié dans le Parquet de la synthèse fait sortir le recoupement en 1."""
    from outils.recoupement_synthese import main as recouper
    _, _, mart = execution
    faux = tmp_path / "mart"
    shutil.copytree(mart, faux)
    cible = (faux / "fait_synthese.parquet").as_posix()
    with duckdb.connect(":memory:") as con:
        con.execute(f"CREATE TABLE t AS SELECT * FROM read_parquet('{cible}')")
        con.execute("UPDATE t SET feu = 'rouge' WHERE tuile = 'barrieres'")
        con.execute(f"COPY t TO '{cible}' (FORMAT parquet)")
    assert recouper(["--export", str(V2), "--mart", str(faux)]) == 1
