"""Bout en bout : `python -m pipeline` sur la v2 synthétique, puis le recoupement des marts, et un
écart planté que le recoupement doit voir.

Lent (dbt dans un sous-processus) : une exécution par module, partagée."""
from __future__ import annotations

import csv
from decimal import Decimal

import duckdb
import pytest

from outils.recoupement_revue import main as recouper
from pipeline.__main__ import main, marts_attendus
from tests.commun import CAS, V2, copier, mart_lignes, reecrire, revue


@pytest.fixture(scope="module")
def execution(tmp_path_factory):
    """La commande une fois, avec un Parquet périmé déposé d'avance dans le dossier."""
    dossier = tmp_path_factory.mktemp("pipeline")
    mart = dossier / "mart"
    mart.mkdir()
    (mart / "ancien_mart.parquet").write_bytes(b"perime")
    code = main(["--export", str(V2), "--base", str(dossier / "t.duckdb"), "--mart", str(mart),
                 "--reconstruire"])
    return code, mart


def test_commande_reussit(execution):
    """Code 0 : ingestion, dbt build (modèles et tests) et contrôle des marts passent."""
    assert execution[0] == 0


def test_un_parquet_par_mart_et_aucun_autre(execution):
    _, mart = execution
    assert {p.stem for p in mart.glob("*.parquet")} == marts_attendus()
    assert {p.suffix for p in mart.iterdir()} == {".parquet"}


def test_aucun_mart_ne_porte_de_ligne_vide(execution):
    """dbt-duckdb écrit une ligne toute vide dans un mart sans résultat : le pipeline la retire."""
    _, mart = execution
    with duckdb.connect(":memory:") as con:
        for fichier in mart.glob("*.parquet"):
            colonnes = [r[0] for r in con.execute("DESCRIBE SELECT * FROM read_parquet(?)",
                                                  [fichier.as_posix()]).fetchall()]
            vide = " AND ".join(f'"{c}" IS NULL' for c in colonnes)
            n = con.execute(f"SELECT count(*) FROM read_parquet(?) WHERE {vide}", [fichier.as_posix()]).fetchone()
            assert n == (0,), fichier.name


def test_montant_total_egal_a_la_somme_de_l_export(execution):
    """Somme des montants du mart = somme des trois colonnes de sessions.csv."""
    _, mart = execution
    with (V2 / "sessions.csv").open(encoding="utf-8", newline="") as f:
        attendu = sum(Decimal(l[c]) for l in csv.DictReader(f)
                      for c in ("usd_principal", "usd_sous_agents", "usd_interne"))
    assert sum(l["usd_total"] for l in mart_lignes(mart, "fait_sessions")) == pytest.approx(float(attendu), abs=1e-9)


def test_recoupement_sans_ecart(execution):
    _, mart = execution
    assert recouper(["--export", str(V2), "--mart", str(mart), "--pages", "0"]) == 0


def test_recoupement_du_jeu_cas_avec_ses_pages(marts_cas):
    assert recouper(["--export", str(CAS), "--mart", str(marts_cas), "--pages", "2"]) == 0


def test_nombre_de_pages_attendu(marts_cas):
    """Critère C1 : un export qui ne porte pas le nombre de pages attendu est un écart."""
    assert recouper(["--export", str(CAS), "--mart", str(marts_cas), "--pages", "11"]) == 1


@pytest.mark.parametrize("quoi", ["montant", "revue", "rattachement"])
def test_recoupement_voit_un_ecart_plante(marts_cas, tmp_path, capsys, quoi):
    """Un montant, une mesure du harness ou une part modifiés dans une copie de l'export : code 1."""
    export = copier(CAS, tmp_path / "export")
    if quoi == "montant":
        def plus_un_dollar(lignes):
            lignes[0]["usd_principal"] = str(float(lignes[0]["usd_principal"]) + 1)
            return lignes
        reecrire(export, "sessions", plus_un_dollar)
    elif quoi == "revue":
        revue(export, "2026-11", "cout_appel", valeur=1.04)
    else:
        reecrire(export, "sessions_contrats", lambda l: l[1:])
    assert recouper(["--export", str(export), "--mart", str(marts_cas), "--pages", "2"]) == 1
    assert "ÉCART" in capsys.readouterr().out
