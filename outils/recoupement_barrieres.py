"""Recoupement du critère C2 (jalon 3) : chaque indicateur de la page 3 est calculé deux fois.

- Côté export : à partir des CSV et d'export.json de donnees/export/, en Python pur (module csv,
  datetime, Decimal). Aucune requête du pipeline n'est réutilisée : un recoupement qui
  emprunterait le SQL des marts validerait ses propres erreurs. La semaine ISO vient ici de
  date.isocalendar(), là-bas de strftime('%G-W%V') : deux calculs indépendants.
- Côté marts : à partir des Parquet de donnees/mart/ (dim_hook, fait_barrieres,
  fait_collecte_semaine), lus par DuckDB. Ce sont ces fichiers que Power BI lit.

Les deux valeurs sont imprimées côte à côte. Le code de sortie vaut 1 au moindre écart. Un taux
est égal à un millionième près : les marts le portent en DOUBLE.

Usage : .venv/Scripts/python outils/recoupement_barrieres.py [--export DOSSIER] [--mart DOSSIER]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import duckdb

RACINE = Path(__file__).resolve().parents[1]
TOLERANCE = Decimal("0.000001")


def lire(dossier: Path, table: str) -> list[dict]:
    """Lignes d'un CSV de l'export, en dictionnaires de chaînes (champ vide = '')."""
    with (dossier / f"{table}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def semaine_iso(jour: date) -> str:
    """Semaine ISO au format AAAA-Www, depuis le calendrier ISO de la bibliothèque standard."""
    annee, semaine, _ = jour.isocalendar()
    return f"{annee}-W{semaine:02d}"


def depuis_export(dossier: Path) -> dict[str, object]:
    """Indicateurs calculés depuis les CSV et export.json seuls."""
    barrieres, hooks, sessions = lire(dossier, "barrieres"), lire(dossier, "hooks"), lire(dossier, "sessions")
    fin = date.fromisoformat(json.loads((dossier / "export.json").read_text(encoding="utf-8"))["periode"][1])
    par_hook = Counter(b["hook"] for b in barrieres)
    connues = {s["session"] for s in sessions}
    exposees = {h["hook"]: sum(1 for s in sessions if s["jour"] >= h["journalise_depuis"]) for h in hooks}
    # Grille de collecte : chaque jour du début de journalisation du hook à la fin de période,
    # regroupé par semaine ISO ; une semaine est partielle si elle compte moins de 7 jours collectés.
    jours_par_semaine: Counter = Counter()
    for h in hooks:
        jour = date.fromisoformat(h["journalise_depuis"])
        while jour <= fin:
            jours_par_semaine[(h["hook"], semaine_iso(jour))] += 1
            jour += timedelta(days=1)
    evenements_semaine = Counter((b["hook"], semaine_iso(date.fromisoformat(b["jour"]))) for b in barrieres)
    return {
        "événements": len(barrieres),
        "hooks instrumentés": len(hooks),
        "événements par hook et décision": dict(Counter(f"{b['hook']} / {b['decision']}" for b in barrieres)),
        "hooks actifs à zéro événement": sorted(h["hook"] for h in hooks if h["actif"] == "oui" and not par_hook[h["hook"]]),
        "sessions exposées, par hook": exposees,
        "taux pour 10 sessions exposées, par hook": {
            h: Decimal(10 * par_hook[h]) / n for h, n in exposees.items() if n},
        "événements par catégorie": dict(Counter(b["categorie"] for b in barrieres)),
        "événements par décision": dict(Counter(b["decision"] for b in barrieres)),
        "événements par semaine ISO et hook (événements, partielle)": {
            f"{h} {s}": (evenements_semaine[(h, s)], n < 7) for (h, s), n in jours_par_semaine.items()},
        "événements hors grille de collecte": sum(n for k, n in evenements_semaine.items() if k not in jours_par_semaine),
        "événements par projet": dict(Counter(b["projet"] for b in barrieres)),
        "barrières de session absente": sum(1 for b in barrieres if b["session"] not in connues),
    }


def depuis_marts(dossier: Path) -> dict[str, object]:
    """Mêmes indicateurs, lus dans les Parquet des marts."""
    dh = f"read_parquet('{(dossier / 'dim_hook.parquet').as_posix()}')"
    fb = f"read_parquet('{(dossier / 'fait_barrieres.parquet').as_posix()}')"
    fs = f"read_parquet('{(dossier / 'fait_collecte_semaine.parquet').as_posix()}')"
    with duckdb.connect(":memory:") as con:
        def un(sql: str):
            ligne = con.execute(sql).fetchone()
            return ligne[0] if ligne else None

        def dico(sql: str) -> dict:
            return dict(con.execute(sql).fetchall())

        return {
            "événements": un(f"SELECT count(*) FROM {fb}"),
            "hooks instrumentés": un(f"SELECT count(*) FROM {dh}"),
            "événements par hook et décision": dico(f"SELECT hook || ' / ' || decision, count(*) FROM {fb} GROUP BY ALL"),
            "hooks actifs à zéro événement": [r[0] for r in con.execute(
                f"SELECT hook FROM {dh} WHERE actif AND evenements = 0 ORDER BY hook").fetchall()],
            "sessions exposées, par hook": dico(f"SELECT hook, sessions_exposees FROM {dh}"),
            "taux pour 10 sessions exposées, par hook": {
                h: Decimal(str(t)) for h, t in con.execute(
                    f"SELECT hook, taux_pour_10_sessions FROM {dh} WHERE sessions_exposees > 0").fetchall()},
            "événements par catégorie": dico(f"SELECT categorie, count(*) FROM {fb} GROUP BY ALL"),
            "événements par décision": dico(f"SELECT decision, count(*) FROM {fb} GROUP BY ALL"),
            "événements par semaine ISO et hook (événements, partielle)": {
                f"{h} {s}": (n, p) for h, s, n, p in con.execute(
                    f"SELECT hook, semaine_iso, evenements, semaine_partielle FROM {fs}").fetchall()},
            "événements hors grille de collecte": un(
                f"SELECT (SELECT count(*) FROM {fb}) - (SELECT coalesce(sum(evenements), 0) FROM {fs})"),
            "événements par projet": dico(f"SELECT projet, count(*) FROM {fb} GROUP BY ALL"),
            "barrières de session absente": un(f"SELECT count(*) FROM {fb} WHERE NOT session_connue"),
        }


def egal(a: object, b: object) -> bool:
    """Égalité stricte, sauf les taux (Decimal) : égaux à un millionième près."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(egal(a[k], b[k]) for k in a)
    if isinstance(a, Decimal) and isinstance(b, Decimal):
        return abs(a - b) < TOLERANCE
    return a == b


def lisible(v: object) -> str:
    """Valeur imprimée : clés triées, taux à 6 décimales."""
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {lisible(v[k])}" for k in sorted(v, key=str)) + "}"
    if isinstance(v, Decimal):
        return f"{v:.6f}"
    return str(v)


def main(argv: list[str] | None = None) -> int:
    """Imprime chaque indicateur des deux côtés, puis la lecture par hook ; code 1 au moindre écart."""
    if isinstance(sys.stdout, io.TextIOWrapper):  # console Windows en cp1252 : accents illisibles sinon
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Recoupement export ↔ marts de la page 3 (C2).")
    p.add_argument("--export", type=Path, default=RACINE / "donnees" / "export")
    p.add_argument("--mart", type=Path, default=RACINE / "donnees" / "mart")
    args = p.parse_args(argv)
    # Arguments tels que tapés, sans chemin résolu : la sortie sert de preuve, sans chemin de poste.
    print(f"Commande : python outils/recoupement_barrieres.py {' '.join(argv if argv is not None else sys.argv[1:])}".rstrip())
    export, marts = depuis_export(args.export), depuis_marts(args.mart)
    ecarts = 0
    for nom in export:
        ok = egal(export[nom], marts[nom])
        ecarts += not ok
        print(f"\n{'ÉGAL ' if ok else 'ÉCART'}  {nom}\n   export : {lisible(export[nom])}\n   marts  : {lisible(marts[nom])}")
    # Lecture attendue à l'écran (C3) : « e / s » par hook, du plus déclenché au moins déclenché.
    par_hook = Counter(k.split(" / ")[0] for k, n in export["événements par hook et décision"].items()  # type: ignore[union-attr]
                       for _ in range(n))
    exposees: dict = export["sessions exposées, par hook"]  # type: ignore[assignment]
    print("\nTaux de déclenchement, événements / sessions exposées :")
    for h in sorted(exposees, key=lambda h: (-par_hook[h], h)):
        taux = f"{10 * par_hook[h] / exposees[h]:.1f} pour 10" if exposees[h] else "sans session exposée"
        print(f"   {h:22} {par_hook[h]:4} / {exposees[h]:<4} {taux}")
    print(f"\nRÉSULTAT : {'aucun écart' if not ecarts else f'{ecarts} écart(s)'} sur {len(export)} indicateurs")
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
