"""Les deux feux binomiaux sont justes sur cas connus.

Les probabilités SQL (lgamma) sont confrontées à un calcul Python d'une autre méthode (fractions
exactes), et chaque cas du seed donne le feu attendu."""
from __future__ import annotations

import math
from fractions import Fraction
from pathlib import Path

import duckdb
import pytest


def binom(x_min: int, x_max: int, n: int, p: Fraction) -> float:
    return float(sum((math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(x_min, x_max + 1)), Fraction(0)))


@pytest.fixture(scope="module")
def cas(marts_cas: Path) -> dict[str, dict]:
    """Table de vérification de la base du jeu `cas` (jamais écrite en Parquet)."""
    with duckdb.connect(str(marts_cas.parent / "t.duckdb"), read_only=True) as con:
        curseur = con.execute("SELECT * FROM verif.verif_cas_feux")
        noms = [d[0] for d in curseur.description]
        return {l[0]: dict(zip(noms, l)) for l in curseur.fetchall()}


def test_chaque_cas_de_reference_donne_le_feu_attendu(cas):
    assert len(cas) == 12
    assert [(n, c["feu"], c["feu_attendu"]) for n, c in cas.items() if c["feu"] != c["feu_attendu"]] == []


def test_premier_passage_sur_20(cas):
    """Critère C2 : 8, 10, 11, 18, 19 et 20 réussis sur 20 contre 75 %."""
    feux = [cas[f"premier_passage_{k}_sur_20"]["feu"] for k in (8, 10, 11, 18, 19, 20)]
    assert feux == ["rouge", "orange", "vert", "vert", "orange", "orange"]


def test_probabilites_sql_egales_au_calcul_exact(cas):
    for nom, c in cas.items():
        x, n, p = int(c["x"]), int(c["n"]), Fraction(str(c["cible"]))
        assert c["p_bas"] == pytest.approx(binom(0, x, n, p), rel=1e-9), nom
        assert c["p_haut"] == pytest.approx(binom(x, n, n, p), rel=1e-9), nom
