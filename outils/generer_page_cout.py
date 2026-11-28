"""Génère la page 1 du rapport PBIR (« Où part le coût d'usage du harness ? ») à partir du
contrat de design de powerbi/_brief/report-spec.md.

Pourquoi un générateur plutôt que des visual.json écrits à la main : la géométrie dérive d'une
seule grille (12 × 12, marge 32, gouttière 24, cases calées sur 8 px) et chaque couleur d'une
seule table mesure → couleur ; une retouche de disposition se fait ici, puis se régénère, au
lieu de corriger huit fichiers JSON un par un. Les identifiants des visuels sont dérivés de leur
nom logique (stables d'une génération à l'autre : git ne voit que les vrais changements).

Usage : python outils/generer_page_cout.py   (puis powerbi-report-author validate)
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
PAGE = RACINE / "powerbi" / "HarnessMonitoring.Report" / "definition" / "pages" / "6583580f525f4dbbb8e0"
SCHEMA_VISUEL = ("https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
                 "visualContainer/2.9.0/schema.json")

LARGEUR, HAUTEUR, MARGE, GOUTTIERE, CALAGE = 1920, 1080, 32, 24, 8
COLONNES = LIGNES = 12
COL = (LARGEUR - 2 * MARGE - (COLONNES - 1) * GOUTTIERE) / COLONNES
LIG = (HAUTEUR - 2 * MARGE - (LIGNES - 1) * GOUTTIERE) / LIGNES

# Régions du contrat : [colonne début, ligne début, colonne fin, ligne fin], fin exclue.
REGIONS = {
    "header": (1, 1, 13, 2), "kpis": (1, 2, 7, 4), "regles": (7, 2, 13, 4),
    "hero": (1, 4, 8, 10), "split_principal": (8, 4, 13, 6), "par_type": (8, 6, 13, 10),
    "trend": (1, 10, 8, 13), "modeles": (8, 10, 13, 13),
}

S, SA, AM = "Coût des sessions", "Coût des sous-agents", "Appels par modèle"
# Signature de la page : bleu = session principale, vermillon = sous-agents (Okabe-Ito).
COULEURS = {
    (S, "Coût total"): "#3B4B5C", (S, "Coût principal"): "#0072B2",
    (S, "Coût sous-agents"): "#D55E00", (SA, "Coût par type de sous-agent"): "#D55E00",
    (S, "Part cumulée du coût"): "#E69F00", (S, "Repère 80 %"): "#8A8A8A",
    (AM, "Appels principal"): "#0072B2", (AM, "Appels sous-agents"): "#D55E00",
}
TEXTE, FOND_PAGE, FOND_VISUEL = "#252423", "#F3F2F1", "#FFFFFF"


def cale(v: float) -> int:
    """Arrondit une coordonnée au multiple de CALAGE le plus proche."""
    return int(round(v / CALAGE) * CALAGE)


def rectangle(region: str) -> dict:
    """Convertit une région de la grille en position PBIR (x, y, largeur, hauteur en pixels)."""
    c1, l1, c2, l2 = REGIONS[region]
    x, y = MARGE + (c1 - 1) * (COL + GOUTTIERE), MARGE + (l1 - 1) * (LIG + GOUTTIERE)
    w = (c2 - c1) * COL + (c2 - c1 - 1) * GOUTTIERE
    h = (l2 - l1) * LIG + (l2 - l1 - 1) * GOUTTIERE
    return {"x": cale(x), "y": cale(y), "width": cale(w), "height": cale(h)}


def lit(valeur: str) -> dict:
    """Littéral PBIR : texte entre apostrophes, nombres suffixés D (décimal) ou L (entier)."""
    return {"expr": {"Literal": {"Value": valeur}}}


def couleur(hexa: str) -> dict:
    """Remplissage uni en hexadécimal littéral (ThemeDataColor est peu fiable avec sélecteur)."""
    return {"solid": {"color": lit(f"'{hexa}'")}}


def mesure(table: str, nom: str) -> dict:
    """Projection d'une mesure du modèle, avec queryRef (sert aussi de sélecteur metadata)."""
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}


def colonne(table: str, nom: str) -> dict:
    """Projection d'une colonne du modèle."""
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}


def couleurs_par_mesure(projections: list[dict]) -> list[dict]:
    """dataPoint.fill par mesure (sélecteur metadata = queryRef), depuis la table COULEURS."""
    sortie = []
    for p in projections:
        m = p["field"].get("Measure")
        if m and (m["Expression"]["SourceRef"]["Entity"], m["Property"]) in COULEURS:
            cle = (m["Expression"]["SourceRef"]["Entity"], m["Property"])
            sortie.append({"properties": {"fill": couleur(COULEURS[cle])},
                           "selector": {"metadata": p["queryRef"]}})
    return sortie


def conteneur(titre: str | None, texte_alt: str, fond: bool = True) -> dict:
    """Habillage du conteneur : titre du visuel, texte alternatif, fond blanc ou transparent."""
    vco = {"background": [{"properties": {"show": lit("true" if fond else "false"),
                                          **({"color": couleur(FOND_VISUEL)} if fond else {})}}],
           "border": [{"properties": {"show": lit("false")}}],
           # Sous-titre automatique du thème Fluent 2 (« X et Y par Z ») : redondant avec le titre.
           "subTitle": [{"properties": {"show": lit("false")}}],
           "general": [{"properties": {"altText": lit(f"'{texte_alt}'")}}]}
    if titre:
        vco["title"] = [{"properties": {"show": lit("true"), "text": lit(f"'{titre}'"),
                                        "fontSize": lit("14D"), "fontColor": couleur(TEXTE)}}]
    else:
        vco["title"] = [{"properties": {"show": lit("false")}}]
    return vco


def tri(champ: dict, sens: str) -> dict:
    """sortDefinition à placer dans visual.query (pas dans visual ni à la racine)."""
    return {"sort": [{"field": champ["field"], "direction": sens}], "isDefaultSort": True}


def paragraphe(texte: str, taille: str, gras: bool = False) -> dict:
    """Paragraphe de zone de texte (tableau natif, jamais une chaîne JSON)."""
    style = {"fontFamily": "Segoe UI Semibold" if gras else "Segoe UI", "fontSize": taille,
             "color": TEXTE}
    return {"textRuns": [{"value": texte, "textStyle": style}], "horizontalTextAlignment": "left"}


def visuels() -> dict[str, dict]:
    """Les huit visuels de la page, clés = identifiants logiques du contrat de design."""
    cout_total, part_sa, sessions = mesure(S, "Coût total"), mesure(S, "Part des sous-agents"), mesure(S, "Sessions")
    principal, sous_agents = mesure(S, "Coût principal"), mesure(S, "Coût sous-agents")
    cumul, repere = mesure(S, "Part cumulée du coût"), mesure(S, "Repère 80 %")
    par_type = mesure(SA, "Coût par type de sous-agent")
    appels_p, appels_sa = mesure(AM, "Appels principal"), mesure(AM, "Appels sous-agents")
    v: dict[str, dict] = {}

    v["page_title"] = {"region": "header", "visualType": "textbox",
                       "objects": {"general": [{"properties": {"paragraphs": [
                           paragraphe("Où part le coût d'usage du harness ?", "28px", gras=True),
                           paragraphe("Coût pondéré en millions d'équivalents tokens d'entrée, "
                                      "export public pseudonymisé du harness Claude Code.", "13px")]}}]},
                       "vco": conteneur(None, "Titre de la page", fond=False)}

    v["cartes"] = {"region": "kpis", "visualType": "cardVisual",
                   "query": {"queryState": {"Data": {"projections": [cout_total, part_sa, sessions]}}},
                   "objects": {"value": [{"properties": {"fontSize": lit("30D"), "fontColor": couleur(TEXTE)},
                                          "selector": {"id": "default"}}],
                               "label": [{"properties": {"fontSize": lit("13D")}, "selector": {"id": "default"}}]},
                   "vco": conteneur(None, "Coût total en millions d'équivalents tokens, part des sous-agents et nombre de sessions")}

    regles = ["Règles de lecture",
              "1. Coût en millions d'équivalents tokens d'entrée (entrée 1, cache écrit 1,25 ou 2, "
              "cache relu 0,1, sortie 5) : un indicateur comparatif, pas des dollars.",
              "2. Aucune donnée avant le 2026-10-17 (purge des transcripts à 120 jours) : "
              "une semaine absente n'est pas un coût nul.",
              "3. Projets pseudonymisés (P01, P02…) ; « harness » est le dépôt de configuration lui-même."]
    v["regles_de_lecture"] = {"region": "regles", "visualType": "textbox",
                              "objects": {"general": [{"properties": {"paragraphs":
                                  [paragraphe(regles[0], "16px", gras=True)] + [paragraphe(t, "15px") for t in regles[1:]]}}]},
                              "vco": conteneur(None, "Trois règles de lecture : unité, début de la mesure, pseudonymisation")}

    v["pareto_projets"] = {"region": "hero", "visualType": "lineClusteredColumnComboChart",
                           "query": {"queryState": {"Category": {"projections": [colonne("Projet", "Projet")]},
                                                    "Y": {"projections": [cout_total]},
                                                    "Y2": {"projections": [cumul, repere]}},
                                     "sortDefinition": tri(cout_total, "Descending")},
                           # Constaté au rendu : la série de colonnes du graphique combiné ignore le
                           # fill par sélecteur metadata (seule la légende le prend) ; defaultColor
                           # colore les colonnes, les lignes gardent leur fill explicite.
                           "objects": {"dataPoint": [{"properties": {"defaultColor": couleur(COULEURS[(S, "Coût total")])}}]
                                                    + couleurs_par_mesure([cout_total, cumul, repere]),
                                       "lineStyles": [{"properties": {"lineStyle": lit("'dashed'"), "showMarker": lit("false")},
                                                       "selector": {"metadata": repere["queryRef"]}},
                                                      {"properties": {"showMarker": lit("true")},
                                                       "selector": {"metadata": cumul["queryRef"]}}],
                                       "valueAxis": [{"properties": {"secStart": lit("0D"), "secEnd": lit("1D")}}],
                                       "legend": [{"properties": {"show": lit("true"), "position": lit("'Top'")}}]},
                           "vco": conteneur("Pareto du coût par projet",
                                            "Barres du coût par projet en ordre décroissant, ligne de part cumulée et repère à 80 %")}

    v["principal_contre_sous_agents"] = {"region": "split_principal", "visualType": "hundredPercentStackedBarChart",
                                         "query": {"queryState": {"Y": {"projections": [principal, sous_agents]}}},
                                         # Une seule barre sans catégorie : axes masqués et marge
                                         # interne réduite pour qu'elle prenne la hauteur utile.
                                         "objects": {"dataPoint": couleurs_par_mesure([principal, sous_agents]),
                                                     "labels": [{"properties": {"show": lit("true"), "fontSize": lit("13D"),
                                                                                "labelPrecision": lit("1L")}}],
                                                     "categoryAxis": [{"properties": {"show": lit("false"), "innerPadding": lit("5L")}}],
                                                     "valueAxis": [{"properties": {"show": lit("false")}}],
                                                     "legend": [{"properties": {"show": lit("true"), "position": lit("'Top'")}}]},
                                         "vco": conteneur("Session principale contre sous-agents",
                                                          "Barre à 100 % : part du coût principal et part des sous-agents")}

    v["cout_par_type"] = {"region": "par_type", "visualType": "barChart",
                          "query": {"queryState": {"Category": {"projections": [colonne(SA, "Type de sous-agent")]},
                                                   "Y": {"projections": [par_type]}},
                                    "sortDefinition": tri(par_type, "Descending")},
                          "objects": {"dataPoint": [{"properties": {"defaultColor": couleur(COULEURS[(SA, "Coût par type de sous-agent")])}}],
                                      "labels": [{"properties": {"show": lit("true")}}]},
                          "vco": conteneur("Coût des sous-agents par type",
                                           "Barres horizontales du coût par type de sous-agent, du plus au moins coûteux")}

    v["tendance_semaine"] = {"region": "trend", "visualType": "columnChart",
                             "query": {"queryState": {"Category": {"projections": [colonne("Calendrier", "Semaine ISO")]},
                                                      "Y": {"projections": [principal, sous_agents]}},
                                       "sortDefinition": tri(colonne("Calendrier", "Semaine ISO"), "Ascending")},
                             "objects": {"dataPoint": couleurs_par_mesure([principal, sous_agents]),
                                         "legend": [{"properties": {"show": lit("true"), "position": lit("'Top'")}}]},
                             "vco": conteneur("Coût par semaine ISO",
                                              "Colonnes empilées du coût principal et des sous-agents par semaine ISO, depuis le 2026-10-17")}

    v["appels_par_famille"] = {"region": "modeles", "visualType": "clusteredColumnChart",
                               "query": {"queryState": {"Category": {"projections": [colonne(AM, "Famille")]},
                                                        "Y": {"projections": [appels_p, appels_sa]}},
                                         "sortDefinition": tri(appels_p, "Descending")},
                               # Unités d'affichage « aucune » : « 0,0K » pour 4 appels induit en erreur.
                               "objects": {"dataPoint": couleurs_par_mesure([appels_p, appels_sa]),
                                           "labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}],
                                           "legend": [{"properties": {"show": lit("true"), "position": lit("'Top'")}}]},
                               "vco": conteneur("Appels par famille de modèle (en appels, pas en coût)",
                                                "Colonnes groupées des appels par famille de modèle, session principale et sous-agents")}
    return v


def identifiant(nom: str) -> str:
    """Identifiant PBIR de 20 caractères hexadécimaux, dérivé du nom logique (stable)."""
    return hashlib.sha256(f"harness-monitoring/{nom}".encode()).hexdigest()[:20]


def ecrire_page() -> None:
    """Réécrit page.json (FHD, fond) et le dossier visuals/ en entier."""
    page = json.loads((PAGE / "page.json").read_text(encoding="utf-8"))
    page.update({"width": LARGEUR, "height": HAUTEUR, "displayOption": "FitToPage",
                 "objects": {"background": [{"properties": {"color": couleur(FOND_PAGE),
                                                            "transparency": lit("0D")}}]}})
    (PAGE / "page.json").write_text(json.dumps(page, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    dossier = PAGE / "visuals"
    shutil.rmtree(dossier, ignore_errors=True)
    for rang, (nom, d) in enumerate(visuels().items(), start=1):
        vid = identifiant(nom)
        corps = {"visualType": d["visualType"]}
        if "query" in d:
            corps["query"] = d["query"]
        if "objects" in d:
            corps["objects"] = d["objects"]
        corps["visualContainerObjects"] = d["vco"]
        visuel = {"$schema": SCHEMA_VISUEL, "name": vid,
                  "position": {**rectangle(d["region"]), "z": rang * 1000, "tabOrder": rang * 1000},
                  "visual": corps}
        (dossier / vid).mkdir(parents=True)
        (dossier / vid / "visual.json").write_text(json.dumps(visuel, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")


if __name__ == "__main__":
    ecrire_page()
    print(f"Page générée : {len(visuels())} visuels dans {PAGE.relative_to(RACINE)}")
