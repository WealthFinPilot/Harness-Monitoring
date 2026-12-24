"""Génère les jeux synthétiques de donnees/synthetique/, au format exact de la variante publique
d'exporter.py, version 5.

Trois jeux :
  - `v1` et `v2` : deux états successifs du journal, pour l'ingestion (session reprise, session
    disparue, contrat disparu, barrière disparue…) ;
  - `cas` : un seul état dont les montants sont choisis pour se calculer à la main, qui porte les
    cas connus des calculs du rapport (valeurs en dur dans tests/test_cas.py).

Pourquoi un générateur plutôt que des CSV écrits à la main : les jeux restent cohérents entre eux,
et le format (tri, valeur absente, fin de ligne) est produit à un seul endroit.

Les revues (`revues.csv`) tiennent ici le rôle du harness : une écriture naïve des mesures de sa
page, depuis les définitions, pour que le jeu soit cohérent avec lui-même. Les valeurs que le
harness calcule avec de la statistique (intervalles, annonce de changement, décisions) sont des
valeurs plantées : le projet les lit, il ne les recalcule pas. La justesse des calculs se prouve
par les valeurs écrites en dur dans les tests, pas par l'accord avec ce fichier.

Montants en dollars à 6 décimales ; `part` en quotient publié entier.

Usage : .venv/Scripts/python -m pipeline.synthetique   (réécrit donnees/synthetique/)
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
from pathlib import Path
from statistics import median

RACINE = Path(__file__).resolve().parents[1]
SORTIE = RACINE / "donnees" / "synthetique"

# En-têtes de la variante publique, dans l'ordre d'ENTETES_PUBLIC d'exporter.py.
JETONS = ["jetons_entree", "jetons_cache_ecrit", "jetons_cache_relu", "jetons_sortie"]
ENTETES = {
    "sessions": ["session", "projet", "jour", "duree_min", "prompts", "appels_api", "jetons_bruts",
                 *JETONS, "actif_min", "nature", "usd_principal", "usd_sous_agents", "usd_interne",
                 "interventions", "appels_conduite", "contexte_somme", "prefixe"],
    "sous_agents": ["session", "type", "lancements", "appels_api", "jetons_bruts", *JETONS, "usd",
                    "relances"],
    "modeles": ["session", "role", "modele", "appels", "jetons_bruts", "usd"],
    "outils": ["session", "outil", "appels"],
    "skills": ["session", "skill", "appels"],
    "verdicts": ["session", "verdict", "nombre"],
    "barrieres": ["jour", "hook", "decision", "outil", "agent", "projet", "session", "evenement",
                  "categorie", "reponse"],
    "evaluations": ["session", "contrat", "passage", "verdict", "jour"],
    "contrats": ["contrat", "projet", "ouvert", "statut", "modifications", "clos", "successeur",
                 "defauts_echappes", "criteres"],
    "efforts": ["session", "effort", "usd"],
    "sessions_contrats": ["session", "contrat", "part"],
    "revues": ["mois", "partiel", "mesure", "valeur", "bas", "haut", "effectif", "changement"],
    "decisions": ["mois", "rang", "regle", "action", "preuve", "effet", "controle"],
    "hooks": ["hook", "decisions", "journalise_depuis", "actif"],
    "changements": ["changement", "jour", "objet", "identifiant", "nature", "decision"],
    "connaissances": ["jour", "type", "notes"],
}

# Seuils des règles, tels que les publie le harness : le projet les lit dans export.json.
SEUILS = {"materialite": 0.02, "plafond_outillage": 0.2, "jalons_premier_passage": 20,
          "reussites_minimum": 10, "demandes_sans_refus": 60, "decisions_max": 3,
          "jalons_indice_minimum": 5}
OUTILLAGE = ("harness", "wiki")
OPUS, SONNET, HAIKU = "claude-opus-4-7", "claude-sonnet-4-6", "claude-haiku-4-5"


def sid(n: int) -> str:
    """Identifiant de session au format de l'exporteur : 12 premiers caractères d'un SHA-256."""
    return hashlib.sha256(f"synthetique-{n:02d}".encode("utf-8")).hexdigest()[:12]


S_MODIFIEE, S_ABSENTE = sid(6), sid(5)
S_DECALEE, S_ANTERIEURE = sid(8), sid(12)
S_EN_COURS = sid(99)
C_ABSENT = "P02-C02"
S_JETONS_VIDES = (sid(8), "Explore")  # session et type : transcript du sous-agent non lu


def r6(x: float) -> float:
    return round(x, 6)


def session(n: int, projet: str, jour: str, principal: float, sous_agents=(), interne: float = 0.0,
            duree: int | None = 30, prompts: int = 2, appels: int = 10, jetons: int = 1_000_000,
            conduite: tuple[int, int, int | None] = (10, 100_000, 30_000), liens: dict | None = None,
            efforts: dict | None = None, modeles: dict | None = None, outils: dict | None = None,
            skills: dict | None = None, verdicts: dict | None = None, evaluations=(),
            interventions: int | None = None) -> dict:
    """Une session. sous_agents : (type, lancements, usd, appels, jetons, relances).
    conduite : (appels mesurés, contexte moyen, préfixe). liens : {contrat: part}. evaluations :
    (contrat, verdict, heure « HH:MM ») ; l'heure ne sert qu'au rang du passage."""
    sa = {t: {"n": k, "usd": u, "appels_api": a, "jetons_bruts": j, "relances": r}
          for t, k, u, a, j, r in sous_agents}
    appels_c, contexte_moyen, prefixe = conduite
    return {"session": sid(n), "projet": projet, "jour": jour, "duree_min": duree, "prompts": prompts,
            "appels_api": appels, "jetons_bruts": jetons, "usd_principal": r6(principal),
            "usd_sous_agents": r6(sum(v["usd"] for v in sa.values())), "usd_interne": r6(interne),
            "interventions": prompts if interventions is None else interventions,
            "appels_conduite": appels_c, "contexte_somme": appels_c * contexte_moyen,
            "prefixe": prefixe if appels_c else None, "sous_agents": sa,
            # Sans détail donné : un modèle pour le fil principal, un pour les sous-agents.
            "modeles": modeles if modeles is not None else
                       {("principal", OPUS): appels, **({("sous-agent", SONNET): sum(v["appels_api"] for v in sa.values())}
                                                        if sa else {})},
            "outils": outils or {}, "skills": skills or {}, "verdicts": verdicts or {},
            "liens": liens or {}, "efforts": efforts if efforts is not None else {"high": principal},
            "nature": None if projet != "harness" else "entretien",
            "evaluations": [{"contrat": c, "verdict": v, "debut": f"{jour}T{h}"} for c, v, h in evaluations]}


def usd(s: dict) -> float:
    return s["usd_principal"] + s["usd_sous_agents"] + s["usd_interne"]


def contrat(nom: str, projet: str, ouvert: str, statut: str, clos: str | None = None,
            criteres: int | None = 4, successeur: str | None = None, defauts: int | None = None,
            modifications: int | None = 0) -> dict:
    return {"contrat": nom, "projet": projet, "ouvert": ouvert, "statut": statut,
            "modifications": modifications, "clos": clos, "successeur": successeur,
            "defauts": defauts, "criteres": criteres}


def page(nom: str, projet: str, ouvert: str, clos: str) -> dict:
    """Page V3 du site : jalon accepté sans critère, sans passage et sans suivi de défauts."""
    return contrat(nom, projet, ouvert, "accepté", clos, criteres=None, modifications=None)


# ── Revues (le rôle du harness) ─────────────────────────────────────────────────────────────────
def mois_precedent(mois: str) -> str:
    a, m = int(mois[:4]), int(mois[5:7])
    return f"{a - 1}-12" if m == 1 else f"{a}-{m - 1:02d}"


def revues(sessions: list[dict], contrats: list[dict], genere_le: str, decisions_totales: dict[str, int],
           annonces: dict[str, set[str]]) -> list[list]:
    """Les lignes de revues.csv, mois par mois. decisions_totales : nombre de décisions des mois
    publiés ; annonces : mesures dont le changement est « annoncé » (plantées)."""
    par_nom = {c["contrat"]: c for c in contrats}
    courant = genere_le[:7]
    debut = min(s["jour"] for s in sessions)
    cout: dict[str, float] = {}
    gestes: dict[str, float] = {}
    for s in sessions:
        for nom, part in s["liens"].items():
            cout[nom] = cout.get(nom, 0) + usd(s) * part
            gestes[nom] = gestes.get(nom, 0) + s["interventions"] * part
    pages = {c["contrat"] for c in contrats
             if c["statut"] == "accepté" and c["criteres"] is None and c["modifications"] is None}

    def par_critere(mois: str | None = None, avant: str | None = None) -> list[float]:
        return [cout[n] / c["criteres"] for n, c in sorted(par_nom.items())
                if c["statut"] == "accepté" and c["criteres"] and cout.get(n) and c["ouvert"] >= debut
                and c["clos"] and (mois is None or c["clos"][:7] == mois)
                and (avant is None or c["clos"][:7] < avant)]

    premiers: dict[str, tuple[str, bool]] = {}
    for s in sessions:
        for e in s["evaluations"]:
            if e["contrat"] and e["verdict"]:
                c = par_nom.get(e["contrat"])
                jalon = (c or {}).get("successeur") or e["contrat"]
                candidat = (e["debut"], e["verdict"] == "ACCEPTÉ")
                premiers[jalon] = min(premiers.get(jalon, candidat), candidat)

    def conduite(mois: str) -> dict[str, float | None]:
        ici = [s for s in sessions if s["jour"][:7] == mois]
        total = sum(map(usd, ici))
        principal = sum(s["usd_principal"] for s in ici)
        appels = sum(s["appels_conduite"] for s in ici)
        actives = sum(1 for s in ici if s["appels_conduite"])

        def q(a: float, b: float) -> float | None:
            return a / b if b else None

        return {"prefixe": q(sum(s["prefixe"] or 0 for s in ici), actives),
                "contexte": q(sum(s["contexte_somme"] for s in ici), appels),
                "cout_appel": q(principal, appels),
                "effort_fort": q(sum(v for s in ici for e, v in s["efforts"].items()
                                     if e in ("xhigh", "max")), principal),
                "hors_jalon": q(sum(usd(s) for s in ici if not s["liens"]), total),
                "outillage": q(sum(usd(s) for s in ici if s["projet"] in OUTILLAGE), total)}

    lignes = []
    tous = sorted({s["jour"][:7] for s in sessions})
    for mois in tous:
        partiel = "oui" if mois >= courant else "non"
        ici = [s for s in sessions if s["jour"][:7] == mois]
        compare = mois_precedent(mois) in tous
        annonce = annonces.get(mois, set())
        v: dict[str, tuple] = {}  # mesure -> (valeur, bas, haut, effectif, changement)
        v["total"] = (sum(map(usd, ici)), None, None, len(ici), None)
        x, avant = par_critere(mois), par_critere(avant=mois)
        med = median(x) if len(x) >= SEUILS["jalons_indice_minimum"] else None
        v["indice"] = (med, med and med * 0.75, med and med * 1.25, len(x),
                       ("oui" if "indice" in annonce else "non") if compare else None)
        v["indice_avant"] = (median(avant) if avant else None, None, None, len(avant), None)
        fin = f"{mois}-31T99"
        derniers = [ok for quand, ok in sorted(premiers.values()) if quand <= fin][-SEUILS["jalons_premier_passage"]:]
        p = sum(derniers) / len(derniers) if derniers else None
        v["premier_passage"] = (p, None if p is None else max(0.0, p - 0.2), None if p is None else min(1.0, p + 0.2),
                                len(derniers), None)
        clos = [n for n, c in par_nom.items()
                if c["statut"] == "accepté" and (c["clos"] or "")[:7] == mois and n not in pages]
        v["defauts_echappes"] = (sum(par_nom[n]["defauts"] or 0 for n in clos), None, None, len(clos), None)
        par_jalon = [gestes[n] for n in clos if n in gestes]
        v["interventions"] = (median(par_jalon) if par_jalon else None, None, None, len(par_jalon), None)
        for nom, valeur in conduite(mois).items():
            v[nom] = (valeur, None, None, len(ici), ("oui" if nom in annonce else "non") if compare else None)
        publie = mois in (courant, mois_precedent(courant))
        attente = max(0, decisions_totales.get(mois, 0) - SEUILS["decisions_max"]) if publie else None
        v["decisions_en_attente"] = (attente, None, None, None, None)
        lignes += [[mois, partiel, nom, *(None if y is None else r6(y) for y in (val, bas, haut)), eff, chg]
                   for nom, (val, bas, haut, eff, chg) in v.items()]
    return lignes


def decisions(mois: str, propositions: list[tuple[str, str, str, str]]) -> list[list]:
    """Au plus `decisions_max` lignes : (règle, action, preuve, effet), contrôle deux mois après."""
    a, m = int(mois[:4]), int(mois[5:7]) + 2
    controle = f"{a + (m - 1) // 12}-{(m - 1) % 12 + 1:02d}-10"
    return [[mois, i, *p, controle] for i, p in enumerate(propositions[:SEUILS["decisions_max"]], 1)]


# ── Jeux v1 et v2 (ingestion) ───────────────────────────────────────────────────────────────────
def _s(n, projet, jour, duree, prompts, appels, jetons, principal, sous_agents=(), modeles=None,
       outils=None, skills=None, verdicts=None, evaluations=(), liens=None, conduite=(10, 150_000, 40_000)):
    """Session des jeux v1 et v2 : les contrats évalués par la session lui sont rattachés."""
    if liens is None:
        evalues = sorted({c for c, *_ in evaluations if c})
        liens = {c: 1 / len(evalues) for c in evalues}
    return session(n, projet, jour, principal, sous_agents, interne=principal / 100 if n % 3 == 0 else 0.0,
                   duree=duree, prompts=prompts, appels=appels, jetons=jetons, conduite=conduite,
                   liens=liens, modeles=modeles, outils=outils, skills=skills, verdicts=verdicts,
                   evaluations=evaluations,
                   efforts={"high": principal * 0.8, "xhigh": principal * 0.2} if n % 2 else None)


def _sa(type_, n, u, appels, jetons, relances=0):
    return (type_, n, u, appels, jetons, relances)


def sessions_v1() -> list[dict]:
    """Huit sessions du 2026-10-17 au 2026-11-10, cinq projets dont « harness »."""
    return [
        _s(1, "harness", "2026-10-17", 95, 14, 210, 18_500_000, 20.6,
           [_sa("Explore", 2, 3.05, 38, 1_900_000), _sa("documentaliste", 1, 1.9, 22, 1_250_000),
            _sa("evaluateur-jalon", 1, 0.48, 6, 300_000)],
           {("principal", OPUS): 150, ("sous-agent", SONNET): 40, ("sous-agent", HAIKU): 20},
           {"Bash": 30, "Read": 45, "Edit": 12, "mcp__context7": 4}, {"contrat-jalon": 1},
           evaluations=[(None, None, "16:00")]),
        _s(2, "P01", "2026-10-21", 60, 9, 115, 9_800_000, 11.55, [_sa("verif-donnees", 1, 2.25, 25, 1_400_000)],
           {("principal", OPUS): 90, ("sous-agent", SONNET): 25}, {"Bash": 18, "Read": 22, "Write": 3}),
        _s(3, "harness", "2026-10-24", 130, 20, 280, 26_000_000, 29.0,
           [_sa("evaluateur-jalon", 2, 5.1, 60, 3_300_000), _sa("Explore", 1, 1.5, 18, 950_000)],
           {("principal", OPUS): 200, ("sous-agent", OPUS): 60, ("sous-agent", HAIKU): 18},
           {"Bash": 40, "Read": 60, "Edit": 25, "Write": 4}, {"contrat-jalon": 2}, {"REFUSÉ": 1, "ACCEPTÉ": 1},
           [("harness-C01", "REFUSÉ", "10:00"), ("harness-C01", "ACCEPTÉ", "15:30")]),
        _s(4, "P02", "2026-10-29", 40, 6, 70, 5_200_000, 5.75, (), {("principal", SONNET): 70},
           {"Read": 15, "Edit": 6}),
        _s(5, "P03", "2026-11-02", 25, 3, 31, 1_900_000, 2.1, [_sa("evaluateur-jalon", 1, 0.75, 9, 480_000)],
           {("principal", HAIKU): 30, ("principal", "<synthetic>"): 1, ("sous-agent", OPUS): 9}, {"Read": 5}, {},
           {"REFUSÉ": 1}, [("P03-C01", "REFUSÉ", "11:00")]),
        _s(6, "P01", "2026-11-05", 75, 11, 125, 12_000_000, 14.5,
           [_sa("documentaliste", 1, 1.4, 15, 900_000), _sa("evaluateur-jalon", 1, 1.55, 18, 990_000)],
           {("principal", OPUS): 110, ("sous-agent", SONNET): 15}, {"Bash": 20, "Read": 30, "mcp__context7": 2},
           {}, {"REFUSÉ": 1}, [("P01-C01", "REFUSÉ", "14:00")]),
        _s(7, "harness", "2026-11-08", None, 0, 27, 1_600_000, 0.175, [_sa("evaluateur-jalon", 1, 2.05, 25, 1_300_000)],
           {("principal", HAIKU): 2, ("sous-agent", OPUS): 25}, {"Read": 12}, {}, {"CONTRAT INSUFFISANT": 1},
           [("harness-C02", "CONTRAT INSUFFISANT", "09:00")], conduite=(0, 0, None)),
        _s(8, "P02", "2026-11-10", 50, 7, 92, 7_100_000, 8.0,
           [_sa("Explore", 1, 1.1, 12, 700_000), _sa("evaluateur-jalon", 1, 1.3, 15, 820_000)],
           {("principal", SONNET): 80, ("sous-agent", HAIKU): 12}, {"Bash": 10, "Read": 25}, {}, {"ACCEPTÉ": 1},
           [("P02-C01", "ACCEPTÉ", "10:00")]),
    ]


def sessions_v2() -> list[dict]:
    """v1 sans S_ABSENTE, S_MODIFIEE reprise (session poursuivie après la v1), cinq nouvelles dont
    S_ANTERIEURE, datée d'avant S_DECALEE mais journalisée après la v1 (restée ouverte)."""
    garde = [s for s in sessions_v1() if s["session"] not in (S_ABSENTE, S_MODIFIEE)]
    modifiee = _s(6, "P01", "2026-11-05", 140, 19, 230, 21_000_000, 25.5,
                  [_sa("documentaliste", 2, 2.8, 30, 1_800_000), _sa("evaluateur-jalon", 2, 3.50125, 40, 2_200_000, 1),
                   _sa("Explore", 1, 0.75, 10, 480_000)],
                  {("principal", OPUS): 190, ("sous-agent", SONNET): 30, ("sous-agent", OPUS): 40},
                  {"Bash": 35, "Read": 50, "Edit": 14, "mcp__context7": 3}, {"contrat-jalon": 1},
                  {"REFUSÉ": 1, "ACCEPTÉ": 1},
                  [("P01-C01", "REFUSÉ", "14:00"), ("P01-C01", "ACCEPTÉ", "19:00")])
    nouvelles = [
        _s(9, "P04", "2026-11-13", 20, 4, 40, 2_400_000, 1.9, (), {("principal", SONNET): 40}, {"Read": 8}),
        _s(10, "harness", "2026-11-17", 110, 16, 245, 21_500_000, 23.5,
           [_sa("verif-donnees", 1, 2.6, 28, 1_600_000), _sa("Explore", 3, 4.5, 55, 2_800_000),
            _sa("evaluateur-jalon", 2, 3.0, 34, 1_900_000)],
           {("principal", OPUS): 170, ("sous-agent", SONNET): 45, ("sous-agent", HAIKU): 30},
           {"Bash": 38, "Read": 52, "Edit": 20}, {}, {"REFUSÉ": 1, "ACCEPTÉ": 1},
           [("harness-C02", "REFUSÉ", "10:00"), ("P04-C01", "ACCEPTÉ", "16:00")],
           liens={"harness-C02": 0.6, "P05-C01": 0.4}),
        _s(11, "P01", "2026-11-20", 65, 10, 120, 9_900_000, 10.25,
           [_sa("documentaliste", 1, 1.5, 20, 950_000), _sa("bibliothecaire", 2, 0.3, 6, 210_000)],
           {("principal", OPUS): 100, ("sous-agent", SONNET): 26}, {"Bash": 15, "Read": 28}),
        _s(12, "P02", "2026-11-09", 35, 5, 60, 4_000_000, 4.5, [_sa("evaluateur-jalon", 1, 1.2, 14, 760_000)],
           {("principal", SONNET): 46, ("sous-agent", OPUS): 14}, {"Read": 10}, {}, {"REFUSÉ": 1},
           [("P02-C01", "REFUSÉ", "18:00")]),
        _s(13, "P03", "2026-11-21", 30, 4, 38, 2_300_000, 2.55, [_sa("evaluateur-jalon", 1, 0.85, 10, 540_000)],
           {("principal", HAIKU): 28, ("sous-agent", OPUS): 10}, {"Read": 7}, {}, {"ACCEPTÉ": 1},
           [("P03-C01", "ACCEPTÉ", "11:00")]),
    ]
    return garde + [modifiee] + nouvelles


def contrats_v1() -> list[dict]:
    return [
        contrat("harness-C01", "harness", "2026-10-22", "accepté", "2026-10-24", defauts=0, modifications=1),
        contrat("harness-C02", "harness", "2026-11-07", "ouvert"),
        contrat("P01-C01", "P01", "2026-11-04", "ouvert", criteres=3),
        contrat("P01-C02", "P01", "2026-10-20", "accepté", "2026-10-25", modifications=2),
        contrat("P02-C01", "P02", "2026-11-09", "accepté", "2026-11-10", criteres=2),
        contrat(C_ABSENT, "P02", "2026-10-28", "abandonné", "2026-10-30"),
        contrat("P03-C01", "P03", "2026-11-01", "ouvert", criteres=5),
    ]


def contrats_v2() -> list[dict]:
    """C_ABSENT disparu ; quatre statuts mis à jour ; un « introuvable » (repris par P05-C01),
    un « autre »."""
    clos = {"harness-C02": ("2026-11-17", 1), "P01-C01": ("2026-11-05", 0), "P02-C01": ("2026-11-10", 1),
            "P03-C01": ("2026-11-21", 0)}
    garde = [dict(c, statut="accepté", clos=clos[c["contrat"]][0], modifications=clos[c["contrat"]][1])
             if c["contrat"] in clos else dict(c) for c in contrats_v1() if c["contrat"] != C_ABSENT]
    return garde + [
        contrat("P04-C01", "P04", "2026-11-12", "introuvable", criteres=None, successeur="P05-C01",
                modifications=None),
        contrat("P04-C02", "P04", "2026-11-13", "autre"),
        contrat("P05-C01", "P05", "2026-11-12", "accepté", "2026-11-17", criteres=3),
    ]


def evenements(barrieres: list[list]) -> list[list]:
    """Ajoute `evenement` à chaque barrière, comme l'exporteur : 12 caractères du SHA-256 du
    jour, du hook, de la session et du rang parmi les lignes identiques (l'horodatage exact de
    l'exporteur est ici le jour, qui suffit à un jeu synthétique). Deux barrières identiques le
    même jour reçoivent donc deux identifiants, et une barrière garde le sien d'un état à
    l'autre : c'est ce qui en fait une clé d'ingestion."""
    vus: dict[tuple, int] = {}
    sortie = []
    for jour, hook, decision, outil, agent, projet, ses, categorie in barrieres:
        cle = (jour, hook, decision, outil, agent, projet, ses)
        rang = vus[cle] = vus.get(cle, -1) + 1
        empreinte = hashlib.sha256(f"{jour}|{hook}|{ses}|{rang}".encode("utf-8")).hexdigest()[:12]
        sortie.append([jour, hook, decision, outil, agent, projet, ses, empreinte, categorie])
    return sortie


# Barrière de la v1 absente de la v2 ; session en cours au moment de l'export v2, absente de
# sessions.csv (barrière de session absente).
B_ABSENTE = ["2026-10-21", "check-python", "signale", "Bash", "verif-donnees", "P01", sid(2), "syntaxe python"]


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
    """Journal de la v1 moins B_ABSENTE, plus quatre : une sans session ni projet connu et de
    catégorie « autre », une d'une session en cours (absente de sessions.csv)."""
    return [b for b in barrieres_v1() if b[:7] != B_ABSENTE[:7]] + evenements([
        ["2026-11-13", "protect-secrets", "bloque", "Read", None, "?", None, "autre"],
        ["2026-11-17", "check-python", "signale", "Bash", None, "harness", sid(10), "syntaxe python"],
        ["2026-11-20", "protect-files", "bloque", "Edit", "documentaliste", "P01", sid(11), "fichier de données protégé"],
        ["2026-11-21", "confirmer-push", "demande", "Bash", None, "P04", S_EN_COURS, "push"],
    ])


# Hooks : hook, decisions, journalise_depuis, actif. protect-transcripts passe d'actif à inactif ;
# barriere-suppression, actif, ne se déclenche jamais ; H_ABSENT disparaît de la v2.
H_ABSENT = "ancien-hook"


def hooks_v1() -> list[list]:
    return [
        ["check-python", "signale", "2026-10-17", "oui"],
        ["confirmer-push", "demande", "2026-11-01", "oui"],
        ["protect-files", "bloque", "2026-10-17", "oui"],
        ["protect-secrets", "bloque", "2026-10-17", "oui"],
        ["protect-transcripts", "bloque", "2026-11-01", "oui"],
        [H_ABSENT, "signale", "2026-10-17", "oui"],
    ]


def hooks_v2() -> list[list]:
    garde = [[h, d, j, "non" if h == "protect-transcripts" else a] for h, d, j, a in hooks_v1() if h != H_ABSENT]
    return garde + [["barriere-suppression", "demande", "2026-11-15", "oui"]]


# Réponse de l'auteur à une décision « demande », par session ; vide pour une autre décision.
REPONSES = {S_MODIFIEE: "acceptée", S_EN_COURS: "inconnue"}

CH_ABSENT = "c000000000a1"


def changements_v1() -> list[list]:
    """Changements du harness connus à l'état v1 : changement, jour, objet, identifiant, nature,
    decision."""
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
    return [["2026-11-02", "lecon", 3], ["2026-11-02", "outil", 2], ["2026-11-06", "lecon", 1]]


def connaissances_v2() -> list[list]:
    """Même historique recalculé : le compte des leçons du 2 novembre passe de 3 à 4, la ligne du
    6 novembre disparaît, deux nouvelles arrivent, dont une sans type dit."""
    return [["2026-11-02", "lecon", 4], ["2026-11-02", "outil", 2], ["2026-11-12", "notion", 5],
            ["2026-11-20", None, 1]]


DECISIONS_V1 = [("R4", "Masquer à Claude un skill", "visible depuis 60 jours, aucun usage", "préfixe en baisse")]
DECISIONS_V2 = [("R5", "confirmer-push : journaliser au lieu de demander",
                 "aucun refus sur les 60 dernières demandes", "moins d'interventions par jalon")]


# ── Jeu « cas » : montants choisis pour se calculer à la main ───────────────────────────────────
def contrats_cas() -> list[dict]:
    """Deux jalons clos en octobre et deux en décembre (moins de cinq : indice vide), six en
    novembre dont un sans critère mais évalué ; un contrat d'octobre sans critère ni évaluateur mais
    rédigé (deux vrais contrats, pas des pages) ; un jalon ouvert ;
    un contrat d'outillage ; un projet renommé (P03 devenu P05) et son contrat repris ; deux pages."""
    return [
        contrat("harness-C01", "harness", "2026-10-20", "accepté", "2026-11-30", defauts=0),
        contrat("P01-C01", "P01", "2026-10-19", "accepté", "2026-10-28", criteres=2),
        contrat("P01-C02", "P01", "2026-11-02", "accepté", "2026-11-10", criteres=4, defauts=1),
        contrat("P01-C03", "P01", "2026-12-01", "ouvert", criteres=3),
        contrat("P01-C04", "P01", "2026-11-05", "accepté", "2026-11-20", criteres=None),
        contrat("P01-C05", "P01", "2026-10-20", "accepté", "2026-10-30", criteres=None),
        contrat("P02-C01", "P02", "2026-10-20", "accepté", "2026-10-29", criteres=5),
        contrat("P02-C02", "P02", "2026-11-04", "accepté", "2026-11-12", criteres=2),
        contrat("P02-C03", "P02", "2026-11-16", "accepté", "2026-11-19", criteres=3),
        contrat("P02-C04", "P02", "2026-11-24", "accepté", "2026-11-26", criteres=2),
        contrat("P02-C05", "P02", "2026-12-01", "accepté", "2026-12-08", criteres=4),
        page("P02-C06", "P02", "2026-12-10", "2026-12-15"),
        page("P02-C07", "P02", "2026-12-15", "2026-12-18"),
        contrat("P03-C01", "P03", "2026-11-03", "introuvable", criteres=None, successeur="P05-C01",
                modifications=None),
        contrat("P05-C01", "P05", "2026-11-03", "accepté", "2026-12-16", criteres=5),
    ]


def sessions_cas() -> list[dict]:
    """Vingt-trois sessions d'octobre à la semaine en cours. Le montant total d'une session est
    « principal + sous-agents » : les commentaires donnent le total et le rattachement."""
    nov = (10, 150_000, 40_000)   # conduite de novembre : 10 appels, 150 k de contexte, préfixe 40 k
    dec = (20, 200_000, 60_000)

    def a(c, v, h="10:00"):
        return (c, v, h)

    return [
        session(1, "P01", "2026-10-19", 10, liens={"P01-C01": 1}),                                  # 10
        session(2, "P02", "2026-10-21", 20, liens={"P02-C01": 1},                                   # 20
                evaluations=[a("P02-C01", "REFUSÉ", "09:00"), a("P02-C01", "ACCEPTÉ", "11:00")]),
        session(3, "harness", "2026-10-22", 5),                                                     # 5, outillage
        session(4, "P01", "2026-10-27", 6, liens={"P01-C01": 1},                                    # 6
                evaluations=[a("P01-C01", "ACCEPTÉ")]),
        session(5, "P02", "2026-10-28", 4, conduite=(0, 0, None), appels=0, modeles={}),            # 4, sans contrat
        session(6, "P01", "2026-11-02", 12, [("Explore", 1, 3, 5, 500_000, 0)], conduite=nov,       # 15
                liens={"P01-C02": 1}, evaluations=[a("P01-C02", "ACCEPTÉ")]),
        session(7, "P02", "2026-11-04", 8, conduite=nov, liens={"P02-C02": 1}),                     # 8
        session(8, "harness", "2026-11-05", 10, conduite=nov, interventions=4,                      # 10, partagée
                liens={"harness-C01": 0.5, "P01-C02": 0.5},
                evaluations=[a("harness-C01", "REFUSÉ", "09:00"), a("harness-C01", "REFUSÉ", "12:00")]),
        session(9, "P01", "2026-11-10", 9, conduite=nov, liens={"harness-C01": 1}),                 # 9, projet sous outillage
        session(10, "P03", "2026-11-11", 7, conduite=nov, liens={"P05-C01": 1},                     # 7, ancien nom
                evaluations=[a("P03-C01", "REFUSÉ")]),
        session(11, "P02", "2026-11-17", 18, conduite=nov, liens={"P02-C03": 1},                    # 18
                evaluations=[a("P02-C03", "ACCEPTÉ")]),
        session(12, "P01", "2026-11-19", 5, conduite=nov, liens={"P01-C04": 1},                     # 5
                evaluations=[a("P01-C04", "ACCEPTÉ")]),
        session(13, "wiki", "2026-11-20", 2, conduite=nov),                                         # 2, outillage
        session(14, "P02", "2026-11-25", 14, conduite=nov, liens={"P02-C04": 1},                    # 14
                evaluations=[a("P02-C04", "REFUSÉ", "09:00"), a("P02-C04", "ACCEPTÉ", "11:00")]),
        session(15, "harness", "2026-11-28", 18, [("evaluateur-jalon", 1, 2, 5, 400_000, 0)],       # 20, outillage
                conduite=nov, liens={"harness-C01": 1}),
        session(16, "P01", "2026-12-01", 30, conduite=dec, liens={"P01-C03": 1},                    # 30, jalon ouvert
                efforts={"high": 24, "max": 6}, skills={"contrat-jalon": 3}),
        session(17, "P02", "2026-12-02", 16, conduite=dec, liens={"P02-C05": 0.75, "P02-C04": 0.25},  # 16, partagée
                evaluations=[a("P02-C05", "ACCEPTÉ")]),
        session(18, "P05", "2026-12-09", 14, [("general-purpose", 2, 8, 20, 900_000, 1)],           # 22
                conduite=dec, liens={"P05-C01": 1}, efforts={"high": 10, "xhigh": 4},
                skills={"impeccable": 1}, evaluations=[a("P05-C01", "ACCEPTÉ")]),
        session(19, "P02", "2026-12-10", 12, conduite=dec, liens={"P02-C06": 1}),                   # 12, page
        session(20, "P02", "2026-12-15", 19, [("bibliothecaire", 1, 1, 3, 100_000, 0),              # 24, deux pages
                                              ("Explore", 1, 4, 8, 300_000, 0)],
                conduite=dec, liens={"P02-C06": 0.5, "P02-C07": 0.5},
                skills={"contrat-jalon": 1, "dataviz": 2}),
        session(21, "harness", "2026-12-16", 6, conduite=dec),                                      # 6, outillage
        session(22, "P02", "2026-12-17", 3, conduite=dec),                                          # 3, sans contrat
        session(23, "P01", "2026-12-22", 100, conduite=dec, liens={"P01-C03": 1}),                  # 100, semaine en cours
    ]


def barrieres_cas() -> list[list]:
    """Deux barrières qui demandent (une jamais refusée), une qui bloque, une jamais déclenchée."""
    lignes = []
    for jour, hook, decision, projet, n in [
            ("2026-11-27", "confirmer-push", "demande", "P01", 6), ("2026-12-01", "confirmer-push", "demande", "P02", 16),
            ("2026-12-02", "confirmer-push", "demande", "P02", 17), ("2026-12-09", "confirmer-push", "demande", "P05", 18),
            ("2026-12-15", "confirmer-push", "demande", "P02", 20),
            ("2026-12-01", "barriere-suppression", "demande", "P01", 16),
            ("2026-12-02", "barriere-suppression", "demande", "P01", 16),
            ("2026-12-03", "protect-secrets", "bloque", "P02", 17), ("2026-12-03", "protect-secrets", "bloque", "P02", 17)]:
        lignes.append([jour, hook, decision, "Bash", None, projet, sid(n), "push"])
    return evenements(lignes)


HOOKS_CAS = [["barriere-suppression", "demande", "2026-11-26", "oui"], ["check-python", "signale", "2026-11-26", "oui"],
             ["confirmer-push", "demande", "2026-11-26", "oui"], ["protect-secrets", "bloque", "2026-11-26", "oui"]]
# Réponses des demandes du jeu cas, dans l'ordre de barrieres_cas() : confirmer-push 3 acceptées,
# 1 refusée, 1 inconnue ; barriere-suppression 2 acceptées.
REPONSES_CAS = ["acceptée", "acceptée", "refusée", "acceptée", "inconnue", "acceptée", "acceptée"]
DECISIONS_CAS = [
    ("R5", "barriere-suppression : journaliser au lieu de demander", "aucun refus sur les 60 dernières demandes",
     "moins d'interventions par jalon"),
    ("R4", "Masquer à Claude 2 skill(s) (user-invocable-only)", "visibles depuis 60 jours, aucun usage", "préfixe en baisse"),
    ("R3", "Passer Explore de high à medium", "20 lancements, aucune relance", "coût par lancement en baisse"),
    ("R4", "Réviser la procédure du skill dataviz", "actif pendant 24 $", "part du coût en baisse"),
    ("Contexte", "Abaisser autoCompactWindow d'un cran", "contexte moyen en hausse", "retour au contexte précédent"),
]


# ── Écriture ────────────────────────────────────────────────────────────────────────────────────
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
    """Lignes de modeles.csv : le montant et les jetons de chaque rôle répartis sur ses modèles au
    prorata des appels, puis les appels internes, sans appels ni jetons connus."""
    lignes = []
    for role, montant, bruts in (("principal", s["usd_principal"], s["jetons_bruts"]),
                                 ("sous-agent", s["usd_sous_agents"],
                                  sum(v["jetons_bruts"] for v in s["sous_agents"].values()))):
        noms = {m: n for (r, m), n in s["modeles"].items() if r == role}
        if noms:
            usds, bruts_m = parts(montant, list(noms.values()), 6), parts(bruts, list(noms.values()), 0)
            lignes += [[s["session"], role, m, n, int(j), u] for (m, n), u, j in zip(noms.items(), usds, bruts_m)]
    if s["usd_interne"]:
        lignes.append([s["session"], "interne", HAIKU, None, None, s["usd_interne"]])
    return lignes


def tables(sessions: list[dict], barrieres: list[list], reponses: list[str] | None, contrats: list[dict],
           hooks: list[list], changements: list[list], connaissances: list[list], revue: list[list],
           lignes_decisions: list[list]) -> dict[str, list[list]]:
    """Aplatit les sessions en tables, avec le tri de l'exporteur (valeurs en texte).

    Rang du passage calculé comme dans exporter.py : tri par (contrat, horodatage, session) des
    passages qui nomment un contrat, puis rang 1, 2… dans chaque contrat."""
    passages = sorted((e["contrat"], e["debut"], s["session"])
                      for s in sessions for e in s["evaluations"] if e["contrat"])
    rang: dict[tuple, int] = {}
    for i, cle in enumerate(passages):
        rang[cle] = 1 if i == 0 or passages[i - 1][0] != cle[0] else rang[passages[i - 1]] + 1
    t: dict[str, list[list]] = {k: [] for k in ENTETES}
    for s in sessions:
        i = s["session"]
        t["sessions"].append([i, s["projet"], s["jour"], s["duree_min"], s["prompts"], s["appels_api"],
                              s["jetons_bruts"], *jetons(s["jetons_bruts"]),
                              # actif : aux deux tiers du temps écoulé ; inconnu si la durée l'est
                              None if s["duree_min"] is None else s["duree_min"] * 2 // 3, s["nature"],
                              s["usd_principal"], s["usd_sous_agents"], s["usd_interne"], s["interventions"],
                              s["appels_conduite"], s["contexte_somme"], s["prefixe"]])
        t["sous_agents"] += [[i, typ, v["n"], v["appels_api"], v["jetons_bruts"],
                              *([None] * 4 if (i, typ) == S_JETONS_VIDES else jetons(v["jetons_bruts"])),
                              r6(v["usd"]), v["relances"]] for typ, v in s["sous_agents"].items()]
        t["modeles"] += modeles_chiffres(s)
        t["outils"] += [[i, nom, n] for nom, n in s["outils"].items()]
        t["skills"] += [[i, nom, n] for nom, n in s["skills"].items()]
        t["verdicts"] += [[i, v, n] for v, n in s["verdicts"].items()]
        t["evaluations"] += [[i, e["contrat"], rang.get((e["contrat"], e["debut"], i)), e["verdict"],
                              e["debut"][:10]] for e in s["evaluations"]]
        t["efforts"] += [[i, effort, r6(v)] for effort, v in s["efforts"].items() if v]
        t["sessions_contrats"] += [[i, c, part] for c, part in s["liens"].items()]
    demandes = [b for b in barrieres if b[2] == "demande"]
    connues = dict(zip((b[7] for b in demandes), reponses)) if reponses else {}
    t["barrieres"] = [[*b, (connues.get(b[7]) or REPONSES.get(b[6], "inconnue")) if b[2] == "demande" else None]
                      for b in barrieres]
    t["contrats"] = [[c["contrat"], c["projet"], c["ouvert"], c["statut"], c["modifications"], c["clos"],
                      c["successeur"], c["defauts"], c["criteres"]] for c in contrats]
    t["changements"] = [list(c) for c in changements]
    t["connaissances"] = [list(c) for c in connaissances]
    t["hooks"] = [list(h) for h in hooks]
    t["revues"] = revue
    t["decisions"] = lignes_decisions
    for lignes in t.values():
        lignes.sort(key=lambda ligne: [str(x) for x in ligne])
    return t


def en_csv(entete: list[str], lignes: list[list]) -> str:
    """CSV comme l'exporteur : virgule, fin de ligne LF, valeur absente = champ vide."""
    flux = io.StringIO()
    ecrivain = csv.writer(flux, lineterminator="\n")
    ecrivain.writerow(entete)
    ecrivain.writerows(["" if x is None else x for x in ligne] for ligne in lignes)
    return flux.getvalue()


def ecrire(dossier: Path, sessions: list[dict], barrieres: list[list], contrats: list[dict],
           hooks: list[list], changements: list[list], connaissances: list[list], genere_le: str,
           propositions: list, annonces: dict[str, set[str]], reponses: list[str] | None = None) -> None:
    """Écrit les CSV et export.json d'un état dans `dossier`, dans l'ordre des clés de l'exporteur
    (version 5). Les propositions valent pour le mois en cours."""
    dossier.mkdir(parents=True, exist_ok=True)
    mois = genere_le[:7]
    revue = revues(sessions, contrats, genere_le, {mois: len(propositions)}, annonces)
    t = tables(sessions, barrieres, reponses, contrats, hooks, changements, connaissances, revue,
               decisions(mois, propositions))
    for nom, lignes in t.items():
        (dossier / f"{nom}.csv").write_text(en_csv(ENTETES[nom], lignes), encoding="utf-8", newline="\n")
    jours = sorted(s["jour"] for s in sessions)
    meta = {"version_schema": 5, "variante": "public", "granularite_temps": "jour UTC",
            "genere_le": genere_le, "sessions": len(sessions), "barrieres": len(barrieres),
            "hooks": len(hooks), "barrieres_depuis": min(h[2] for h in hooks),
            "evaluations": len(t["evaluations"]), "contrats": len(t["contrats"]),
            "periode": [jours[0], jours[-1]], "j3_accepte": None, "plafond_boucle_pct": 2.0,
            "changements": len(changements), "notes": sum(n for *_, n in connaissances),
            "actif_ecart_max_min": 10, "liens": len(t["sessions_contrats"]), "revue_au": genere_le,
            "seuils": SEUILS}
    (dossier / "export.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")


def main() -> None:
    """Réécrit les trois jeux : v1 au 2026-11-10, v2 au 2026-11-21, cas au 2026-12-23."""
    if isinstance(sys.stdout, io.TextIOWrapper):  # console Windows en cp1252 : accents illisibles sinon
        sys.stdout.reconfigure(encoding="utf-8")
    ecrire(SORTIE / "v1", sessions_v1(), barrieres_v1(), contrats_v1(), hooks_v1(), changements_v1(),
           connaissances_v1(), "2026-11-10", DECISIONS_V1, {})
    ecrire(SORTIE / "v2", sessions_v2(), barrieres_v2(), contrats_v2(), hooks_v2(), changements_v2(),
           connaissances_v2(), "2026-11-21", DECISIONS_V2, {"2026-11": {"prefixe"}})
    ecrire(SORTIE / "cas", sessions_cas(), barrieres_cas(), contrats_cas(), HOOKS_CAS, [], [],
           "2026-12-23", DECISIONS_CAS, {"2026-12": {"prefixe", "cout_appel"}}, REPONSES_CAS)
    print(f"Jeux synthétiques écrits dans {SORTIE.relative_to(RACINE).as_posix()} (v1, v2, cas).")


if __name__ == "__main__":
    main()
