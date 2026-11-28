"""Test de bout en bout de `python -m pipeline` sur la v2 synthétique : la chaîne de C2
(ingestion, dbt build, Parquet) tourne hors de l'export réel, dans un dossier temporaire.

Lent (dbt dans un sous-processus, une quinzaine de secondes) : une seule exécution, partagée."""
from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from pipeline.__main__ import main, marts_attendus

V2 = Path(__file__).resolve().parents[1] / "donnees" / "synthetique" / "v2"


@pytest.fixture(scope="module")
def execution(tmp_path_factory):
    """Lance la commande une fois, avec un Parquet périmé déposé d'avance dans le dossier."""
    dossier = tmp_path_factory.mktemp("pipeline")
    mart = dossier / "mart"
    mart.mkdir()
    (mart / "ancien_mart.parquet").write_bytes(b"perime")
    code = main(["--export", str(V2), "--base", str(dossier / "t.duckdb"),
                 "--mart", str(mart), "--reconstruire"])
    return code, mart


def test_commande_reussit(execution):
    """Code 0 : ingestion, dbt build (modèles et tests) et contrôle des marts passent."""
    assert execution[0] == 0


def test_un_parquet_par_mart_et_aucun_autre(execution):
    """Le Parquet périmé est retiré ; il reste exactement un fichier par mart."""
    _, mart = execution
    assert {p.stem for p in mart.glob("*.parquet")} == marts_attendus()
    assert {p.suffix for p in mart.iterdir()} == {".parquet"}


def test_cout_total_egal_a_la_somme_de_l_export(execution):
    """Somme du coût du mart = somme des CSV / 10⁶, au millionième de million (1 token) près."""
    _, mart = execution
    with (V2 / "sessions.csv").open(encoding="utf-8", newline="") as f:
        attendu = sum(Decimal(l["cout_principal"]) + Decimal(l["cout_sous_agents"])
                      for l in csv.DictReader(f)) / Decimal(10**6)
    total = duckdb.sql(f"SELECT sum(cout_total_m) FROM read_parquet('"
                       f"{(mart / 'fait_cout_sessions.parquet').as_posix()}')").fetchall()[0][0]
    assert abs(Decimal(str(total)) - attendu) < Decimal("0.000001")


def test_calendrier_commence_au_premier_jour_mesure(execution):
    """Aucun jour avant le 2026-10-17 : une absence de mesure n'apparaît pas comme un zéro."""
    _, mart = execution
    debut = duckdb.sql(f"SELECT min(jour) FROM read_parquet('"
                       f"{(mart / 'dim_calendrier.parquet').as_posix()}')").fetchall()[0][0]
    assert str(debut) == "2026-10-17"


def test_recoupement_qualite_sans_ecart(execution):
    """C2 sur le synthétique : chaque indicateur de la page 2 est égal entre CSV et Parquet."""
    from outils.recoupement_qualite import main as recouper
    _, mart = execution
    assert recouper(["--export", str(V2), "--mart", str(mart)]) == 0
