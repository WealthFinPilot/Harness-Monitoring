"""Critère C2 du jalon 7 : les calculs sont justes sur cas connus.

Les valeurs attendues sont écrites en dur, calculées à la main depuis le jeu `cas`
(pipeline/synthetique.py : arrêt au 2026-12-23, semaines S43 à S51 closes, mois clos novembre).
Fenêtre active S48 à S51, précédente S44 à S47."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.commun import CAS, copier, lancer, mart_lignes, reecrire, revue, une


def approx(x):
    return pytest.approx(x, abs=1e-6)


def mois(mart: Path, m: str) -> dict:
    return {l["mesure"]: l for l in mart_lignes(mart, "fait_mois", f"mois = '{m}'")}


def contrat(mart: Path, nom: str) -> dict:
    return une(mart, "fait_contrats", f"contrat = '{nom}'")


def semaine(mart: Path, s: str) -> dict:
    return {l["poste"]: l for l in mart_lignes(mart, "fait_semaine_poste", f"semaine_courte = '{s}'")}


def carte(mart: Path, page: str, rang: int) -> dict:
    return une(mart, "fait_cartes", f"page = '{page}' AND rang = {rang}")


def titre(mart: Path, cle: str) -> dict:
    return une(mart, "fait_titres", f"cle = '{cle}'")


# ── Mesures du mois ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("m, mesure, valeur, effectif", [
    ("2026-10", "total", 45, 5),
    ("2026-10", "indice", None, 2),              # moins de 5 jalons clos : vide
    ("2026-10", "indice_avant", None, 0),
    ("2026-10", "outillage", 5 / 45, 5),
    ("2026-11", "total", 108, 10),
    ("2026-11", "indice", 6, 5),                 # médiane de 5, 4, 6, 9 et 8,5 $ par critère
    ("2026-11", "indice_avant", 6, 2),           # médiane des 8 et 4 $ d'octobre
    ("2026-11", "defauts_echappes", 1, 6),
    ("2026-11", "interventions", 2.25, 6),       # médiane d'un effectif pair
    ("2026-11", "prefixe", 40_000, 10),
    ("2026-11", "contexte", 150_000, 10),
    ("2026-11", "cout_appel", 103 / 100, 10),
    ("2026-11", "effort_fort", 0, 10),
    ("2026-11", "hors_jalon", 2 / 108, 10),
    ("2026-11", "outillage", 32 / 108, 10),      # harness 10 + 20, wiki 2
    ("2026-12", "total", 213, 8),
    ("2026-12", "indice", None, 2),
    ("2026-12", "defauts_echappes", 0, 2),       # les deux pages closes en décembre n'y sont pas
    ("2026-12", "cout_appel", 200 / 160, 8),
    ("2026-12", "effort_fort", (6 + 4) / 200, 8),
    ("2026-12", "outillage", 6 / 213, 8),
])
def test_mesure_du_mois(marts_cas, m, mesure, valeur, effectif):
    ligne = mois(marts_cas, m)[mesure]
    assert ligne["effectif"] == effectif
    assert (ligne["valeur"] is None) if valeur is None else (ligne["valeur"] == approx(valeur))


def test_mois_en_cours_partiel_et_mesures_lues(marts_cas):
    decembre = mois(marts_cas, "2026-12")
    assert decembre["total"]["partiel"] and decembre["total"]["mois_libelle"] == "Décembre (partiel)"
    assert not mois(marts_cas, "2026-11")["total"]["partiel"]
    assert decembre["premier_passage"]["valeur"] == approx(5 / 9)
    assert decembre["decisions_en_attente"]["valeur"] == 2


# ── Rattachements ───────────────────────────────────────────────────────────────────────────────

def test_session_partagee_entre_deux_contrats(marts_cas):
    """Session 8 (10 $) par moitiés, session 17 (16 $) aux trois quarts et au quart."""
    assert contrat(marts_cas, "harness-C01")["usd_reparti"] == approx(10 * 0.5 + 9 + 20)
    assert contrat(marts_cas, "P01-C02")["usd_reparti"] == approx(15 + 10 * 0.5)
    assert contrat(marts_cas, "P02-C05")["usd_reparti"] == approx(16 * 0.75)
    assert contrat(marts_cas, "P02-C04")["usd_reparti"] == approx(14 + 16 * 0.25)


def test_le_projet_de_la_session_decide_du_poste(marts_cas):
    """Session de P01 sous un contrat d'outillage (S46) : jalons de projet ; sessions de harness
    sous un contrat de projet (S45) ou d'outillage (S48) : outillage."""
    assert semaine(marts_cas, "S46")["jalons"]["usd"] == approx(9 + 7)
    assert semaine(marts_cas, "S46")["outillage"]["usd"] == 0
    assert semaine(marts_cas, "S45")["outillage"]["usd"] == approx(10)
    assert semaine(marts_cas, "S45")["jalons"]["usd"] == approx(15 + 8)
    assert semaine(marts_cas, "S48")["outillage"]["usd"] == approx(20)
    assert semaine(marts_cas, "S48")["jalons"]["usd"] == approx(14)


def test_projet_renomme_sous_son_nom_actuel(marts_cas):
    assert une(marts_cas, "dim_projet", "projet = 'P03'")["projet_actuel"] == "P05"
    assert une(marts_cas, "fait_projet_mois", "projet_actuel = 'P05' AND mois = '2026-11'")["usd"] == approx(7)
    assert mart_lignes(marts_cas, "fait_projet_mois", "projet_actuel = 'P03'") == []
    assert une(marts_cas, "fait_pareto", "axe = 'Projets' AND element = 'P05'")["valeur"] == approx(22)


def test_contrat_repris(marts_cas):
    """Le refus passé sous l'ancien nom compte pour le contrat actuel : après correction."""
    repris = contrat(marts_cas, "P05-C01")
    assert (repris["issue"], repris["nb_passages"]) == ("apres_correction", 2)
    assert repris["usd_reparti"] == approx(7 + 22)
    assert contrat(marts_cas, "P03-C01")["issue"] is None


# ── Pages V3 ────────────────────────────────────────────────────────────────────────────────────

def test_ce_qui_est_une_page(marts_cas):
    """Accepté, sans critère, sans fichier de contrat, sans passage, sans suivi de défauts : ni
    l'« introuvable » sans critère, ni le contrat sans critère mais évalué, ni le contrat rédigé sans
    critère ni évaluateur."""
    assert [l["contrat"] for l in mart_lignes(marts_cas, "fait_contrats", "est_page")] == ["P02-C06", "P02-C07"]
    assert not contrat(marts_cas, "P03-C01")["est_page"]
    assert not contrat(marts_cas, "P01-C04")["est_page"]
    sans_critere = contrat(marts_cas, "P01-C05")
    assert not sans_critere["est_page"] and sans_critere["issue"] == "sans_evaluateur"


def test_page_dans_les_postes_et_la_trajectoire(marts_cas):
    assert semaine(marts_cas, "S50")["jalons"]["usd_pages"] == approx(12)
    assert semaine(marts_cas, "S51")["jalons"]["usd_pages"] == approx(24)
    s51 = une(marts_cas, "fait_trajectoire", "semaine_courte = 'S51'")
    assert (s51["jalons"], s51["pages"], s51["usd"]) == (3, 2, approx(24 + 12 + 29))


def test_page_hors_du_cout_par_jalon_du_premier_passage_et_du_controle(marts_cas):
    page = contrat(marts_cas, "P02-C06")
    assert (page["issue"], page["usd_par_critere"], page["nb_passages"]) == (None, None, 0)
    assert une(marts_cas, "fait_cout_jalon", "semaine_courte = 'S51'")["jalons"] == 3
    assert sum(l["jalons"] for l in mart_lignes(marts_cas, "fait_issues")) == 11


def test_jalon_ouvert_hors_du_cout_par_jalon(marts_cas):
    """P01-C03 (130 $, ouvert) : ni jalon de projet, ni médiane, ni issue."""
    ouvert = contrat(marts_cas, "P01-C03")
    assert ouvert["usd_reparti"] == approx(130) and not ouvert["est_jalon_projet"] and ouvert["issue"] is None


# ── Vue d'ensemble ──────────────────────────────────────────────────────────────────────────────

def test_quatre_indicateurs_sur_les_deux_fenetres(marts_cas):
    apres = une(marts_cas, "fait_kpi", "fenetre = 'apres'")
    avant = une(marts_cas, "fait_kpi", "fenetre = 'avant'")
    assert (apres["semaine_debut"], apres["semaine_fin"]) == ("S48", "S51")
    assert apres["usd_semaine"] == approx(147 / 4) and avant["usd_semaine"] == approx(84 / 4)
    assert apres["part_jalons"] == approx(118 / 147) and avant["part_jalons"] == approx(68 / 84)
    assert apres["part_jalons_sans_pages"] == approx(82 / 147)
    assert apres["part_outillage"] == approx(26 / 147) and avant["part_outillage"] == approx(12 / 84)
    assert apres["part_sans_contrat"] == approx(3 / 147)
    assert (apres["mediane_jalon"], apres["jalons"]) == (None, 3)        # sous le minimum de 5
    assert (avant["mediane_jalon"], avant["jalons"]) == (approx(17), 6)  # 5, 8, 16, 18, 20, 20


def test_trajectoire_et_cout_par_jalon(marts_cas):
    traj = mart_lignes(marts_cas, "fait_trajectoire", ordre="debut_semaine")
    assert [l["semaine_courte"] for l in traj] == [f"S{n}" for n in range(44, 52)]
    assert [l["jalons_cumules"] for l in traj] == [2, 2, 4, 6, 7, 7, 8, 11]
    assert [l["usd_cumule"] for l in traj] == [approx(x) for x in (36, 36, 64, 87, 105, 105, 117, 182)]
    glissant = mart_lignes(marts_cas, "fait_cout_jalon", ordre="debut_semaine")
    assert [(l["semaine_courte"], l["jalons"]) for l in glissant] == [
        ("S47", 6), ("S48", 5), ("S49", 5), ("S50", 4), ("S51", 3)]
    assert [l["mediane"] for l in glissant] == [approx(17), approx(18), approx(18), None, None]


def test_pareto_des_trois_axes(marts_cas):
    def axe(nom):
        return [(l["element"], l["valeur"], l["dans_80"]) for l in
                mart_lignes(marts_cas, "fait_pareto", f"axe = '{nom}'", ordre="rang")]
    assert axe("Projets") == [("P02", 69, True), ("P01", 30, True), ("harness", 26, True), ("P05", 22, False)]
    assert axe("Sous-agents") == [("general-purpose", 8, True), ("Explore", 4, True),
                                  ("evaluateur-jalon", 2, False), ("bibliothecaire", 1, False)]
    assert axe("Skills") == [("contrat-jalon", 4, True), ("dataviz", 2, True), ("impeccable", 1, False)]
    # Seuil de matérialité (2 %) : appliqué aux sous-agents, rapportés à la dépense totale.
    texte = titre(marts_cas, "pareto_sous_agents")["sous_titre"]
    assert "10,2\xa0%" in texte and "general-purpose (5,4\xa0%), Explore (2,7\xa0%)." in texte
    assert "evaluateur-jalon" not in texte


# ── Feux, décisions et textes ───────────────────────────────────────────────────────────────────

def test_refus_et_issues(marts_cas):
    refus = carte(marts_cas, "controle", 2)
    assert (refus["valeur"], refus["couleur"]) == ("3 sur 4", "vert")


def test_trois_decisions_affichees_et_le_nombre_en_attente(marts_cas):
    """Cinq décisions en décembre : trois lignes, deux en attente ; novembre n'en a pas."""
    decisions = mart_lignes(marts_cas, "fait_decisions", "affichee", ordre="rang")
    assert [(d["mois"], d["rang"]) for d in decisions] == [("2026-12", 1), ("2026-12", 2), ("2026-12", 3)]
    assert all("proposée" in d["entete"] for d in decisions)
    assert titre(marts_cas, "synthese")["titre"] == "Novembre, dernier mois clos\xa0: rien à changer."
    panneau = titre(marts_cas, "synthese_decisions")
    assert panneau["titre"] == "Décembre, partiel\xa0: 3 décisions en vue"
    assert panneau["sous_titre"] == "En attente, hors des 3\xa0: 2."


def test_barrieres(marts_cas):
    hooks = {l["hook"]: l for l in mart_lignes(marts_cas, "fait_barrieres_hooks")}
    push = hooks["confirmer-push"]
    assert (push["demandes"], push["connues"], push["acceptees"], push["refusees"], push["inconnues"]) == (5, 4, 3, 1, 1)
    assert hooks["barriere-suppression"]["proposition"] == "noter sans demander"
    assert push["proposition"] == "—"
    assert hooks["check-python"]["declenchements_texte"] == "jamais déclenché"
    assert titre(marts_cas, "barrieres")["titre"] == "6 demandes d'accord suivies, 1 refus."


# ── Variantes du jeu ────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def marts_sans_decision(tmp_path_factory) -> Path:
    """Aucune décision ; 10 premiers passages réussis sur 20 ; douze skills de plus dans la fenêtre."""
    dossier = tmp_path_factory.mktemp("sans_decision")
    export = copier(CAS, dossier / "export")
    reecrire(export, "decisions", lambda l: [])
    revue(export, "2026-12", "decisions_en_attente", valeur=0)
    revue(export, "2026-12", "premier_passage", valeur=0.5, effectif=20)
    reecrire(export, "skills", lambda l: l + [
        {"session": l[0]["session"], "skill": f"skill-{n:02d}", "appels": "1"} for n in range(12)])
    return lancer(export, dossier)


def test_vocabulaire_pose_sur_les_decisions(marts_cas):
    """Les mots de l'export deviennent ceux du rapport ; les colonnes brutes et les nombres restent."""
    for d in mart_lignes(marts_cas, "fait_decisions"):
        montre = " ".join((d["titre"], d["texte_preuve"], d["texte_effet"]))
        assert "jalon" not in montre and "journaliser" not in montre
        assert re.findall(r"\d+", d["texte_preuve"]) == re.findall(r"\d+", d["preuve"])
        assert d["en_clair"]
    titres = [d["titre"] for d in mart_lignes(marts_cas, "fait_decisions")]
    assert any(t.endswith("Masquer à Claude 2 modes d'emploi inutilisés") for t in titres)
    assert any(t.endswith("Supprimer un fichier : noter sans demander") for t in titres)


def test_mois_sans_decision(marts_sans_decision):
    assert mart_lignes(marts_sans_decision, "fait_decisions") == []
    assert titre(marts_sans_decision, "synthese")["sous_titre"] .endswith(
        "Décembre est en cours\xa0: aucune décision ne s'annonce.")
    panneau = titre(marts_sans_decision, "synthese_decisions")
    assert panneau["titre"] == "Décembre, partiel\xa0: aucune décision en vue" and panneau["sous_titre"] is None


def test_premier_passage_10_sur_20(marts_sans_decision):
    """Sous l'objectif (feu orange), sans alerte : 10 n'est pas sous 10."""
    c = carte(marts_sans_decision, "controle", 1)
    assert (c["valeur"], c["couleur"], c["badge"]) == ("10 sur 20", "orange", "Sous l'objectif, sans alerte")
    assert "orange à 10 ou moins et à 19 ou plus" in c["detail"]


def test_pareto_regroupe_le_reste(marts_sans_decision):
    """Quinze skills : dix barres, puis « Autres (5) », qui ferme la courbe à 100 %."""
    skills = mart_lignes(marts_sans_decision, "fait_pareto", "axe = 'Skills'", ordre="rang")
    assert len(skills) == 11
    assert skills[-1]["element"] == "Autres (5)" and skills[-1]["part_cumulee"] == approx(1)
    assert sum(l["valeur"] for l in skills) == 7 + 12


def test_premier_passage_8_sur_20(tmp_path):
    """Rouge, et sous le seuil d'alerte : 8 est sous 10 sur 20 jalons."""
    export = copier(CAS, tmp_path / "export")
    revue(export, "2026-12", "premier_passage", valeur=0.4, effectif=20)
    mart = lancer(export, tmp_path)
    c = carte(mart, "controle", 1)
    assert (c["couleur"], c["badge"]) == ("rouge", "Sous l'objectif et sous l'alerte")
    assert titre(mart, "controle")["titre"] == "Validés du premier coup\xa0: sous l'objectif de 75\xa0% et sous le seuil d'alerte."
