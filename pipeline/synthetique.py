"""Génère le jeu synthétique v1 et v2 de donnees/synthetique/, au format exact de la variante
publique d'exporter.py (VERSION_SCHEMA = 4, D28 du harness). « v1 » et « v2 » désignent deux
états successifs du journal, tous deux au schéma 4 : pas des versions de schéma.

Pourquoi un générateur plutôt que des CSV écrits à la main : les deux versions restent cohérentes
entre elles (v2 = v1 + évolutions), et le format (tri, valeur absente, fin de ligne) est produit
par le même code que celui de l'exporteur, pas recopié.

Cas piégés, vérifiés par tests/ :
  - S_MODIFIEE : session en cours au moment de la v1, reprise en v2 avec un coût, des sous-agents
    et des modèles différents → ses lignes filles doivent être remplacées, pas ajoutées ;
  - S_ABSENTE : présente en v1, absente de la v2 (défaut amont : le journal est cumulatif) → à
    signaler, pas à supprimer ;
  - deux barrières identiques le même jour : deux lignes légitimes, pas un doublon ;
  - une barrière sans session ni projet connu (projet « ? », session vide) ;
  - le libellé de modèle « <synthetic> » des transcripts → famille « autre » en staging ;
  - une session sans prompt humain ni durée (évaluation automatisée) ;
  - évaluations (jalon 2) :
    * S_MODIFIEE porte un passage REFUSÉ en v1, puis REFUSÉ et ACCEPTÉ en v2 → ses évaluations
      sont remplacées, sans doublon (contrat, passage) ;
    * S_ANTERIEURE n'apparaît qu'en v2, avec un passage antérieur à celui de S_DECALEE sur le
      même contrat → le passage de S_DECALEE, session inchangée, passe du rang 1 au rang 2 ;
    * S_ABSENTE porte le passage 1 de P03-C01 en v1 ; en v2 elle a disparu et le passage 1 de
      P03-C01 appartient à une autre session → le rang conservé de S_ABSENTE n'est plus fiable ;
    * une session du harness évalue P04-C01 : le projet d'un passage est celui du contrat ;
    * un passage sans contrat nommé ni verdict lisible (champs vides) ;
    * harness-C02 : dernier passage REFUSÉ, statut accepté en v2 → clos par décision ;
  - contrats : statut qui passe d'« ouvert » à « accepté », contrat absent de la v2 (C_ABSENT,
    conservé et signalé), « introuvable » sans modifications, « autre », jamais évalué ;
  - barrières et hooks (jalon 3) : B_ABSENTE disparaît de la v2 (conservée et signalée) ; une
    barrière de S_EN_COURS, absente de sessions.csv (chargée, signalée) ; une catégorie « autre » ;
    protect-transcripts passe d'actif à inactif ; barriere-suppression, actif, jamais déclenché ;
    H_ABSENT disparaît de la v2 ; confirmer-push journalisé seulement depuis le 2026-11-01.
  - schéma 4 : un type de sous-agent aux jetons par catégorie inconnus (S_JETONS_VIDES, champs
    vides) ; un changement disparu de la v2 (CH_ABSENT, conservé et signalé) ; un changement à
    l'identifiant vide ; une ligne de connaissances dont le compte change et une qui disparaît
    entre v1 et v2 (table remplacée en bloc) ; un contrat introuvable avec son successeur.

Unités, comme dans le journal du harness : coûts en équivalents tokens d'entrée (pas en
millions), arrondis à 2 décimales ; cout_sous_agents = somme des coûts de ses sous-agents.

Usage : .venv/Scripts/python -m pipeline.synthetique   (réécrit donnees/synthetique/v1 et v2)
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
SORTIE = RACINE / "donnees" / "synthetique"

# En-têtes de la variante publique, dans l'ordre d'ENTETES_PUBLIC d'exporter.py.
ENTETES = {
    "sessions": ["session", "projet", "jour", "duree_min", "prompts", "appels_api",
                 "jetons_bruts", "cout_principal", "cout_sous_agents", "jetons_entree",
                 "jetons_cache_ecrit", "jetons_cache_relu", "jetons_sortie", "actif_min", "nature"],
    "sous_agents": ["session", "type", "lancements", "cout", "appels_api", "jetons_bruts",
                    "jetons_entree", "jetons_cache_ecrit", "jetons_cache_relu", "jetons_sortie"],
    "modeles": ["session", "role", "modele", "appels", "cout", "jetons_bruts"],
    "outils": ["session", "outil", "appels"],
    "skills": ["session", "skill", "appels"],
    "verdicts": ["session", "verdict", "nombre"],
    "barrieres": ["jour", "hook", "decision", "outil", "agent", "projet", "session", "evenement",
                  "categorie", "reponse"],
    "evaluations": ["session", "contrat", "passage", "verdict", "cout", "jour"],
    "contrats": ["contrat", "projet", "ouvert", "statut", "modifications", "clos", "successeur",
                 "defauts_echappes"],
    "hooks": ["hook", "decisions", "journalise_depuis", "actif"],
    "changements": ["changement", "jour", "objet", "identifiant", "nature", "decision"],
    "connaissances": ["jour", "type", "notes"],
}

OPUS, SONNET, HAIKU = "claude-opus-4-7", "claude-sonnet-4-6", "claude-haiku-4-5"


def sid(n: int) -> str:
    """Identifiant de session au format de l'exporteur : 12 premiers caractères d'un SHA-256."""
    return hashlib.sha256(f"synthetique-{n:02d}".encode("utf-8")).hexdigest()[:12]


S_MODIFIEE, S_ABSENTE = sid(6), sid(5)
S_DECALEE, S_ANTERIEURE = sid(8), sid(12)
C_ABSENT = "P02-C02"
S_JETONS_VIDES = (sid(8), "Explore")  # session et type : transcript du sous-agent non lu


def session(n, projet, jour, duree, prompts, appels, jetons, cout_principal, sous_agents=(),
            modeles=None, outils=None, skills=None, verdicts=None, evaluations=()) -> dict:
    """Une session dans la forme interne de l'exporteur ; sous_agents : (type, n, coût, appels,
    jetons). cout_sous_agents est calculé, comme dans usage_session.py, pour rester cohérent.
    evaluations : (contrat, verdict, coût, heure « HH:MM ») ; l'heure ne sert qu'au rang du
    passage, comme l'horodatage exact dans l'exporteur, et n'est jamais écrite."""
    sa = {t: {"n": k, "cout": c, "appels_api": a, "jetons_bruts": j}
          for t, k, c, a, j in sous_agents}
    return {"session": sid(n), "projet": projet, "jour": jour, "duree_min": duree,
            "prompts": prompts, "appels_api": appels, "jetons_bruts": jetons,
            "cout_principal": cout_principal,
            "cout_sous_agents": round(sum(v["cout"] for v in sa.values()), 2),
            "sous_agents": sa, "modeles": modeles or {}, "outils": outils or {},
            "skills": skills or {}, "verdicts": verdicts or {},
            # D25 : hors du projet harness, vide. Contrats synthétiques du harness ouverts du
            # 2026-10-22 au 10-24 et du 2026-11-07 au 11-17 : chantier ces jours-là.
            "nature": None if projet != "harness" else
                      "chantier" if jour in ("2026-10-24", "2026-11-08", "2026-11-17") else "entretien",
            "evaluations": [{"contrat": c, "verdict": v, "cout": k, "debut": f"{jour}T{h}"}
                            for c, v, k, h in evaluations]}


def sessions_v1() -> list[dict]:
    """Huit sessions du 2026-10-17 au 2026-11-10, cinq projets dont « harness »."""
    return [
        session(1, "harness", "2026-10-17", 95, 14, 210, 18_500_000, 4_120_345.5,
                [("Explore", 2, 610_220.1, 38, 1_900_000), ("documentaliste", 1, 380_040.0, 22, 1_250_000),
                 ("evaluateur-jalon", 1, 95_000.0, 6, 300_000)],
                {f"principal {OPUS}": 150, f"sous-agent {SONNET}": 40, f"sous-agent {HAIKU}": 20},
                {"Bash": 30, "Read": 45, "Edit": 12, "mcp__context7": 4}, {"contrat-jalon": 1},
                evaluations=[(None, None, 95_000.0, "16:00")]),
        session(2, "P01", "2026-10-21", 60, 9, 115, 9_800_000, 2_310_000.25,
                [("verif-donnees", 1, 450_300.0, 25, 1_400_000)],
                {f"principal {OPUS}": 90, f"sous-agent {SONNET}": 25},
                {"Bash": 18, "Read": 22, "Write": 3}),
        session(3, "harness", "2026-10-24", 130, 20, 280, 26_000_000, 5_800_112.0,
                [("evaluateur-jalon", 2, 1_020_500.4, 60, 3_300_000), ("Explore", 1, 300_100.0, 18, 950_000)],
                {f"principal {OPUS}": 200, f"sous-agent {OPUS}": 60, f"sous-agent {HAIKU}": 18},
                {"Bash": 40, "Read": 60, "Edit": 25, "Write": 4}, {"contrat-jalon": 2},
                {"REFUSÉ": 1, "ACCEPTÉ": 1},
                [("harness-C01", "REFUSÉ", 540_300.2, "10:00"), ("harness-C01", "ACCEPTÉ", 480_200.2, "15:30")]),
        session(4, "P02", "2026-10-29", 40, 6, 70, 5_200_000, 1_150_000.0, (),
                {f"principal {SONNET}": 70}, {"Read": 15, "Edit": 6}),
        session(5, "P03", "2026-11-02", 25, 3, 31, 1_900_000, 420_000.0,
                [("evaluateur-jalon", 1, 150_000.0, 9, 480_000)],
                {f"principal {HAIKU}": 30, "principal <synthetic>": 1, f"sous-agent {OPUS}": 9}, {"Read": 5}, {},
                {"REFUSÉ": 1}, [("P03-C01", "REFUSÉ", 150_000.0, "11:00")]),
        session(6, "P01", "2026-11-05", 75, 11, 125, 12_000_000, 2_900_000.0,
                [("documentaliste", 1, 280_000.0, 15, 900_000), ("evaluateur-jalon", 1, 310_000.0, 18, 990_000)],
                {f"principal {OPUS}": 110, f"sous-agent {SONNET}": 15},
                {"Bash": 20, "Read": 30, "mcp__context7": 2}, {}, {"REFUSÉ": 1},
                [("P01-C01", "REFUSÉ", 310_000.0, "14:00")]),
        session(7, "harness", "2026-11-08", None, 0, 27, 1_600_000, 35_000.0,
                [("evaluateur-jalon", 1, 410_000.0, 25, 1_300_000)],
                {f"principal {HAIKU}": 2, f"sous-agent {OPUS}": 25}, {"Read": 12},
                {}, {"CONTRAT INSUFFISANT": 1},
                [("harness-C02", "CONTRAT INSUFFISANT", 410_000.0, "09:00")]),
        session(8, "P02", "2026-11-10", 50, 7, 92, 7_100_000, 1_600_000.0,
                [("Explore", 1, 220_000.0, 12, 700_000), ("evaluateur-jalon", 1, 260_000.0, 15, 820_000)],
                {f"principal {SONNET}": 80, f"sous-agent {HAIKU}": 12}, {"Bash": 10, "Read": 25},
                {}, {"ACCEPTÉ": 1}, [("P02-C01", "ACCEPTÉ", 260_000.0, "10:00")]),
    ]


def sessions_v2() -> list[dict]:
    """v1 sans S_ABSENTE, S_MODIFIEE reprise (session poursuivie après la v1), cinq nouvelles dont
    S_ANTERIEURE, datée d'avant S_DECALEE mais journalisée après la v1 (restée ouverte)."""
    garde = [s for s in sessions_v1() if s["session"] not in (S_ABSENTE, S_MODIFIEE)]
    modifiee = session(6, "P01", "2026-11-05", 140, 19, 230, 21_000_000, 5_100_000.0,
                       [("documentaliste", 2, 560_000.0, 30, 1_800_000),
                        ("evaluateur-jalon", 2, 700_250.0, 40, 2_200_000),
                        ("Explore", 1, 150_000.0, 10, 480_000)],
                       {f"principal {OPUS}": 190, f"sous-agent {SONNET}": 30, f"sous-agent {OPUS}": 40},
                       {"Bash": 35, "Read": 50, "Edit": 14, "mcp__context7": 3}, {"contrat-jalon": 1},
                       {"REFUSÉ": 1, "ACCEPTÉ": 1},
                       [("P01-C01", "REFUSÉ", 310_000.0, "14:00"), ("P01-C01", "ACCEPTÉ", 390_250.0, "19:00")])
    nouvelles = [
        session(9, "P04", "2026-11-13", 20, 4, 40, 2_400_000, 380_000.0, (),
                {f"principal {SONNET}": 40}, {"Read": 8}),
        session(10, "harness", "2026-11-17", 110, 16, 245, 21_500_000, 4_700_000.0,
                [("verif-donnees", 1, 520_000.0, 28, 1_600_000), ("Explore", 3, 900_000.0, 55, 2_800_000),
                 ("evaluateur-jalon", 2, 600_000.0, 34, 1_900_000)],
                {f"principal {OPUS}": 170, f"sous-agent {SONNET}": 45, f"sous-agent {HAIKU}": 30},
                {"Bash": 38, "Read": 52, "Edit": 20}, {}, {"REFUSÉ": 1, "ACCEPTÉ": 1},
                [("harness-C02", "REFUSÉ", 330_000.0, "10:00"), ("P04-C01", "ACCEPTÉ", 270_000.0, "16:00")]),
        session(11, "P01", "2026-11-20", 65, 10, 120, 9_900_000, 2_050_000.0,
                [("documentaliste", 1, 300_000.0, 20, 950_000), ("bibliothecaire", 2, 60_000.0, 6, 210_000)],
                {f"principal {OPUS}": 100, f"sous-agent {SONNET}": 26}, {"Bash": 15, "Read": 28}),
        session(12, "P02", "2026-11-09", 35, 5, 60, 4_000_000, 900_000.0,
                [("evaluateur-jalon", 1, 240_000.0, 14, 760_000)],
                {f"principal {SONNET}": 46, f"sous-agent {OPUS}": 14}, {"Read": 10}, {},
                {"REFUSÉ": 1}, [("P02-C01", "REFUSÉ", 240_000.0, "18:00")]),
        session(13, "P03", "2026-11-21", 30, 4, 38, 2_300_000, 510_000.0,
                [("evaluateur-jalon", 1, 170_000.0, 10, 540_000)],
                {f"principal {HAIKU}": 28, f"sous-agent {OPUS}": 10}, {"Read": 7}, {},
                {"ACCEPTÉ": 1}, [("P03-C01", "ACCEPTÉ", 170_000.0, "11:00")]),
    ]
    return garde + [modifiee] + nouvelles


def jetons(total: int) -> list[int]:
    """Répartit un total de jetons en entrée, cache écrit, cache relu, sortie ; la sortie prend le
    reste, si bien que la somme égale toujours le total, comme dans l'exporteur."""
    entree, ecrit, relu = total // 50, total // 10, total * 4 // 5
    return [entree, ecrit, relu, total - entree - ecrit - relu]


def parts(total: float, poids: list[int], decimales: int) -> list[float]:
    """Répartit `total` au prorata de `poids` ; la dernière part prend le reste, donc la somme
    des parts égale exactement le total arrondi."""
    sorties = [round(total * p / sum(poids), decimales) for p in poids[:-1]]
    return sorties + [round(total - sum(sorties), decimales)]


def modeles_chiffres(s: dict) -> list[list]:
    """Lignes de modeles.csv : le coût et les jetons de chaque rôle répartis sur ses modèles au
    prorata des appels. Leur somme par rôle égale donc le coût du rôle dans sessions.csv."""
    lignes = []
    for role, cout, bruts in (("principal", s["cout_principal"], s["jetons_bruts"]),
                              ("sous-agent", s["cout_sous_agents"],
                               sum(v["jetons_bruts"] for v in s["sous_agents"].values()))):
        noms = {cle.split(" ", 1)[1]: n for cle, n in s["modeles"].items() if cle.split(" ", 1)[0] == role}
        if noms:
            couts, bruts_modele = parts(cout, list(noms.values()), 2), parts(bruts, list(noms.values()), 0)
            lignes += [[s["session"], role, m, n, c, int(j)]
                       for (m, n), c, j in zip(noms.items(), couts, bruts_modele)]
    return lignes


def contrats_v1() -> list[list]:
    """Contrats au format public, sans clos, successeur ni defauts_echappes (voir contrats_v4)."""
    return [
        ["harness-C01", "harness", "2026-10-22", "accepté", 1],
        ["harness-C02", "harness", "2026-11-07", "ouvert", 0],
        ["P01-C01", "P01", "2026-11-04", "ouvert", 0],
        ["P01-C02", "P01", "2026-10-20", "accepté", 2],
        ["P02-C01", "P02", "2026-11-09", "accepté", 0],
        [C_ABSENT, "P02", "2026-10-28", "abandonné", 0],
        ["P03-C01", "P03", "2026-11-01", "ouvert", 0],
    ]


def contrats_v2() -> list[list]:
    """C_ABSENT disparu ; quatre statuts mis à jour ; un « introuvable », un « autre »."""
    statuts = {"harness-C02": ("accepté", 1), "P01-C01": ("accepté", 0),
               "P02-C01": ("accepté", 1), "P03-C01": ("accepté", 0)}
    garde = [[c, p, o, *statuts.get(c, (s, m))] for c, p, o, s, m in contrats_v1() if c != C_ABSENT]
    return garde + [["P04-C01", "P04", "2026-11-12", "introuvable", None],
                    ["P04-C02", "P04", "2026-11-13", "autre", 0],
                    ["P05-C01", "P05", "2026-11-12", "accepté", 0]]


# clos et successeur (schéma 4). P04-C01 est introuvable : son projet a été renommé, le même
# fichier vit sous P05-C01. defauts_echappes : suivi sur harness-C01 seulement (0 consigné) ;
# vide ailleurs = non suivi, pas « zéro défaut ».
CLOS = {"harness-C01": "2026-10-24", "harness-C02": "2026-11-17", "P01-C01": "2026-11-05",
        "P01-C02": "2026-10-25", "P02-C01": "2026-11-10", C_ABSENT: "2026-10-30",
        "P03-C01": "2026-11-21", "P05-C01": "2026-11-17"}


def contrats_v4(contrats: list[list]) -> list[list]:
    """Ajoute clos (vide si ouvert, introuvable ou autre), successeur et defauts_echappes."""
    return [[c, projet, ouvert, statut, modifs,
             CLOS.get(c) if statut in ("accepté", "refusé", "abandonné") else None,
             "P05-C01" if statut == "introuvable" else None,
             0 if c == "harness-C01" else None] for c, projet, ouvert, statut, modifs in contrats]


def evenements(barrieres: list[list]) -> list[list]:
    """Ajoute `evenement` à chaque barrière, comme l'exporteur : 12 caractères du SHA-256 du
    jour, du hook, de la session et du rang parmi les lignes identiques (l'horodatage exact de
    l'exporteur est ici le jour, qui suffit à un jeu synthétique). Deux barrières identiques le
    même jour reçoivent donc deux identifiants, et une barrière garde le sien d'un état à
    l'autre : c'est ce qui en fait une clé d'ingestion."""
    vus: dict[tuple, int] = {}
    sortie = []
    for jour, hook, decision, outil, agent, projet, session, categorie in barrieres:
        cle = (jour, hook, decision, outil, agent, projet, session)
        rang = vus[cle] = vus.get(cle, -1) + 1
        empreinte = hashlib.sha256(f"{jour}|{hook}|{session}|{rang}".encode("utf-8")).hexdigest()[:12]
        sortie.append([jour, hook, decision, outil, agent, projet, session, empreinte, categorie])
    return sortie


# Barrière de la v1 absente de la v2 (cas b du jalon 3) et session en cours au moment de l'export
# v2, absente de sessions.csv (barrière de session absente).
B_ABSENTE = ["2026-10-21", "check-python", "signale", "Bash", "verif-donnees", "P01", sid(2), "syntaxe python"]
S_EN_COURS = sid(99)


def barrieres_v1() -> list[list]:
    """Barrières au format public : jour, hook, decision, outil, agent, projet, session,
    evenement, categorie."""
    return evenements([
        ["2026-10-17", "protect-files", "bloque", "Edit", None, "harness", sid(1), "fichier de données protégé"],
        B_ABSENTE,
        ["2026-10-24", "protect-secrets", "bloque", "Write", None, "harness", sid(3), "token ou clé d'API"],
        ["2026-10-24", "protect-secrets", "bloque", "Write", None, "harness", sid(3), "token ou clé d'API"],
        ["2026-11-05", "confirmer-push", "demande", "Bash", None, "P01", S_MODIFIEE, "push"],
    ])


def barrieres_v2() -> list[list]:
    """Journal de la v1 moins B_ABSENTE (défaut amont : le journal ne fait que s'allonger), plus
    quatre : une sans session ni projet connu et de catégorie « autre », une d'une session en
    cours (absente de sessions.csv)."""
    return [b for b in barrieres_v1() if b[:7] != B_ABSENTE[:7]] + evenements([
        ["2026-11-13", "protect-secrets", "bloque", "Read", None, "?", None, "autre"],
        ["2026-11-17", "check-python", "signale", "Bash", None, "harness", sid(10), "syntaxe python"],
        ["2026-11-20", "protect-files", "bloque", "Edit", "documentaliste", "P01", sid(11), "fichier de données protégé"],
        ["2026-11-21", "confirmer-push", "demande", "Bash", None, "P04", S_EN_COURS, "push"],
    ])


# Hooks : hook, decisions, journalise_depuis, actif. protect-transcripts passe d'actif à inactif
# (cas d du jalon 3) ; barriere-suppression, actif, ne se déclenche jamais (hook à zéro) ;
# H_ABSENT disparaît de la v2 (conservé et signalé). confirmer-push n'est journalisé qu'à partir
# du 2026-11-01 : ses sessions exposées ne comptent pas octobre.
H_ABSENT = "ancien-hook"


def hooks_v1() -> list[list]:
    """Inventaire des hooks instrumentés de l'état v1."""
    return [
        ["check-python", "signale", "2026-10-17", "oui"],
        ["confirmer-push", "demande", "2026-11-01", "oui"],
        ["protect-files", "bloque", "2026-10-17", "oui"],
        ["protect-secrets", "bloque", "2026-10-17", "oui"],
        ["protect-transcripts", "bloque", "2026-11-01", "oui"],
        [H_ABSENT, "signale", "2026-10-17", "oui"],
    ]


def hooks_v2() -> list[list]:
    """v1 sans H_ABSENT, protect-transcripts désactivé, barriere-suppression ajouté."""
    garde = [[h, d, j, "non" if h == "protect-transcripts" else a] for h, d, j, a in hooks_v1() if h != H_ABSENT]
    return garde + [["barriere-suppression", "demande", "2026-11-15", "oui"]]


# Réponse de l'auteur à une décision « demande » (schéma 4), par session ; vide pour une autre
# décision. S_EN_COURS : appel introuvable, donc « inconnue ».
REPONSES = {S_MODIFIEE: "acceptée", S_EN_COURS: "inconnue"}

# Changements du harness : changement, jour, objet, identifiant, nature, decision. CH_ABSENT
# disparaît de la v2 (conservé et signalé) ; un identifiant vide (nom de projet réel, retiré).
CH_ABSENT = "c000000000a1"


def changements_v1() -> list[list]:
    """Changements du harness connus à l'état v1."""
    return [
        [CH_ABSENT, "2026-10-20", "hook", "ancien-hook", "ajout", None],
        ["c000000000a2", "2026-11-01", "hook", "confirmer-push", "ajout", "D5"],
        ["c000000000a3", "2026-11-07", "skill", "contrat-jalon", "modification", "D8|D9"],
    ]


def changements_v2() -> list[list]:
    """v1 sans CH_ABSENT, plus un ajout et un retrait à l'identifiant vide."""
    garde = [c for c in changements_v1() if c[0] != CH_ABSENT]
    return garde + [["c000000000a4", "2026-11-15", "hook", "barriere-suppression", "ajout", "D12"],
                    ["c000000000a5", "2026-11-18", "gabarit", None, "retrait", None]]


def connaissances_v1() -> list[list]:
    """Pages créées dans la base de connaissances : jour, type, notes."""
    return [["2026-11-02", "lecon", 3], ["2026-11-02", "outil", 2], ["2026-11-06", "lecon", 1]]


def connaissances_v2() -> list[list]:
    """Même historique recalculé : le compte des leçons du 2 novembre passe de 3 à 4, la ligne du
    6 novembre disparaît, deux nouvelles arrivent, dont une sans type dit."""
    return [["2026-11-02", "lecon", 4], ["2026-11-02", "outil", 2], ["2026-11-12", "notion", 5],
            ["2026-11-20", None, 1]]


def tables(sessions: list[dict], barrieres: list[list], contrats: list[list], hooks: list[list],
           changements: list[list], connaissances: list[list]) -> dict[str, list[list]]:
    """Aplatit les sessions en douze tables, avec le tri de l'exporteur (valeurs en texte).

    Rang du passage calculé comme dans exporter.py : tri par (contrat, horodatage exact, session)
    des passages qui nomment un contrat, puis rang 1, 2… dans chaque contrat ; un passage sans
    contrat n'a pas de rang."""
    passages = sorted((e["contrat"], e["debut"], s["session"])
                      for s in sessions for e in s["evaluations"] if e["contrat"])
    rang: dict[tuple, int] = {}
    for i, cle in enumerate(passages):
        rang[cle] = 1 if i == 0 or passages[i - 1][0] != cle[0] else rang[passages[i - 1]] + 1
    t: dict[str, list[list]] = {k: [] for k in ENTETES}
    for s in sessions:
        i = s["session"]
        t["sessions"].append([i, s["projet"], s["jour"], s["duree_min"], s["prompts"],
                              s["appels_api"], s["jetons_bruts"], s["cout_principal"],
                              s["cout_sous_agents"], *jetons(s["jetons_bruts"]),
                              # actif : aux deux tiers du temps écoulé ; inconnu si la durée l'est
                              None if s["duree_min"] is None else s["duree_min"] * 2 // 3,
                              s["nature"]])
        t["sous_agents"] += [[i, typ, v["n"], v["cout"], v["appels_api"], v["jetons_bruts"],
                              *([None] * 4 if (i, typ) == S_JETONS_VIDES else jetons(v["jetons_bruts"]))]
                             for typ, v in s["sous_agents"].items()]
        t["modeles"] += modeles_chiffres(s)
        t["outils"] += [[i, nom, n] for nom, n in s["outils"].items()]
        t["skills"] += [[i, nom, n] for nom, n in s["skills"].items()]
        t["verdicts"] += [[i, v, n] for v, n in s["verdicts"].items()]
        t["evaluations"] += [[i, e["contrat"], rang.get((e["contrat"], e["debut"], i)), e["verdict"],
                              e["cout"], e["debut"][:10]] for e in s["evaluations"]]
    t["barrieres"] = [[*b, REPONSES.get(b[6], "inconnue") if b[2] == "demande" else None] for b in barrieres]
    t["contrats"] = contrats_v4(contrats)
    t["changements"] = [list(c) for c in changements]
    t["connaissances"] = [list(c) for c in connaissances]
    t["hooks"] = [list(h) for h in hooks]
    for lignes in t.values():
        lignes.sort(key=lambda l: [str(x) for x in l])
    return t


def en_csv(entete: list[str], lignes: list[list]) -> str:
    """CSV comme l'exporteur : virgule, fin de ligne LF, valeur absente = champ vide."""
    flux = io.StringIO()
    ecrivain = csv.writer(flux, lineterminator="\n")
    ecrivain.writerow(entete)
    ecrivain.writerows(["" if x is None else x for x in l] for l in lignes)
    return flux.getvalue()


def ecrire(dossier: Path, sessions: list[dict], barrieres: list[list], contrats: list[list],
           hooks: list[list], changements: list[list], connaissances: list[list],
           genere_le: str) -> None:
    """Écrit les douze CSV et export.json d'une version dans dossier, dans l'ordre des clés de
    l'exporteur (version 4)."""
    dossier.mkdir(parents=True, exist_ok=True)
    t = tables(sessions, barrieres, contrats, hooks, changements, connaissances)
    for nom, lignes in t.items():
        (dossier / f"{nom}.csv").write_text(en_csv(ENTETES[nom], lignes), encoding="utf-8", newline="\n")
    jours = sorted(s["jour"] for s in sessions)
    meta = {"version_schema": 4, "variante": "public", "granularite_temps": "jour UTC",
            "genere_le": genere_le, "sessions": len(sessions), "barrieres": len(barrieres),
            "hooks": len(hooks), "barrieres_depuis": min(h[2] for h in hooks),
            "evaluations": len(t["evaluations"]), "contrats": len(t["contrats"]),
            "periode": [jours[0], jours[-1]], "j3_accepte": None, "plafond_boucle_pct": 2.0,
            "changements": len(changements), "notes": sum(n for *_, n in connaissances),
            "actif_ecart_max_min": 10}
    (dossier / "export.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")


def main() -> None:
    """Réécrit les deux versions : v1 au 2026-11-10, v2 au 2026-11-20."""
    if isinstance(sys.stdout, io.TextIOWrapper):  # console Windows en cp1252 : accents illisibles sinon
        sys.stdout.reconfigure(encoding="utf-8")
    ecrire(SORTIE / "v1", sessions_v1(), barrieres_v1(), contrats_v1(), hooks_v1(),
           changements_v1(), connaissances_v1(), "2026-11-10")
    ecrire(SORTIE / "v2", sessions_v2(), barrieres_v2(), contrats_v2(), hooks_v2(),
           changements_v2(), connaissances_v2(), "2026-11-21")
    print(f"Jeu synthétique écrit dans {SORTIE.relative_to(RACINE)} (v1, v2).")


if __name__ == "__main__":
    main()
