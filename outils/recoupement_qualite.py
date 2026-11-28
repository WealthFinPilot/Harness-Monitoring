"""Recoupement du critère C2 (jalon 2) : chaque indicateur de la page 2 est calculé deux fois.

- Côté export : à partir des CSV de donnees/export/, en Python pur (module csv, Decimal). Aucune
  requête du pipeline n'est réutilisée : un recoupement qui emprunterait le SQL des marts
  validerait ses propres erreurs.
- Côté marts : à partir des Parquet de donnees/mart/ (fait_contrats, fait_evaluations), lus par
  DuckDB. Ce sont ces fichiers que Power BI lit.

Les deux valeurs sont imprimées côte à côte. Le code de sortie vaut 1 au moindre écart. Un coût
est égal à un millionième de million près, soit 1 token : les marts le portent en DOUBLE.

Usage : .venv/Scripts/python outils/recoupement_qualite.py [--export DOSSIER] [--mart DOSSIER]
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import duckdb

RACINE = Path(__file__).resolve().parents[1]
CLOS = {"accepté", "refusé", "abandonné"}  # statuts de clôture : « introuvable » et « autre » exclus
TOLERANCE = Decimal("0.000001")             # en millions d'équivalents tokens : 1 token
MILLION = Decimal(10**6)


def lire(dossier: Path, table: str) -> list[dict]:
    """Lignes d'un CSV de l'export, en dictionnaires de chaînes (champ vide = '')."""
    with (dossier / f"{table}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def depuis_export(dossier: Path) -> dict[str, object]:
    """Indicateurs calculés depuis les CSV seuls."""
    evals, contrats = lire(dossier, "evaluations"), lire(dossier, "contrats")
    statut = {c["contrat"]: c["statut"] for c in contrats}
    projet = {c["contrat"]: c["projet"] for c in contrats}
    nommes = [e for e in evals if e["contrat"]]
    par_contrat: dict[str, list[dict]] = {}
    for e in nommes:
        par_contrat.setdefault(e["contrat"], []).append(e)
    # Dernier passage = rang maximal parmi les rangs connus, jamais le dernier jour.
    dernier = {c: max((e for e in es if e["passage"]), key=lambda e: int(e["passage"]))["verdict"]
               for c, es in par_contrat.items() if any(e["passage"] for e in es)}
    cout = {c: sum((Decimal(e["cout"]) for e in es), Decimal(0)) / MILLION for c, es in par_contrat.items()}
    classes: dict[int, list[Decimal]] = {}
    for c, es in par_contrat.items():
        classes.setdefault(len(es), []).append(cout[c])
    return {
        "passages": len(evals),
        "passages sans contrat": len(evals) - len(nommes),
        "contrats": len(contrats),
        "contrats évalués": len(par_contrat),
        "contrats par statut": dict(Counter(c["statut"] for c in contrats)),
        "premier passage, par verdict": dict(Counter(e["verdict"] for e in nommes if e["passage"] == "1")),
        "contrats par nombre de passages": dict(Counter(len(es) for es in par_contrat.values())),
        "clos par décision après un dernier REFUSÉ": sum(
            1 for c, v in dernier.items() if v == "REFUSÉ" and statut.get(c) in CLOS),
        "jamais évalués, par statut": dict(Counter(
            c["statut"] for c in contrats if c["contrat"] not in par_contrat)),
        "introuvables": sum(1 for c in contrats if c["statut"] == "introuvable"),
        "coût total de l'évaluation (M)": sum(cout.values(), Decimal(0))
            + sum((Decimal(e["cout"]) for e in evals if not e["contrat"]), Decimal(0)) / MILLION,
        "coût moyen par contrat, par nombre de passages (M)": {
            n: sum(v, Decimal(0)) / len(v) for n, v in classes.items()},
        "passages par projet (projet du contrat)": dict(Counter(
            projet.get(e["contrat"], "(sans contrat)") for e in evals)),
    }


def depuis_marts(dossier: Path) -> dict[str, object]:
    """Mêmes indicateurs, lus dans les Parquet des marts."""
    contrats = (dossier / "fait_contrats.parquet").as_posix()
    evals = (dossier / "fait_evaluations.parquet").as_posix()
    with duckdb.connect(":memory:") as con:
        def un(sql: str):
            ligne = con.execute(sql).fetchone()
            return ligne[0] if ligne else None

        def dico(sql: str) -> dict:
            return dict(con.execute(sql).fetchall())

        fc, fe = f"read_parquet('{contrats}')", f"read_parquet('{evals}')"
        return {
            "passages": un(f"SELECT count(*) FROM {fe}"),
            "passages sans contrat": un(f"SELECT count(*) FROM {fe} WHERE contrat IS NULL"),
            "contrats": un(f"SELECT count(*) FROM {fc}"),
            "contrats évalués": un(f"SELECT count(*) FROM {fc} WHERE est_evalue"),
            "contrats par statut": dico(f"SELECT statut, count(*) FROM {fc} GROUP BY ALL"),
            "premier passage, par verdict": dico(
                f"SELECT verdict_premier, count(*) FROM {fc} WHERE verdict_premier IS NOT NULL GROUP BY ALL"),
            "contrats par nombre de passages": dico(
                f"SELECT nb_passages, count(*) FROM {fc} WHERE est_evalue GROUP BY ALL"),
            "clos par décision après un dernier REFUSÉ": un(
                f"SELECT count(*) FROM {fc} WHERE clos_par_decision"),
            "jamais évalués, par statut": dico(
                f"SELECT statut, count(*) FROM {fc} WHERE NOT est_evalue GROUP BY ALL"),
            "introuvables": un(f"SELECT count(*) FROM {fc} WHERE statut = 'introuvable'"),
            "coût total de l'évaluation (M)": Decimal(str(un(f"SELECT sum(cout_m) FROM {fe}"))),
            "coût moyen par contrat, par nombre de passages (M)": {
                n: Decimal(str(m)) for n, m in con.execute(
                    f"SELECT nb_passages, avg(cout_evaluation_m) FROM {fc} WHERE est_evalue GROUP BY ALL").fetchall()},
            "passages par projet (projet du contrat)": dico(
                f"SELECT coalesce(projet, '(sans contrat)'), count(*) FROM {fe} GROUP BY ALL"),
        }


def egal(a: object, b: object) -> bool:
    """Égalité stricte, sauf les coûts (Decimal) : égaux à 1 token près."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(egal(a[k], b[k]) for k in a)
    if isinstance(a, Decimal) and isinstance(b, Decimal):
        return abs(a - b) < TOLERANCE
    return a == b


def lisible(v: object) -> str:
    """Valeur imprimée : clés triées, coûts à 6 décimales."""
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {lisible(v[k])}" for k in sorted(v, key=str)) + "}"
    if isinstance(v, Decimal):
        return f"{v:.6f}"
    return str(v)


def main(argv: list[str] | None = None) -> int:
    """Imprime chaque indicateur des deux côtés ; code 1 au moindre écart."""
    if isinstance(sys.stdout, io.TextIOWrapper):  # console Windows en cp1252 : accents illisibles sinon
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Recoupement export ↔ marts de la page 2 (C2).")
    p.add_argument("--export", type=Path, default=RACINE / "donnees" / "export")
    p.add_argument("--mart", type=Path, default=RACINE / "donnees" / "mart")
    args = p.parse_args(argv)
    # Arguments tels que tapés, sans chemin résolu : la sortie sert de preuve, sans chemin de poste.
    print(f"Commande : python outils/recoupement_qualite.py {' '.join(argv if argv is not None else sys.argv[1:])}".rstrip())
    export, marts = depuis_export(args.export), depuis_marts(args.mart)
    ecarts = 0
    for nom in export:
        ok = egal(export[nom], marts[nom])
        ecarts += not ok
        print(f"\n{'ÉGAL ' if ok else 'ÉCART'}  {nom}\n   export : {lisible(export[nom])}\n   marts  : {lisible(marts[nom])}")
    evalues = export["contrats évalués"]
    acceptes = export["premier passage, par verdict"].get("ACCEPTÉ", 0)  # type: ignore[union-attr]
    print(f"\nTaux d'acceptation au premier passage : {acceptes} / {evalues}"
          + (f" = {acceptes / evalues:.1%}" if evalues else ""))  # type: ignore[operator]
    print(f"\nRÉSULTAT : {'aucun écart' if not ecarts else f'{ecarts} écart(s)'} sur {len(export)} indicateurs")
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
