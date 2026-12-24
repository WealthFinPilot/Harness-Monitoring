"""Commande unique : export → DuckDB → dbt build → un Parquet par mart.

Étapes :
  1. ingestion de l'export dans la base (pipeline/ingestion.py) ; --reconstruire part d'une base
     neuve, bâtie à côté et mise à la place de l'ancienne seulement si l'export est accepté. Par
     défaut la base est gardée : c'est elle qui conserve une session disparue de l'export, qu'une
     reconstruction systématique perdrait sans bruit ;
  2. suppression des Parquet de donnees/mart/, pour qu'un mart renommé ou retiré ne laisse pas
     un fichier périmé que Power BI continuerait de lire ;
  3. `dbt build` (modèles et tests) par le dbt du même environnement Python que cette commande :
     le `dbt` du PATH est dbt Fusion, sans adaptateur DuckDB ici ;
  4. retrait de la ligne factice que dbt-duckdb écrit dans un mart vide ;
  5. contrôle : un Parquet par mart, aucun autre ; relevé des lignes et des dollars de chacun ;
     libellés de modèle non reconnus (famille « autre ») comptés et nommés.

Usage : .venv/Scripts/python -m pipeline [--export DOSSIER] [--base FICHIER] [--mart DOSSIER]
                                         [--reconstruire]
"""
from __future__ import annotations

import argparse
import io
import os
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb

from pipeline.ingestion import BASE_DEFAUT, RACINE, ErreurExport, Rapport, ingerer

EXPORT_DEFAUT = RACINE / "donnees" / "export"
MART_DEFAUT = RACINE / "donnees" / "mart"
DBT = RACINE / "dbt"


def marts_attendus() -> set[str]:
    """Noms des marts : un fichier .sql par mart dans dbt/models/marts/."""
    return {p.stem for p in (DBT / "models" / "marts").glob("*.sql")}


def executable_dbt() -> str:
    """dbt-core de l'environnement Python courant (.venv), jamais celui du PATH."""
    dossier = Path(sys.executable).parent
    trouve = shutil.which("dbt", path=str(dossier))
    if not trouve:
        raise FileNotFoundError(f"dbt introuvable à côté de {sys.executable} : "
                                "installer requirements.txt dans .venv")
    return trouve


def supprimer_base(base: Path) -> None:
    """Supprime la base et son journal d'écriture (.wal)."""
    for fichier in (base, base.with_name(base.name + ".wal")):
        fichier.unlink(missing_ok=True)


def reconstruire(export: Path, base: Path) -> Rapport:
    """Ingère dans une base neuve, puis la met à la place de `base`. Un export refusé (version,
    cohérence) ne touche pas la base en place : rien n'est supprimé avant le succès."""
    neuve = base.with_name(base.name + ".neuve")
    supprimer_base(neuve)
    try:
        rapport = ingerer(export, neuve)
    except BaseException:
        supprimer_base(neuve)
        raise
    supprimer_base(base)
    neuve.replace(base)
    return rapport


def lancer_dbt(base: Path, mart: Path) -> int:
    """`dbt build` dans un processus séparé : dbt garde la base ouverte tant qu'il vit, et
    DuckDB refuse un second accès au même fichier depuis le même processus. Les chemins passent
    par l'environnement (profiles.yml), jamais par un fichier suivi. Couleurs coupées : la sortie
    sert de preuve (fichier texte), les codes ANSI la rendraient illisible."""
    env = {**os.environ, "HM_BASE": str(base.resolve()), "HM_MART": mart.resolve().as_posix(),
           "DBT_USE_COLORS": "false"}
    commande = [executable_dbt(), "build", "--project-dir", str(DBT), "--profiles-dir", str(DBT)]
    return subprocess.run(commande, env=env, cwd=DBT).returncode


def retirer_lignes_factices(mart: Path) -> None:
    """dbt-duckdb écrit une ligne toute vide dans le Parquet d'un modèle `external` sans résultat,
    pour en garder le schéma ; Power BI l'afficherait comme une ligne blanche. DuckDB sait écrire
    un Parquet de zéro ligne : la ligne est retirée ici, une fois pour tous les lecteurs."""
    with duckdb.connect(":memory:") as con:
        for fichier in sorted(mart.glob("*.parquet")):
            colonnes = [r[0] for r in con.execute("DESCRIBE SELECT * FROM read_parquet(?)",
                                                  [fichier.as_posix()]).fetchall()]
            vide = " AND ".join(f'"{c}" IS NULL' for c in colonnes)
            factices = con.execute(f"SELECT count(*) FROM read_parquet(?) WHERE {vide}",
                                   [fichier.as_posix()]).fetchone()[0]
            if factices:
                neuf = fichier.with_suffix(".neuf")
                con.execute(f"COPY (SELECT * FROM read_parquet('{fichier.as_posix()}') WHERE NOT ({vide})) "
                            f"TO '{neuf.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
                neuf.replace(fichier)


def controler_marts(base: Path, mart: Path) -> list[str]:
    """Vérifie l'ensemble des Parquet écrits et rend le relevé à afficher ; lève une erreur si
    un mart manque ou si un Parquet n'appartient à aucun mart."""
    ecrits = {p.stem for p in mart.glob("*.parquet")}
    attendus = marts_attendus()
    if ecrits != attendus:
        raise RuntimeError(f"Parquet écrits {sorted(ecrits)} ≠ marts attendus {sorted(attendus)}")
    lignes = []
    with duckdb.connect(":memory:") as con:
        for nom in sorted(attendus):
            fichier = (mart / f"{nom}.parquet").as_posix()
            colonnes = [r[0] for r in con.execute("SELECT name FROM parquet_schema(?)", [fichier]).fetchall()]
            usd = next((c for c in ("usd_total", "usd") if c in colonnes), None)
            somme = f"coalesce(sum({usd}), 0)" if usd else "NULL"  # mart vide : zéro dollar, pas NULL
            n, total = con.execute(f"SELECT count(*), {somme} FROM read_parquet(?)", [fichier]).fetchone()
            lignes.append(f"   {nom:24} {n:6} lignes" + (f"   {total:.6f} $" if usd else ""))
    with duckdb.connect(str(base), read_only=True) as con:
        autres = con.execute("SELECT modele, sum(appels) FROM staging.stg_modeles "
                             "WHERE famille = 'autre' GROUP BY modele ORDER BY modele").fetchall()
    if autres:
        lignes.append("Famille « autre » (libellé non reconnu) : "
                      + ", ".join(f"{m} ({n} appels)" for m, n in autres))
    return lignes


def main(argv: list[str] | None = None) -> int:
    """Enchaîne les cinq étapes ; code 0 si tout passe, 1 au premier échec."""
    if isinstance(sys.stdout, io.TextIOWrapper):  # console Windows en cp1252 : accents illisibles sinon
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Export → DuckDB → dbt → Parquet.")
    p.add_argument("--export", type=Path, default=EXPORT_DEFAUT)
    p.add_argument("--base", type=Path, default=BASE_DEFAUT)
    p.add_argument("--mart", type=Path, default=MART_DEFAUT)
    p.add_argument("--reconstruire", action="store_true", help="partir d'une base absente")
    args = p.parse_args(argv)

    # En tête de sortie : la commande et l'état de la base au départ, pour que la sortie brute
    # suffise comme preuve (C2 exige un départ « depuis une base absente »). Arguments tels que
    # tapés, sans chemin résolu : la sortie ne doit pas porter de chemin de poste.
    arguments = " ".join(argv if argv is not None else sys.argv[1:])
    print(f"Commande : python -m pipeline {arguments}".rstrip())
    etat = "existante" if args.base.exists() else "absente"
    print(f"Base au départ : {etat}" + (" ; reconstruite depuis zéro" if args.reconstruire else ""), flush=True)
    try:
        rapport = reconstruire(args.export, args.base) if args.reconstruire else ingerer(args.export, args.base)
    except ErreurExport as e:
        print(e, file=sys.stderr)
        return 1
    print(*rapport.messages(), sep="\n", flush=True)

    args.mart.mkdir(parents=True, exist_ok=True)
    for ancien in args.mart.glob("*.parquet"):
        ancien.unlink()
    if lancer_dbt(args.base, args.mart) != 0:
        print("dbt build en échec.", file=sys.stderr)
        return 1
    retirer_lignes_factices(args.mart)

    print("Marts écrits en Parquet :", *controler_marts(args.base, args.mart), sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
