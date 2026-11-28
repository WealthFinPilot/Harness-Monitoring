"""Côté DuckDB du critère C3 : nombre de lignes et somme du coût de chaque mart, lus dans les
Parquet de donnees/mart/ (ce que Power BI importe), pas dans la base.

La sortie donne la requête puis le résultat, pour qu'un vérificateur la rejoue ; la même
mesure côté Power BI est la requête DAX de outils/coherence_powerbi.dax. Coûts arrondis à
6 décimales de million, soit 1 équivalent token : en deçà, l'écart ne serait que l'ordre de
sommation des nombres flottants.

Usage : .venv/Scripts/python outils/coherence_duckdb.py
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import duckdb

MART = Path(__file__).resolve().parents[1] / "donnees" / "mart"
# Mart → colonne de coût sommée (None : mart sans coût, seul le nombre de lignes compte).
COUTS = {"dim_projet": None, "dim_calendrier": None, "fait_cout_sessions": "cout_total_m",
         "fait_cout_sous_agents": "cout_m", "fait_appels_modeles": None}


def requete() -> str:
    """Une ligne par mart : nom, lignes, somme du coût arrondie à 6 décimales."""
    blocs = []
    for mart, cout in COUTS.items():
        somme = f"round(sum({cout}), 6)" if cout else "NULL"
        blocs.append(f"SELECT '{mart}' AS mart, count(*) AS lignes, {somme} AS cout_m "
                     f"FROM read_parquet('donnees/mart/{mart}.parquet')")
    return "\nUNION ALL\n".join(blocs) + "\nORDER BY mart"


def main() -> None:
    """Affiche la requête et son résultat, depuis la racine du dépôt (chemins relatifs)."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    sql = requete()
    print(sql, end="\n\n")
    with duckdb.connect(":memory:") as con:
        for mart, lignes, cout in con.execute(sql).fetchall():
            print(f"{mart:24} {lignes:6} lignes   coût {'—' if cout is None else f'{cout:.6f} M'}")


if __name__ == "__main__":
    main()
