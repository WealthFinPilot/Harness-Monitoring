"""Génère la page 2 du rapport PBIR (« L'évaluateur de jalon tient-il son rôle ? »), sur le
modèle de outils/generer_page_cout.py, dont elle reprend la grille, les couleurs et les briques
PBIR (littéraux, projections, conteneurs) : les deux pages restent cohérentes sans copie.

Contenu, critère C3 du jalon 2 (jalons/2026-11-28-iteration-2.md, hors dépôt) :
  - une carte à quatre valeurs : acceptés au premier passage, clos après un dernier REFUSÉ,
    jamais évalués, introuvables (chacun en « % · x / n ») ; une carte des passages et de leur coût ;
  - un tableau par nombre de passages : contrats, part (x / n), coût moyen par contrat ;
  - un tableau par statut : contrats, évalués, non évalués, clos par décision ; les
    introuvables y ont leur ligne, jamais filtrée ;
  - les règles de lecture.
Tableaux en pivotTable, pas en tableEx : un tableEx qui mêle une dimension et des mesures dans
Values affiche ses en-têtes sans aucune ligne (pièges du skill powerbi-report-cli).

Usage : python outils/generer_page_qualite.py   (puis powerbi-report-author validate)
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generer_page_cout import (COL, FOND_PAGE, GOUTTIERE, LIG, MARGE, SCHEMA_VISUEL, TEXTE,  # noqa: E402
                               cale, colonne, conteneur, couleur, identifiant, lit, mesure,
                               paragraphe, tri)

RACINE = Path(__file__).resolve().parents[1]
PAGES = RACINE / "powerbi" / "HarnessMonitoring.Report" / "definition" / "pages"
NOM_PAGE = identifiant("page-qualite")
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"

# Régions de la grille 12 × 12 de la page 1 : [colonne début, ligne début, colonne fin, ligne fin].
REGIONS = {
    "header": (1, 1, 13, 2), "kpis": (1, 2, 10, 4), "volumes": (10, 2, 13, 4),
    "par_passages": (1, 4, 7, 9), "par_statut": (7, 4, 13, 9), "regles": (1, 9, 13, 12),
}
C, E = "Contrats", "Évaluations"


def rectangle(region: str) -> dict:
    """Région de la grille → position PBIR, avec la géométrie de la page 1."""
    c1, l1, c2, l2 = REGIONS[region]
    x, y = MARGE + (c1 - 1) * (COL + GOUTTIERE), MARGE + (l1 - 1) * (LIG + GOUTTIERE)
    w = (c2 - c1) * COL + (c2 - c1 - 1) * GOUTTIERE
    h = (l2 - l1) * LIG + (l2 - l1 - 1) * GOUTTIERE
    return {"x": cale(x), "y": cale(y), "width": cale(w), "height": cale(h)}


def court(projection: dict, libelle: str) -> dict:
    """Projection renommée pour l'en-tête de colonne : le nom de la mesure reste explicite dans le
    modèle, l'en-tête reste assez court pour que la colonne ne soit pas tronquée."""
    return {**projection, "displayName": libelle}


def tableau(lignes: dict, valeurs: list[dict], titre: str, texte_alt: str) -> dict:
    """pivotTable : une dimension en Rows, des mesures en Values, total général gardé (il porte
    le n). Colonnes étirées à la largeur du visuel (growToFit), texte lisible à 15 px."""
    taille = {"fontSize": lit("18D")}
    return {"visualType": "pivotTable",
            "query": {"queryState": {"Rows": {"projections": [lignes]}, "Values": {"projections": valeurs}},
                      "sortDefinition": tri(lignes, "Ascending")},
            "objects": {"columnHeaders": [{"properties": {**taille, "columnAdjustment": lit("'growToFit'"),
                                                          "autoSizeColumnWidth": lit("true"), "wordWrap": lit("true")}}],
                        "rowHeaders": [{"properties": taille}],
                        "values": [{"properties": taille}],
                        "total": [{"properties": taille}]},
            "vco": conteneur(titre, texte_alt)}


def visuels() -> dict[str, dict]:
    """Les six visuels de la page, clés = identifiants logiques."""
    v: dict[str, dict] = {}
    v["page2_titre"] = {"region": "header", "visualType": "textbox",
                        "objects": {"general": [{"properties": {"paragraphs": [
                            paragraphe("L'évaluateur de jalon tient-il son rôle ?", "28px", gras=True),
                            paragraphe("Verdicts, cycles et coût de l'évaluateur de jalon, contrat par contrat ; "
                                       "chaque taux est suivi de son effectif x / n.", "13px")]}}]},
                        "vco": conteneur(None, "Titre de la page", fond=False)}

    cartes = [mesure(C, "Acceptés au premier passage (x / n)"), mesure(C, "Clos après un dernier REFUSÉ (x / n)"),
              mesure(C, "Jamais évalués (x / n)"), mesure(C, "Introuvables (x / n)")]
    v["page2_cartes"] = {"region": "kpis", "visualType": "cardVisual",
                         "query": {"queryState": {"Data": {"projections": cartes}}},
                         "objects": {"value": [{"properties": {"fontSize": lit("26D"), "fontColor": couleur(TEXTE)},
                                                "selector": {"id": "default"}}],
                                     "label": [{"properties": {"fontSize": lit("13D")}, "selector": {"id": "default"}}]},
                         "vco": conteneur(None, "Quatre valeurs : acceptés au premier passage, clos après un dernier "
                                                "refus, jamais évalués, introuvables, chacun en pourcentage et x sur n")}

    # Volumes à part : une cardVisual de six valeurs n'en montre que quatre sur une rangée.
    v["page2_volumes"] = {"region": "volumes", "visualType": "cardVisual",
                          "query": {"queryState": {"Data": {"projections": [
                              mesure(E, "Passages"), mesure(E, "Coût des passages")]}}},
                          "objects": {"value": [{"properties": {"fontSize": lit("26D"), "fontColor": couleur(TEXTE)},
                                                 "selector": {"id": "default"}}],
                                      "label": [{"properties": {"fontSize": lit("13D")}, "selector": {"id": "default"}}]},
                          "vco": conteneur(None, "Nombre de passages de l'évaluateur et coût de ces passages, "
                                                 "en millions d'équivalents tokens")}

    v["page2_par_passages"] = {"region": "par_passages", **tableau(
        court(colonne(C, "Nombre de passages"), "Passages"),
        [court(mesure(C, "Contrats évalués"), "Contrats"), court(mesure(C, "Part des contrats évalués (x / n)"), "Part (x / n)"),
         court(mesure(C, "Coût moyen par contrat évalué"), "Coût moyen / contrat")],
        "Cycles : contrats évalués par nombre de passages",
        "Tableau : pour 1, 2 ou 3 passages, nombre de contrats évalués, part x sur n et coût moyen "
        "de l'évaluation par contrat, en millions d'équivalents tokens")}

    v["page2_par_statut"] = {"region": "par_statut", **tableau(
        colonne(C, "Statut"),
        [court(mesure(C, "Nombre de contrats"), "Contrats"), mesure(C, "Évalués"), mesure(C, "Non évalués"),
         mesure(C, "Clos par décision")],
        "Contrats par statut, évalués ou non",
        "Tableau : pour chaque statut de contrat, dont introuvable, nombre de contrats, évalués, "
        "jamais évalués et clos par décision après un dernier refus")}

    regles = ["Règles de lecture",
              "1. Effectif : un taux est suivi de x / n ; n = contrats évalués (au moins un passage), pas passages.",
              "2. Premier et dernier passage : rang calculé par l'exporteur sur l'horodatage exact, jamais le jour "
              "(plusieurs passages tombent le même jour).",
              "3. Clos par décision : statut accepté, refusé ou abandonné ET dernier passage REFUSÉ ; les "
              "introuvables, sans statut lisible, en sont exclus et restent comptés à part.",
              "4. Coût en millions d'équivalents tokens d'entrée, pas en dollars ; aucune donnée avant le "
              "2026-10-17 ; projets et contrats pseudonymisés (P03-C01)."]
    v["page2_regles"] = {"region": "regles", "visualType": "textbox",
                         "objects": {"general": [{"properties": {"paragraphs":
                             [paragraphe(regles[0], "18px", gras=True)] + [paragraphe(t, "17px") for t in regles[1:]]}}]},
                         "vco": conteneur(None, "Quatre règles de lecture : effectif, rang des passages, clôture "
                                                "par décision, unité et pseudonymisation")}
    return v


def ecrire_page() -> None:
    """Écrit la page 2 (voir ecrire)."""
    ecrire(NOM_PAGE, "L'évaluateur tient-il son rôle", visuels(), rectangle)


def ecrire(nom_page: str, titre_onglet: str, les_visuels: dict[str, dict], placer) -> None:
    """Écrit page.json et visuals/ d'une page, puis l'inscrit dans pages.json à la suite des
    autres. Partagé par les pages 2 et 3 : `placer` convertit une région en position PBIR."""
    NOM_PAGE = nom_page  # noqa: N806 : même nom qu'en tête de module, pour un diff minimal
    page_dir = PAGES / NOM_PAGE
    page_dir.mkdir(parents=True, exist_ok=True)
    page = {"$schema": SCHEMA_PAGE, "name": NOM_PAGE, "displayName": titre_onglet,
            "displayOption": "FitToPage", "height": 1080, "width": 1920,
            "objects": {"background": [{"properties": {"color": couleur(FOND_PAGE), "transparency": lit("0D")}}]}}
    (page_dir / "page.json").write_text(json.dumps(page, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    dossier = page_dir / "visuals"
    shutil.rmtree(dossier, ignore_errors=True)
    for rang, (nom, d) in enumerate(les_visuels.items(), start=1):
        vid = identifiant(nom)
        corps = {"visualType": d["visualType"]}
        for cle in ("query", "objects"):
            if cle in d:
                corps[cle] = d[cle]
        corps["visualContainerObjects"] = d["vco"]
        visuel = {"$schema": SCHEMA_VISUEL, "name": vid,
                  "position": {**placer(d["region"]), "z": rang * 1000, "tabOrder": rang * 1000},
                  "visual": corps}
        (dossier / vid).mkdir(parents=True)
        (dossier / vid / "visual.json").write_text(json.dumps(visuel, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
    meta_fichier = PAGES / "pages.json"
    meta = json.loads(meta_fichier.read_text(encoding="utf-8"))
    if NOM_PAGE not in meta["pageOrder"]:
        meta["pageOrder"].append(NOM_PAGE)
    meta_fichier.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    ecrire_page()
    print(f"Page générée : {len(visuels())} visuels dans {(PAGES / NOM_PAGE).relative_to(RACINE)}")
