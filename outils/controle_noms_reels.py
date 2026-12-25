"""Contrôle des noms réels de projet dans ce que le dépôt publie (jalon 4, critère C5).

Charge la liste depuis le fichier privé de correspondance (CSV UTF-8, colonnes pseudonyme et nom),
rangé hors du dépôt, puis cherche chaque nom, casse ignorée et en mot entier, dans :
  - les fichiers texte suivis du dernier commit (HEAD) et de l'index ;
  - les Parquet de HEAD et de l'index, colonne par colonne (compressés : grep n'y voit rien).

Fermé par défaut : fichier absent, illisible, vide ou rangé dans le dépôt → échec, jamais
« rien trouvé ». La sortie ne recopie aucun nom : une trouvaille est désignée par son numéro de
ligne dans le fichier privé.

Chemin du fichier : variable d'environnement NOMS_REELS, sinon la valeur locale du paramètre
Power Query « Fichier des noms réels » (copie de travail d'expressions.tmdl ; git n'en voit que la
valeur neutre).

Deux exclusions, et seulement deux :
  - le nom de ce dépôt (public par nature), lu sur le remote origin, jamais écrit ici ;
  - les TERMES_PUBLICS : identifiants publics qui contiennent un nom réel sans désigner le projet.
    Le terme est masqué, en entier, avant la recherche ; le nom seul reste cherché partout.
    Liste tenue à la main, jamais déduite de l'export : l'export est ce que l'on contrôle.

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

# Identifiants publics contenant un nom réel. Ajout : seulement après vérification de chaque
# trouvaille, avec sa raison.
TERMES_PUBLICS = (
    "linkedin-post",  # skill du harness, publié en clair par l'export public (skills.csv)
    "maj-profil-linkedin",  # autre skill du harness, cité par l'export public (decisions.csv)
)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=RACINE, capture_output=True, text=True, encoding="utf-8").stdout


def nom_du_depot() -> str:
    """Nom du dépôt public : dernier segment du remote origin, sinon du dossier."""
    url = git("remote", "get-url", "origin").strip()
    return re.sub(r"\.git$", "", url.rstrip("/").rsplit("/", 1)[-1]) if url else RACINE.name


def contient(texte: str, nom: str, termes_publics: tuple[str, ...] = TERMES_PUBLICS) -> bool:
    """Vrai si `nom` figure en mot entier (casse ignorée) une fois les termes publics masqués.

    Un terme public n'est masqué qu'en entier : pour le terme « atlas-post », « atlas-postx » et
    « mon-atlas-post » restent des trouvailles (voir tests/test_noms_reels.py).
    """
    for terme in termes_publics:
        texte = re.sub(r"(?<![\w-])" + re.escape(terme) + r"(?![\w-])", " ", texte, flags=re.I | re.A)
    # Frontières ASCII, comme git grep -w et le \W de DuckDB : « nomé » compte comme une trouvaille.
    return re.search(r"(?<!\w)" + re.escape(nom) + r"(?!\w)", texte, flags=re.I | re.A) is not None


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
    # Un nom égal à son pseudonyme (projet déjà public, comme « harness ») ou au nom de ce dépôt
    # n'est pas un secret.
    depot = nom_du_depot().lower()
    noms, publics = [], 0
    for l in lignes:
        nom = (l["nom"] or "").strip()
        if nom and nom.lower() in {(l["pseudonyme"] or "").strip().lower(), depot}:
            nom, publics = "", publics + 1
        noms.append(nom)
    print(f"Fichier privé de correspondance lu ({source}) : {len(noms)} lignes, "
          f"noms réels à chercher : {len({n for n in noms if n})} ({publics} nom(s) public(s) exclu(s) : "
          f"égal au pseudonyme ou au nom du dépôt ; {len(TERMES_PUBLICS)} terme(s) public(s) masqué(s)).")
    return noms


def main() -> None:
    noms = charger()
    trouvailles = masquees = 0

    # Fichiers texte : HEAD, puis index (ce que le prochain commit publierait). git grep présélectionne,
    # contient() tranche ligne par ligne (-z : fichier, numéro et texte séparés par NUL).
    for portee, args in [("HEAD", ["HEAD"]), ("index", ["--cached"])]:
        for numero, nom in enumerate(noms, 1):
            if not nom:
                continue
            sortie = git("grep", "-z", "-I", "-n", "-i", "-w", "-F", "-e", nom, *args, "--", ".")
            for ligne in sortie.splitlines():
                fichier, no_ligne, texte = ligne.split("\0", 2)
                if not contient(texte, nom):
                    masquees += 1
                    continue
                print(f"{portee} : nom réel n° {numero} dans {fichier}:{no_ligne}")
                trouvailles += 1

    # Parquet de HEAD puis de l'index, une seule fois par contenu : un Parquet neuf n'existe que
    # dans l'index, un Parquet modifié a deux contenus. « ls-tree » rend « mode type objet\tchemin »,
    # « ls-files -s » rend « mode objet étape\tchemin ».
    parquets = {}
    for sortie, rang in [(git("ls-tree", "-r", "HEAD"), 2), (git("ls-files", "-s"), 1)]:
        for ligne in sortie.splitlines():
            infos, chemin = ligne.split("\t", 1)
            if chemin.endswith(".parquet"):
                parquets[infos.split()[rang]] = chemin
    with tempfile.TemporaryDirectory() as t, duckdb.connect(":memory:") as con:
        for objet, p in parquets.items():
            cible = Path(t) / f"{objet}.parquet"
            cible.write_bytes(subprocess.run(["git", "cat-file", "blob", objet], cwd=RACINE, capture_output=True).stdout)
            colonnes = [r[0] for r in con.execute(
                "SELECT name FROM parquet_schema(?) WHERE (num_children IS NULL OR num_children = 0) "
                "AND name <> 'duckdb_schema'", [cible.as_posix()]).fetchall()]
            for c in colonnes:
                for numero, nom in enumerate(noms, 1):
                    if not nom:
                        continue
                    motif = r"(?i)(^|\W)" + re.escape(nom) + r"($|\W)"
                    valeurs = con.execute(
                        f'SELECT CAST("{c}" AS VARCHAR) AS v, count(*) FROM read_parquet(?) '
                        "WHERE regexp_matches(v, ?) GROUP BY v", [cible.as_posix(), motif]).fetchall()
                    n = sum(k for v, k in valeurs if contient(v, nom))
                    masquees += sum(k for v, k in valeurs if not contient(v, nom))
                    if n:
                        print(f"Parquet : nom réel n° {numero} dans {p}, colonne {c} ({n} valeur(s))")
                        trouvailles += 1
    print(f"{len(parquets)} Parquet lus ; {trouvailles} trouvaille(s) ; "
          f"{masquees} occurrence(s) écartée(s) car limitées à un terme public.")
    if trouvailles:
        print("RÉSULTAT : NOMS RÉELS PRÉSENTS")
        sys.exit(1)
    print("RÉSULTAT : aucun nom réel dans les fichiers suivis")


if __name__ == "__main__":
    main()
