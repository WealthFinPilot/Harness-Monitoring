"""Contrôle des commits non poussés : ce qu'un push publierait en plus de l'état final.

Une ligne corrigée dans un commit suivant reste lisible dans l'historique. Ce script relit donc
chaque version de fichier introduite par un commit absent d'origin, et chaque message de commit :
  - fichiers interdits, chemins de poste, noms réels de projet : partout ;
  - horodatages plus fins que le jour, noms de contrat : CSV et Parquet de donnees/, seeds dbt.

Portée : les commits de HEAD qu'aucune branche connue d'origin ne contient ; sans branche distante
connue, tout l'historique. Les fichiers sont relus en entier, pas seulement les lignes ajoutées.

Les quatre motifs arrivent par l'entrée standard, un par ligne (chemin, heure, contrat, fichiers
interdits) : ils n'existent que dans controle_publication.sh, et Git Bash réécrirait en chemin
Windows un argument qui contient des « / ». La sortie ne recopie aucun nom réel.

    bash outils/controle_publication.sh      (section 8)
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

import duckdb

from controle_noms_reels import RACINE, TERMES_PUBLICS, charger, contient


class Motifs(NamedTuple):
    chemin: re.Pattern[str]
    heure: re.Pattern[str]
    contrat: re.Pattern[str]
    interdits: re.Pattern[str]


def lire_motifs(lignes: list[str]) -> Motifs:
    """Compile les motifs du script bash ; seule l'écriture PCRE \\x{…} diffère en Python."""
    if len(lignes) != 4 or not all(lignes):
        raise ValueError("quatre motifs attendus sur l'entrée standard")
    return Motifs(*(re.compile(re.sub(r"\\x\{([0-9A-Fa-f]+)\}", lambda m: chr(int(m[1], 16)), l)) for l in lignes))


def git(racine: Path, *args: str, entree: bytes | None = None) -> bytes:
    """Sortie brute ; une erreur git lève, pour ne jamais conclure « rien trouvé » à tort."""
    return subprocess.run(["git", *args], cwd=racine, input=entree, capture_output=True, check=True).stdout


def commits_non_pousses(racine: Path) -> list[str]:
    return git(racine, "rev-list", "HEAD", "--not", "--remotes=origin").decode().split()


def versions(racine: Path, commit: str) -> list[tuple[str, str]]:
    """(objet, chemin) de chaque fichier ajouté ou modifié ; -m compare une fusion à chaque parent."""
    champs = git(racine, "diff-tree", "--root", "-r", "-m", "-z", "--no-renames", "--no-commit-id",
                 "--diff-filter=d", commit).decode("utf-8", "replace").split("\0")
    # Avec -z : « :mode mode objet objet état », puis le chemin, en alternance.
    return [(infos.split()[3], chemin) for infos, chemin in zip(champs[::2], champs[1::2])
            if infos.split()[1] != "160000"]  # sous-module : pas de contenu ici


def lignes_parquet(contenu: bytes) -> list[str]:
    """Valeurs distinctes de chaque colonne, en texte (compressé : une recherche brute n'y voit rien)."""
    with tempfile.TemporaryDirectory() as t, duckdb.connect(":memory:") as con:
        f = Path(t) / "v.parquet"
        f.write_bytes(contenu)
        colonnes = [r[0] for r in con.execute("DESCRIBE SELECT * FROM read_parquet(?)", [f.as_posix()]).fetchall()]
        valeurs = []
        for c in colonnes:
            q = '"' + c.replace('"', '""') + '"'
            valeurs += [r[0] for r in con.execute(
                f"SELECT DISTINCT CAST({q} AS VARCHAR) AS v FROM read_parquet(?) WHERE v IS NOT NULL",
                [f.as_posix()]).fetchall()]
        return colonnes + valeurs


def chercher(lignes: list[str], noms: list[str], motifs: Motifs, donnees: bool,
             termes: tuple[str, ...] = TERMES_PUBLICS) -> set[str]:
    """Natures de problème présentes dans ces lignes."""
    trouve = set()
    if any(motifs.chemin.search(l) for l in lignes):
        trouve.add("chemin de poste")
    if donnees and any(motifs.heure.search(l) for l in lignes):
        trouve.add("horodatage plus fin que le jour")
    if donnees and any(motifs.contrat.search(l) for l in lignes):
        trouve.add("nom de fichier de contrat")
    for numero, nom in enumerate(noms, 1):
        # Le test « in » écarte presque toutes les lignes avant l'expression régulière.
        if nom and any(nom.lower() in l.lower() and contient(l, nom, termes) for l in lignes):
            trouve.add(f"nom réel n° {numero}")
    return trouve


def analyser(racine: Path, noms: list[str], motifs: Motifs,
             termes: tuple[str, ...] = TERMES_PUBLICS) -> tuple[int, int, dict[tuple[str, str], list[str]]]:
    """Nombre de commits et de versions lus, puis {(nature, endroit): commits}."""
    commits = commits_non_pousses(racine)
    trouvailles: dict[tuple[str, str], list[str]] = {}
    deja: dict[tuple[str, bool], set[str]] = {}
    for commit in commits:
        def noter(natures: set[str], endroit: str) -> None:
            for n in natures:
                courts = trouvailles.setdefault((n, endroit), [])
                if commit[:7] not in courts:
                    courts.append(commit[:7])

        message = git(racine, "log", "-1", "--format=%B", commit).decode("utf-8", "replace")
        noter(chercher(message.splitlines(), noms, motifs, False, termes), "message du commit")
        for objet, chemin in versions(racine, commit):
            if motifs.interdits.search(chemin):
                noter({"fichier interdit"}, chemin)
            noter(chercher([chemin], noms, motifs, False, termes), f"chemin du fichier {chemin}"
                  if not any(n and contient(chemin, n, termes) for n in noms) else "chemin d'un fichier")
            parquet = chemin.endswith(".parquet")
            donnees = (chemin.startswith("donnees/") and (parquet or chemin.endswith(".csv"))
                       or chemin.startswith("dbt/seeds/") and chemin.endswith(".csv"))
            if (objet, donnees) not in deja:
                contenu = git(racine, "cat-file", "blob", objet)
                if parquet:
                    lignes = lignes_parquet(contenu)
                else:
                    lignes = [] if b"\0" in contenu else contenu.decode("utf-8", "replace").splitlines()
                deja[objet, donnees] = chercher(lignes, noms, motifs, donnees, termes)
            noter(deja[objet, donnees], chemin)
    return len(commits), len(deja), trouvailles


def main() -> None:
    motifs = lire_motifs(sys.stdin.read().splitlines())
    # Témoin, assemblé par morceaux : ce fichier ne doit pas contenir de chemin de poste entier.
    if not motifs.chemin.search("C:/" + "Users" + "/quelquun/x"):
        print("ÉCHEC : motif de chemin inopérant, contrôle sans valeur")
        sys.exit(1)
    commits, lus, trouvailles = analyser(RACINE, charger(), motifs)
    for (nature, endroit), courts in sorted(trouvailles.items()):
        suite = f" et {len(courts) - 5} autre(s)" if len(courts) > 5 else ""
        print(f"{nature} : {endroit} (commits {', '.join(courts[:5])}{suite})")
    print(f"{commits} commit(s) non poussé(s), {lus} version(s) de fichier lue(s), {len(trouvailles)} trouvaille(s)")
    if trouvailles:
        print("Corriger le fichier ne suffit pas : l'historique local est à réécrire avant le push.")
        sys.exit(1)


if __name__ == "__main__":
    main()
