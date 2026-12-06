"""Critère C5 du jalon 4 : le masquage des termes publics du contrôle des noms réels reste étroit.

Noms fictifs : un fichier de test suivi ne doit contenir aucun nom réel."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from controle_noms_reels import contient  # noqa: E402

TERMES = ("atlas-post",)


@pytest.mark.parametrize("texte", [
    "Plus tard : `atlas-post` à la mise en ligne.",
    "26ba8dc2f1e8,ATLAS-POST,1",
    "atlas-post",
])
def test_terme_public_masque(texte: str) -> None:
    assert not contient(texte, "atlas", TERMES)


@pytest.mark.parametrize("texte", [
    "le projet Atlas avance",                    # nom seul
    "atlas-post et atlas dans la même ligne",    # terme masqué, nom seul conservé
    "atlas-postx",                               # terme prolongé : pas le terme public
    "mon-atlas-post",                            # terme précédé d'un tiret : pas le terme public
    "atlas-pré",                                 # autre composé
    "atlasé",                                    # frontière ASCII, comme git grep -w
])
def test_nom_reel_trouve(texte: str) -> None:
    assert contient(texte, "atlas", TERMES)


@pytest.mark.parametrize("texte", ["atlases", "geoatlas", "atlas_post"])
def test_mot_entier_seulement(texte: str) -> None:
    assert not contient(texte, "atlas", TERMES)
