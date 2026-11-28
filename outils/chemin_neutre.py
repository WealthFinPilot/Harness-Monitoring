"""Filtre git « clean » de expressions.tmdl : remplace la valeur du paramètre Power Query
« Dossier des marts » par une valeur neutre au moment où git lit le fichier (git add, diff,
status).

Pourquoi : Power BI Desktop n'admet pas de chemin relatif ; pour lire les Parquet, chaque
lecteur règle ce paramètre sur son chemin local, et Desktop l'écrit en clair dans le TMDL à
chaque enregistrement. Le dossier de travail garde le vrai chemin, le dépôt public ne reçoit
jamais qu'une valeur neutre. Le contrôle C5 avant push reste le second garde-fou.

Activation (une fois par clone, la configuration de filtre n'est pas versionnée) :
    git config filter.chemin-neutre.clean "python outils/chemin_neutre.py"
    git config filter.chemin-neutre.required true

Lit l'entrée standard, écrit la sortie standard ; tout le reste du fichier passe à l'identique
(octets et fins de ligne compris).
"""
from __future__ import annotations

import re
import sys

NEUTRE = rb'"C:\chemin\vers\Harness-Monitoring\donnees\mart\"'
# Ligne d'expression du paramètre : seule la chaîne entre guillemets avant « meta » est visée.
MOTIF = re.compile(rb"^(expression 'Dossier des marts' = )\"[^\"\r\n]*\"", re.MULTILINE)


def neutraliser(contenu: bytes) -> bytes:
    """Rend le contenu avec la valeur du paramètre remplacée par la valeur neutre."""
    return MOTIF.sub(lambda m: m.group(1) + NEUTRE, contenu)


if __name__ == "__main__":
    sys.stdout.buffer.write(neutraliser(sys.stdin.buffer.read()))
