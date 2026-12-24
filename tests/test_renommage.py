"""Projet renommé : la règle ne fusionne qu'un projet dont TOUS les contrats sont repris ailleurs.

La v2 synthétique porte le cas partiel : P04 a un contrat introuvable repris par P05, mais un autre
contrat encore présent ; il ne doit pas être fusionné. La variante retire ce second contrat : P04
devient l'ancien nom de P05. Le cas vers un projet d'outillage est au test unitaire dbt
(dbt/models/staging/staging.yml)."""
from __future__ import annotations

import pytest

from tests.commun import V2, copier, lancer, mart_lignes, reecrire


def test_cas_partiel_non_fusionne(tmp_path):
    mart = lancer(V2, tmp_path)
    assert mart_lignes(mart, "dim_projet", "projet <> projet_actuel") == []


def test_renommage_complet_cumule_sous_le_nom_actuel(tmp_path):
    export = copier(V2, tmp_path / "export")
    reecrire(export, "contrats", lambda l: [c for c in l if c["contrat"] != "P04-C02"])
    mart = lancer(export, tmp_path)
    assert [(l["projet"], l["projet_actuel"]) for l in mart_lignes(mart, "dim_projet", "projet <> projet_actuel")] \
        == [("P04", "P05")]
    # Les faits gardent les deux pseudonymes ; les totaux par projet les réunissent.
    sessions = mart_lignes(mart, "fait_sessions", "projet = 'P04'")
    assert sessions and all(s["projet_actuel"] == "P05" for s in sessions)
    mois = sessions[0]["mois"]
    reunis = mart_lignes(mart, "fait_projet_mois", f"projet_actuel = 'P05' AND mois = '{mois}'")[0]
    assert reunis["usd"] == pytest.approx(sum(s["usd_total"] for s in mart_lignes(
        mart, "fait_sessions", f"projet IN ('P04', 'P05') AND mois = '{mois}'")))
