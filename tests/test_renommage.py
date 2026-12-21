"""Projet renommé : sa consommation se cumule sous son nom actuel, sans réécrire les pseudonymes.

La v2 synthétique porte déjà le cas partiel : P04 a un contrat introuvable repris par P05, mais un
autre contrat encore présent ; il ne doit pas être fusionné. La variante retire ce second contrat et
rattache à P05 une session de P01 de la fenêtre active : P04 devient l'ancien nom de P05.
"""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import duckdb
import pytest

from outils.recoupement_synthese import main as recouper, noms_actuels
from pipeline.__main__ import main

V2 = Path(__file__).resolve().parents[1] / "donnees" / "synthetique" / "v2"


def lancer(export: Path, dossier: Path) -> Path:
    mart = dossier / "mart"
    mart.mkdir()
    assert main(["--export", str(export), "--base", str(dossier / "t.duckdb"), "--mart", str(mart),
                 "--reconstruire"]) == 0
    return mart


def lire(mart: Path, requete: str, table: str) -> list[tuple]:
    with duckdb.connect(":memory:") as con:
        return con.execute(requete, [(mart / f"{table}.parquet").as_posix()]).fetchall()


def reecrire(fichier: Path, transformer) -> int:
    with fichier.open(encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        colonnes, lignes = list(lecteur.fieldnames or []), transformer(list(lecteur))
    with fichier.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colonnes, lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)
    return len(lignes)


@pytest.fixture(scope="module")
def partiel(tmp_path_factory) -> Path:
    return lancer(V2, tmp_path_factory.mktemp("partiel"))


@pytest.fixture(scope="module")
def renomme(tmp_path_factory) -> tuple[Path, Path]:
    dossier = tmp_path_factory.mktemp("renomme")
    export = dossier / "export"
    shutil.copytree(V2, export)
    meta = json.loads((export / "export.json").read_text(encoding="utf-8"))
    meta["contrats"] = reecrire(export / "contrats.csv", lambda l: [c for c in l if c["contrat"] != "P04-C02"])

    def vers_p05(lignes):
        cible = next(s for s in lignes if s["projet"] == "P01" and s["jour"] == "2026-11-05")
        cible["projet"] = "P05"
        return lignes

    reecrire(export / "sessions.csv", vers_p05)
    (export / "export.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return export, lancer(export, dossier)


def test_cas_partiel_non_fusionne(partiel):
    assert noms_actuels(V2) == {}
    assert lire(partiel, "SELECT count(*) FROM read_parquet(?) WHERE projet <> projet_actuel", "dim_projet") == [(0,)]


def test_renommage_cumule_sous_le_nom_actuel(renomme):
    export, mart = renomme
    assert noms_actuels(export) == {"P04": "P05"}
    assert lire(mart, "SELECT projet, projet_actuel FROM read_parquet(?) WHERE projet <> projet_actuel",
                "dim_projet") == [("P04", "P05")]
    # Les faits gardent les deux pseudonymes ; seul le classement les réunit.
    couts = dict(lire(mart, "SELECT projet, sum(cout_total_m) FROM read_parquet(?) "
                            "WHERE jour BETWEEN '2026-10-19' AND '2026-11-15' GROUP BY projet", "fait_cout_sessions"))
    assert couts["P04"] == pytest.approx(0.38) and couts["P05"] > 0
    pareto = dict(lire(mart, "SELECT element, valeur FROM read_parquet(?) WHERE axe = 'Projets'", "fait_pareto_fenetre"))
    assert "P04" not in pareto
    assert pareto["P05"] == pytest.approx(couts["P04"] + couts["P05"])
    assert sum(pareto.values()) == pytest.approx(sum(couts.values()))


def test_recoupement_synthese_suit_le_renommage(renomme):
    export, mart = renomme
    assert recouper(["--export", str(export), "--mart", str(mart)]) == 0
