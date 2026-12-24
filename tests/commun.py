"""Outils partagés des tests : lancer le pipeline sur un export, lire un mart, dériver une variante
d'un jeu synthétique."""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import duckdb

from pipeline.__main__ import main

SYNTH = Path(__file__).resolve().parents[1] / "donnees" / "synthetique"
V1, V2, CAS = SYNTH / "v1", SYNTH / "v2", SYNTH / "cas"


def lancer(export: Path, dossier: Path) -> Path:
    """Pipeline complet (base neuve) sur `export`, dans `dossier` ; rend le dossier des marts."""
    mart = dossier / "mart"
    mart.mkdir(exist_ok=True)
    code = main(["--export", str(export), "--base", str(dossier / "t.duckdb"), "--mart", str(mart),
                 "--reconstruire"])
    assert code == 0
    return mart


def mart_lignes(mart: Path, table: str, ou: str = "true", ordre: str = "all") -> list[dict]:
    """Lignes d'un mart en dictionnaires."""
    with duckdb.connect(":memory:") as con:
        curseur = con.execute(f"SELECT * FROM read_parquet(?) WHERE {ou} ORDER BY {ordre}",
                              [(mart / f"{table}.parquet").as_posix()])
        noms = [d[0] for d in curseur.description]
        return [dict(zip(noms, ligne)) for ligne in curseur.fetchall()]


def une(mart: Path, table: str, ou: str = "true") -> dict:
    """La seule ligne d'un mart qui vérifie `ou`."""
    lignes = mart_lignes(mart, table, ou)
    assert len(lignes) == 1, f"{table} ({ou}) : {len(lignes)} lignes"
    return lignes[0]


def copier(source: Path, dossier: Path) -> Path:
    shutil.copytree(source, dossier)
    return dossier


def csv_lignes(export: Path, table: str) -> list[dict]:
    """Lignes d'un CSV d'export en dictionnaires."""
    with (export / f"{table}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def reecrire(export: Path, table: str, transformer) -> None:
    """Réécrit un CSV d'une copie d'export ; transformer reçoit et rend une liste de dictionnaires.
    Les comptes d'export.json qui dépendent du CSV sont remis à jour."""
    fichier = export / f"{table}.csv"
    with fichier.open(encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        colonnes, lignes = list(lecteur.fieldnames or []), transformer(list(lecteur))
    with fichier.open("w", encoding="utf-8", newline="") as f:
        ecrivain = csv.DictWriter(f, fieldnames=colonnes, lineterminator="\n")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    cle = {"sessions": "sessions", "contrats": "contrats", "sessions_contrats": "liens",
           "evaluations": "evaluations"}.get(table)
    if cle:
        meta = json.loads((export / "export.json").read_text(encoding="utf-8"))
        meta[cle] = len(lignes)
        (export / "export.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")


def revue(export: Path, mois: str, mesure: str, **champs) -> None:
    """Modifie une ligne de revues.csv d'une copie d'export."""
    def changer(lignes):
        cible = [l for l in lignes if l["mois"] == mois and l["mesure"] == mesure]
        assert len(cible) == 1
        cible[0].update({k: str(v) for k, v in champs.items()})
        return lignes
    reecrire(export, "revues", changer)
