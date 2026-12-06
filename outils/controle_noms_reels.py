"""Contrôle des noms réels de projet dans ce que le dépôt publie (jalon 4, critère C5).

Charge la liste depuis le fichier privé de correspondance (CSV UTF-8, colonnes pseudonyme et nom),
rangé hors du dépôt, puis cherche chaque nom, casse ignorée et en mot entier, dans :
  - les fichiers texte suivis du dernier commit (HEAD) et de l'index ;
  - les Parquet suivis de HEAD, colonne par colonne (compressés : grep n'y voit rien).

Fermé par défaut : fichier absent, illisible, vide ou rangé dans le dépôt → échec, jamais
« rien trouvé ». La sortie ne recopie aucun nom : une trouvaille est désignée par son numéro de
ligne dans le fichier privé.

Chemin du fichier : variable d'environnement NOMS_REELS, sinon la valeur locale du paramètre
Power Query « Fichier des noms réels » (copie de travail d'expressions.tmdl ; git n'en voit que la
valeur neutre).

    python outils/controle_noms_reels.py
"""
from __future__ import annotations

import csv
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb

RACINE = Path(__file__).resolve().parents[1]
EXPRESSIONS = RACINE / "powerbi" / "HarnessMonitoring.SemanticModel" / "definition" / "expressions.tmdl"
PARAMETRE = re.compile(r"^expression 'Fichier des noms réels' = \"([^\"\r\n]*)\"", re.M)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=RACINE, capture_output=True, text=True, encoding="utf-8").stdout


def echec(message: str) -> None:
    print(f"ÉCHEC : {message}")
    print("RÉSULTAT : contrôle des noms réels impossible ou en échec")
    sys.exit(1)


def charger() -> list[str]:
    chemin = os.environ.get("NOMS_REELS", "")
    source = "variable NOMS_REELS"
    if not chemin:
        trouve = PARAMETRE.search(EXPRESSIONS.read_text(encoding="utf-8"))
        chemin, source = (trouve.group(1) if trouve else ""), "paramètre « Fichier des noms réels »"
    if not chemin:
        echec(f"fichier privé de correspondance non désigné ({source} vide) ; "
              "le demander au harness, puis régler NOMS_REELS ou le paramètre")
    fichier = Path(chemin)
    if not fichier.is_file():
        echec(f"fichier privé de correspondance introuvable ({source})")
    if fichier.resolve().is_relative_to(RACINE):
        echec("le fichier privé de correspondance est rangé dans le dépôt")
    with fichier.open(encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f))
    if not lignes or "nom" not in lignes[0] or "pseudonyme" not in lignes[0]:
        echec("fichier privé de correspondance vide ou sans colonnes pseudonyme et nom")
    # Un nom égal à son pseudonyme (projet déjà public, comme « harness ») n'est pas un secret.
    noms = [("" if (l["nom"] or "").strip().lower() == (l["pseudonyme"] or "").strip().lower()
             else (l["nom"] or "").strip()) for l in lignes]
    print(f"Fichier privé de correspondance lu ({source}) : {len(noms)} lignes, "
          f"noms réels à chercher : {len({n for n in noms if n})} (vides et noms égaux au pseudonyme exclus).")
    return noms


def main() -> None:
    noms = charger()
    trouvailles = 0

    # Fichiers texte : HEAD, puis index (ce que le prochain commit publierait).
    for portee, args in [("HEAD", ["HEAD"]), ("index", ["--cached"])]:
        for numero, nom in enumerate(noms, 1):
            if not nom:
                continue
            sortie = git("grep", "-I", "-n", "-i", "-w", "-F", "-e", nom, *args, "--", ".")
            for ligne in sortie.splitlines():
                emplacement = ":".join(ligne.split(":")[:3] if portee == "HEAD" else ligne.split(":")[:2])
                print(f"{portee} : nom réel n° {numero} dans {emplacement}")
                trouvailles += 1

    # Parquet suivis, extraits de HEAD.
    parquets = sorted(set(git("ls-files", "*.parquet").split()))
    with tempfile.TemporaryDirectory() as t, duckdb.connect(":memory:") as con:
        for p in parquets:
            cible = Path(t) / p
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(subprocess.run(["git", "show", f"HEAD:{p}"], cwd=RACINE, capture_output=True).stdout)
            colonnes = [r[0] for r in con.execute(
                "SELECT name FROM parquet_schema(?) WHERE (num_children IS NULL OR num_children = 0) "
                "AND name <> 'duckdb_schema'", [cible.as_posix()]).fetchall()]
            for c in colonnes:
                for numero, nom in enumerate(noms, 1):
                    if not nom:
                        continue
                    motif = r"(?i)(^|\W)" + re.escape(nom) + r"($|\W)"
                    n = (con.execute(f'SELECT count(*) FROM read_parquet(?) WHERE regexp_matches(CAST("{c}" AS VARCHAR), ?)',
                                    [cible.as_posix(), motif]).fetchone() or (0,))[0]
                    if n:
                        print(f"Parquet : nom réel n° {numero} dans {p}, colonne {c} ({n} valeur(s))")
                        trouvailles += 1
    print(f"{len(parquets)} Parquet lus ; {trouvailles} trouvaille(s).")
    if trouvailles:
        print("RÉSULTAT : NOMS RÉELS PRÉSENTS")
        sys.exit(1)
    print("RÉSULTAT : aucun nom réel dans les fichiers suivis")


if __name__ == "__main__":
    main()
