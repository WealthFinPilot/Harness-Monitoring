"""Critère C1 du jalon 5 : les valeurs de la page « Vue d'ensemble » sont justes sur cas connus.

Deux passages du pipeline :
- `paire` : la v2 synthétique telle quelle, 12 sessions et 4 semaines closes (médianes d'effectif
  pair) ;
- `impaire` : arrêt des données au 2026-11-23, une session retirée (11 sessions, 5 semaines closes :
  médianes d'effectif impair), une session datée du lendemain de l'arrêt (jour UTC contre jour
  local) et une base de connaissances non lue (`notes` à null).
Les valeurs attendues sont écrites en dur, calculées à la main depuis pipeline/synthetique.py."""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import duckdb
import pytest

from outils.recoupement_vue_ensemble import main as recouper
from pipeline.__main__ import main
from pipeline.synthetique import sid

V2 = Path(__file__).resolve().parents[1] / "donnees" / "synthetique" / "v2"


def lancer(export: Path, dossier: Path) -> Path:
    mart = dossier / "mart"
    mart.mkdir()
    assert main(["--export", str(export), "--base", str(dossier / "t.duckdb"), "--mart", str(mart),
                 "--reconstruire"]) == 0
    return mart


def ligne(mart: Path, table: str = "fait_vue_ensemble") -> dict:
    """Première ligne d'un mart, en dictionnaire."""
    with duckdb.connect(":memory:") as con:
        curseur = con.execute("SELECT * FROM read_parquet(?)", [(mart / f"{table}.parquet").as_posix()])
        return dict(zip([d[0] for d in curseur.description], curseur.fetchone()))


def semaines(mart: Path) -> dict[str, tuple]:
    with duckdb.connect(":memory:") as con:
        return {s: tuple(r) for s, *r in con.execute(
            "SELECT semaine_iso, partielle, cumul_m, pages_creees, consultations FROM read_parquet(?) "
            "ORDER BY debut_semaine", [(mart / "fait_vue_semaine.parquet").as_posix()]).fetchall()}


@pytest.fixture(scope="module")
def paire(tmp_path_factory) -> Path:
    return lancer(V2, tmp_path_factory.mktemp("paire"))


@pytest.fixture(scope="module")
def impaire(tmp_path_factory) -> tuple[Path, Path]:
    dossier = tmp_path_factory.mktemp("impaire")
    export = dossier / "export"
    shutil.copytree(V2, export)
    meta = json.loads((export / "export.json").read_text(encoding="utf-8"))
    for fichier in export.glob("*.csv"):
        with fichier.open(encoding="utf-8", newline="") as f:
            lecteur = csv.DictReader(f)
            colonnes, lignes = list(lecteur.fieldnames or []), list(lecteur)
        lignes = [l for l in lignes if l.get("session") != sid(13)]
        for l in lignes:
            if fichier.stem == "sessions" and l["session"] == sid(11):
                l["jour"] = "2026-11-24"
        if fichier.stem == "connaissances":
            lignes = []
        if fichier.stem in meta:
            meta[fichier.stem] = len(lignes)
        with fichier.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=colonnes, lineterminator="\n")
            w.writeheader()
            w.writerows(lignes)
    meta.update(genere_le="2026-11-23", periode=["2026-10-17", "2026-11-24"], notes=None)
    (export / "export.json").write_text(json.dumps(meta), encoding="utf-8")
    return export, lancer(export, dossier)


def test_medianes_d_effectif_pair(paire):
    """12 sessions : moyenne des 6e et 7e coûts, 2,08 et 2,41 M. 4 semaines closes (S43 à S46) à
    9,881012, 1,15, 6,95525 et 3,6 M : moyenne de 3,6 et 6,95525."""
    v = ligne(paire)
    assert (v["sessions"], v["semaines_closes"]) == (12, 4)
    assert v["mediane_session_m"] == pytest.approx((2.08 + 2.41) / 2, abs=1e-9)
    assert v["mediane_semaine_m"] == pytest.approx((3.6 + 6.95525) / 2, abs=1e-9)


def test_medianes_d_effectif_impair(impaire):
    """11 sessions : le 6e coût, 2,41 M. 5 semaines closes, S47 à 6,72 M en plus : la 3e valeur."""
    v = ligne(impaire[1])
    assert (v["sessions"], v["semaines_closes"]) == (11, 5)
    assert v["mediane_session_m"] == pytest.approx(2.41, abs=1e-9)
    assert v["mediane_semaine_m"] == pytest.approx(6.72, abs=1e-9)


@pytest.mark.parametrize("cas", ["paire", "impaire"])
def test_cumul_de_la_derniere_semaine_egal_au_total(cas, request):
    """Y compris quand une session est datée du lendemain de l'arrêt des données."""
    mart = request.getfixturevalue(cas)
    mart = mart[1] if isinstance(mart, tuple) else mart
    cumuls = [c for _, c, *_ in semaines(mart).values()]
    assert cumuls == sorted(cumuls)
    assert cumuls[-1] == pytest.approx(ligne(mart)["conso_cumulee_m"], abs=1e-9)


def test_semaines_bornees_et_partielles(paire, impaire):
    """Première semaine = celle du 2026-10-17, partielle ; la semaine de Maintenant est partielle,
    donc hors des médianes ; aucune semaine au-delà."""
    a, b = semaines(paire), semaines(impaire[1])
    assert (list(a)[0], list(a)[-1]) == ("2026-W42", "2026-W47")
    assert (list(b)[0], list(b)[-1]) == ("2026-W42", "2026-W48")
    assert [s for s, v in a.items() if v[0]] == ["2026-W42", "2026-W47"]
    assert [s for s, v in b.items() if v[0]] == ["2026-W42", "2026-W48"]


def test_base_de_connaissances_lue(paire):
    """12 pages, 2 consultations ; rien avant la première page (S45) : NULL, pas zéro."""
    v, s = ligne(paire), semaines(paire)
    assert (v["pages_creees"], v["consultations"]) == (12, 2)
    assert v["part_bibliothecaire"] == pytest.approx(0.06 / v["conso_sous_agents_m"], abs=1e-9)
    assert [x[2] for x in s.values()] == [None, None, None, 6, 5, 1]
    assert [x[3] for x in s.values()] == [None, None, None, None, None, 2]


def test_base_non_lue_reste_vide(impaire):
    """notes à null : aucune page affichée, ni au total ni par semaine ; jamais un zéro."""
    assert ligne(impaire[1])["pages_creees"] is None
    assert {x[2] for x in semaines(impaire[1]).values()} == {None}


def test_recoupement_sans_ecart(paire, impaire):
    """Export et marts donnent les mêmes nombres dans les deux cas."""
    assert recouper(["--export", str(V2), "--mart", str(paire)]) == 0
    assert recouper(["--export", str(impaire[0]), "--mart", str(impaire[1])]) == 0


def test_recoupement_detecte_un_defaut_plante(paire, tmp_path):
    """Médiane faussée de 0,01 M dans une copie du mart : le recoupement sort en code 1."""
    copie = tmp_path / "mart"
    shutil.copytree(paire, copie)
    source, cible = (paire / "fait_vue_ensemble.parquet").as_posix(), (copie / "fait_vue_ensemble.parquet").as_posix()
    with duckdb.connect(":memory:") as con:
        con.execute(f"COPY (SELECT * REPLACE (mediane_session_m + 0.01 AS mediane_session_m) "
                    f"FROM read_parquet('{source}')) TO '{cible}' (FORMAT parquet)")
    assert recouper(["--export", str(V2), "--mart", str(copie)]) == 1
