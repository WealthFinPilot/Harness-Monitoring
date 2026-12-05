"""Filtre git « clean » de expressions.tmdl : remplace la valeur des paramètres Power Query
« Dossier des marts » et « Fichier des noms réels » par une valeur neutre au moment où git lit le
fichier (git add, diff, status). Le second désigne un fichier privé rangé hors du dépôt.

Pourquoi : Power BI Desktop n'admet pas de chemin relatif ; pour lire les Parquet, chaque
lecteur règle ce paramètre sur son chemin local, et Desktop l'écrit en clair dans le TMDL à
chaque enregistrement. Le dossier de travail garde le vrai chemin, le dépôt public ne reçoit
jamais qu'une valeur neutre. Le contrôle C5 avant push reste le second garde-fou.

Activation (une fois par clone, la configuration de filtre n'est pas versionnée) :
    git config filter.chemin-neutre.clean "python outils/chemin_neutre.py"
    git config filter.chemin-neutre.smudge cat      # requis avec required=true, sinon
    git config filter.chemin-neutre.required true   # l'extraction du fichier échoue

Lit l'entrée standard, écrit la sortie standard ; tout le reste du fichier passe à l'identique
(octets et fins de ligne compris).

Sens inverse, pour ouvrir le PBIP sur ce poste (après un clone ou un export TMDL qui a remis la
valeur neutre) : `python outils/chemin_neutre.py --local` écrit dans la copie de travail le
chemin absolu de donnees/mart/ de ce clone ; git continue de ne voir que la valeur neutre.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

EXPRESSIONS = (Path(__file__).resolve().parents[1] / "powerbi" / "HarnessMonitoring.SemanticModel"
               / "definition" / "expressions.tmdl")

NEUTRE = rb'"C:\chemin\vers\Harness-Monitoring\donnees\mart\"'
# Ligne d'expression du paramètre : seule la chaîne entre guillemets avant « meta » est visée.
MOTIF = re.compile(rb"^(expression 'Dossier des marts' = )\"[^\"\r\n]*\"", re.MULTILINE)


MOTIF_NOMS = re.compile("^(expression 'Fichier des noms réels' = )\"[^\"\r\n]*\"".encode("utf-8"), re.MULTILINE)


def neutraliser(contenu: bytes) -> bytes:
    """Rend le contenu avec la valeur des paramètres remplacée par leur valeur neutre (vide pour
    le fichier privé des noms réels : le rapport affiche alors les pseudonymes)."""
    contenu = MOTIF.sub(lambda m: m.group(1) + NEUTRE, contenu)
    return MOTIF_NOMS.sub(lambda m: m.group(1) + b'""', contenu)


def localiser() -> None:
    """Écrit dans la copie de travail le chemin réel de donnees/mart/ de ce clone."""
    reel = str(EXPRESSIONS.parents[3] / "donnees" / "mart") + "\\"
    contenu = EXPRESSIONS.read_bytes()
    nouveau = MOTIF.sub(lambda m: m.group(1) + b'"' + reel.encode("utf-8") + b'"', contenu)
    if nouveau == contenu and reel.encode("utf-8") not in contenu:
        raise SystemExit("paramètre « Dossier des marts » introuvable dans expressions.tmdl")
    EXPRESSIONS.write_bytes(nouveau)


if __name__ == "__main__":
    if sys.argv[1:] == ["--local"]:
        localiser()
    else:
        sys.stdout.buffer.write(neutraliser(sys.stdin.buffer.read()))
