"""Aucune trace de l'ancienne unité ni des deux cibles retirées (critère C3).

L'ancienne unité était le « M » (millions d'équivalents tokens d'entrée) ; les deux cibles
retirées : 10 demandes pour 10 sessions, et l'écart de 15 % à la médiane. Le contrôle cherche
leurs formes écrites (colonnes, formats, phrases, réglages) dans le code, le rapport et les
documents publiés. Contexte.md, journal des décisions, est hors champ : il raconte le passé.

Usage : .venv/Scripts/python outils/controle_ancienne_unite.py [--racine DOSSIER]
Code 0 si aucune trace ; 1 sinon, ou si aucun fichier n'a été lu (un contrôle qui ne lit rien ne
prouve rien).
"""
from __future__ import annotations

import argparse
import io
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
CHAMP = ("dbt", "pipeline", "outils", "powerbi", "docs", "README.md", "CLAUDE.md")
# Sorties de compilation et caches, jamais publiés.
EXCLUS = {"target", "logs", "__pycache__", ".pbi"}

MOTIFS: dict[str, re.Pattern] = {
    nom: re.compile(motif, re.IGNORECASE if insensible else 0)
    for nom, motif, insensible in [
        ("colonne en M", r"\b\w*(cout|conso|cumul|mediane|moyenne|semaine|valeur|evaluation)\w*_m\b", True),
        ("unité écrite", r"millions?\s+d['’]?\s*(équivalents|tokens)|équivalents?\s+tokens|tokens\s+d['’]entrée", True),
        # « 12 M », « (M) », format « 0.0 M » ou « & " M" » : M majuscule seul, après un nombre,
        # entre parenthèses ou entre guillemets avec une espace.
        ("unité M", r"\d\s+M\b|\(M\)|[\"']\s+M\b[^\w]|[0#]\s*\\?[\"']?M\\?[\"']?[\"';]", False),
        ("cible 10 pour 10 sessions", r"\b10\s+pour\s+10\b|pour[_ ]10[_ ]sessions|cible_pour_10|barrieres_cible|cible_demandes", True),
        ("cible 15 %", r"(?<![\d,.])15\s?%|(?<![\d.])0\.15\b|consommation_tolerance|feu_ratio", True),
        ("loi de Poisson", r"poisson", True),
    ]
}


def fichiers(racine: Path):
    moi = Path(__file__).resolve()
    for entree in CHAMP:
        chemin = racine / entree
        candidats = [chemin] if chemin.is_file() else sorted(p for p in chemin.rglob("*") if p.is_file())
        for fichier in candidats:
            if EXCLUS & set(fichier.relative_to(racine).parts) or fichier.resolve() == moi:
                continue
            yield fichier


def traces(racine: Path) -> tuple[int, list[str]]:
    """(nombre de fichiers texte lus, traces « fichier:ligne : motif : extrait »)."""
    lus, trouvees = 0, []
    for fichier in fichiers(racine):
        octets = fichier.read_bytes()
        if b"\x00" in octets:  # binaire (image, police)
            continue
        lus += 1
        for numero, ligne in enumerate(octets.decode("utf-8", errors="replace").splitlines(), 1):
            for nom, motif in MOTIFS.items():
                trouve = motif.search(ligne)
                if trouve:
                    extrait = ligne[max(0, trouve.start() - 40): trouve.end() + 40].strip()
                    trouvees.append(f"{fichier.relative_to(racine).as_posix()}:{numero} : {nom} : {extrait}")
    return lus, trouvees


def main(argv: list[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):  # console Windows en cp1252
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Cherche l'ancienne unité et les cibles retirées.")
    p.add_argument("--racine", type=Path, default=RACINE)
    args = p.parse_args(argv)
    print("Commande : python outils/controle_ancienne_unite.py")
    print("Champ : " + ", ".join(CHAMP) + " ; Contexte.md et les sorties de compilation exclus.")
    lus, trouvees = traces(args.racine)
    print(f"{lus} fichiers lus ; {len(MOTIFS)} familles de motifs : " + ", ".join(MOTIFS) + ".")
    for trace in trouvees:
        print("TRACE", trace)
    if not lus:
        print("Résultat : aucun fichier lu, rien n'est prouvé.")
        return 1
    print("Résultat : " + (f"{len(trouvees)} trace(s)" if trouvees else "aucune trace"))
    return 1 if trouvees else 0


if __name__ == "__main__":
    sys.exit(main())
