"""Génère la page 3 du rapport PBIR (« Les barrières se déclenchent-elles ? »), sur le modèle de
outils/generer_page_qualite.py, dont elle reprend la grille, les couleurs et les briques PBIR :
les trois pages restent cohérentes sans copie.

Contenu, critère C3 du jalon 3 (jalons/2026-12-04-iteration-3.md, hors dépôt) :
  1. un tableau par hook instrumenté : décision, début de collecte, état, événements et taux
     pour 10 sessions exposées en « e / s » ; un hook à zéro y a sa ligne, avec 0 ;
  2. les événements par catégorie, « autre » compris ;
  3. l'évolution par semaine ISO et par hook : matrice hook × semaine ; une semaine partielle
     porte ses jours collectés (« 21 · 4 j / 7 »), une semaine d'avant la collecte reste vide ;
  4. les événements par décision (bloque, demande, signale), jamais sommés en « blocages » ;
  5. les règles de lecture.
Plus une carte d'effectifs : hooks instrumentés, hooks actifs à zéro, événements, barrières de
session absente.
Tableaux en pivotTable (pièges du skill powerbi-report-cli : un tableEx qui mêle une dimension et
des mesures dans Values n'affiche aucune ligne).

Usage : python outils/generer_page_barrieres.py   (puis powerbi-report-author validate)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generer_page_cout import (COL, GOUTTIERE, LIG, MARGE, TEXTE, cale, colonne, conteneur,  # noqa: E402
                               couleur, identifiant, lit, mesure, paragraphe, tri)
import generer_page_qualite as qualite  # noqa: E402

NOM_PAGE = identifiant("page-barrieres")

# Régions de la grille 12 × 12 des pages 1 et 2 : [colonne début, ligne début, colonne fin, ligne fin].
# Règles en haut à droite : les quatre tableaux ont besoin de toute la hauteur restante pour
# afficher chaque ligne sans défilement (8 catégories, 6 hooks, 3 décisions, plus en-tête et total).
REGIONS = {
    "header": (1, 1, 7, 2), "kpis": (1, 2, 7, 4), "regles": (7, 1, 13, 4),
    "par_hook": (1, 4, 8, 9), "hebdo": (1, 9, 8, 13),
    "par_decision": (8, 4, 13, 7), "par_categorie": (8, 7, 13, 13),
}
TAILLE_TABLEAU = "14D"  # 18 sur les pages 1 et 2 : à 18, les tableaux de cette page défilent


def compact(visuel: dict) -> dict:
    """Ramène le texte d'un tableau de la page 2 à TAILLE_TABLEAU (en-têtes, lignes, totaux)."""
    for nom in ("columnHeaders", "rowHeaders", "values", "total"):
        for bloc in visuel["objects"].get(nom, []):
            bloc["properties"]["fontSize"] = lit(TAILLE_TABLEAU)
    return visuel
H, B, CH = "Hooks", "Barrières", "Collecte hebdo"


def rectangle(region: str) -> dict:
    """Région de la grille → position PBIR, avec la géométrie des pages 1 et 2."""
    c1, l1, c2, l2 = REGIONS[region]
    x, y = MARGE + (c1 - 1) * (COL + GOUTTIERE), MARGE + (l1 - 1) * (LIG + GOUTTIERE)
    w = (c2 - c1) * COL + (c2 - c1 - 1) * GOUTTIERE
    h = (l2 - l1) * LIG + (l2 - l1 - 1) * GOUTTIERE
    return {"x": cale(x), "y": cale(y), "width": cale(w), "height": cale(h)}


def visuels() -> dict[str, dict]:
    """Les sept visuels de la page, clés = identifiants logiques. Titres et textes alternatifs
    sans apostrophe : ils sont écrits en littéraux PBIR délimités par des apostrophes."""
    court = qualite.court

    def tableau(*args) -> dict:
        return compact(qualite.tableau(*args))
    v: dict[str, dict] = {}
    v["page3_titre"] = {"region": "header", "visualType": "textbox",
                        "objects": {"general": [{"properties": {"paragraphs": [
                            paragraphe("Les barrières du harness se déclenchent-elles ?", "28px", gras=True),
                            paragraphe("Déclenchements des hooks instrumentés depuis le début de leur collecte ; "
                                       "chaque taux est suivi de ses effectifs e / s.", "13px")]}}]},
                        "vco": conteneur(None, "Titre de la page", fond=False)}

    cartes = [mesure(H, "Hooks instrumentés"), mesure(H, "Hooks actifs à zéro"), mesure(B, "Événements"),
              court(mesure(B, "Barrières de session absente"), "Session en cours")]
    v["page3_cartes"] = {"region": "kpis", "visualType": "cardVisual",
                         "query": {"queryState": {"Data": {"projections": cartes}}},
                         "objects": {"value": [{"properties": {"fontSize": lit("26D"), "fontColor": couleur(TEXTE)},
                                                "selector": {"id": "default"}}],
                                     "label": [{"properties": {"fontSize": lit("13D")}, "selector": {"id": "default"}}]},
                         "vco": conteneur(None, "Quatre effectifs : hooks instrumentés, hooks actifs sans aucun "
                                                "événement, événements, barrières dont la session est encore en cours")}

    hook = colonne(H, "Hook")
    par_hook = tableau(
        hook,
        [court(mesure(H, "Décision du hook"), "Décision"), court(mesure(H, "Collecte depuis"), "Collecte depuis"),
         court(mesure(H, "État du hook"), "État"), court(mesure(H, "Événements du hook"), "Événements"),
         court(mesure(H, "Taux pour 10 sessions (e / s)"), "Pour 10 sessions (e / s)")],
        "Déclenchements par hook, rapportés aux sessions exposées",
        "Tableau : pour chaque hook instrumenté, décision, début de collecte, état, nombre d événements "
        "et taux pour 10 sessions commencées depuis le début de collecte, avec e sur s ; un hook "
        "jamais déclenché figure avec 0")
    # Du plus déclenché au moins déclenché : le hook à zéro ferme le tableau, il ne disparaît pas.
    par_hook["query"]["sortDefinition"] = tri(mesure(H, "Événements du hook"), "Descending")
    v["page3_par_hook"] = {"region": "par_hook", **par_hook}

    v["page3_par_decision"] = {"region": "par_decision", **tableau(
        colonne(B, "Décision"),
        [mesure(B, "Événements"), court(mesure(B, "Part des événements (x / n)"), "Part (x / n)")],
        "Événements par décision",
        "Tableau : événements par décision, bloque, demande ou signale, avec leur part x sur n ; "
        "les trois décisions ne se somment pas en blocages")}

    v["page3_par_categorie"] = {"region": "par_categorie", **tableau(
        colonne(B, "Catégorie"),
        [mesure(B, "Événements"), court(mesure(B, "Part des événements (x / n)"), "Part (x / n)")],
        "Événements par catégorie de règle",
        "Tableau : événements par catégorie de règle déclenchée, autre compris, avec leur part x sur n")}

    # Matrice hook × semaine : sans sous-totaux, une somme de semaines partielles et pleines ne se
    # lit pas ; une cellule vide = semaine hors collecte, 0 = semaine collectée sans déclenchement.
    hebdo = tableau(hook, [court(mesure(CH, "Événements (semaine partielle marquée)"), "Événements")],
                    "Évolution par semaine ISO (j / 7 = semaine partielle)",
                    "Matrice : événements de chaque hook par semaine ISO ; une semaine partielle porte "
                    "ses jours collectés sur 7 ; une cellule vide est une semaine hors collecte")
    hebdo["query"]["queryState"]["Columns"] = {"projections": [colonne(CH, "Semaine ISO")]}
    hebdo["objects"]["subTotals"] = [{"properties": {"rowSubtotals": lit("false"), "columnSubtotals": lit("false")}}]
    v["page3_hebdo"] = {"region": "hebdo", **hebdo}

    regles = ["Règles de lecture",
              "1. Catégorie : la règle qui a déclenché, pas le bien-fondé du déclenchement ; les faux positifs "
              "ne sont pas mesurables. « autre » est un défaut de la source, affiché tel quel.",
              "2. Collecte : rien n'est mesuré avant le début de collecte de chaque hook (2026-11-26 au plus tôt). "
              "Cellule vide = hors collecte ; 0 = collecte sans déclenchement.",
              "3. Taux : événements pour 10 sessions commencées depuis le début de collecte du hook (e / s). Une "
              "barrière de session en cours compte au numérateur, pas au dénominateur.",
              "4. bloque arrête l'action, demande exige une confirmation, signale avertit : jamais sommés en "
              "« blocages ». Jours UTC ; projets et sessions pseudonymisés."]
    v["page3_regles"] = {"region": "regles", "visualType": "textbox",
                         "objects": {"general": [{"properties": {"paragraphs":
                             [paragraphe(regles[0], "15px", gras=True)] + [paragraphe(t, "13px") for t in regles[1:]]}}]},
                         "vco": conteneur(None, "Quatre règles de lecture : catégorie et faux positifs, début de "
                                                "collecte, calcul du taux, décisions et pseudonymisation")}
    return v


def ecrire_page() -> None:
    """Écrit la page 3 avec l'écrivain partagé de la page 2 (page.json, visuals/, pages.json)."""
    qualite.ecrire(NOM_PAGE, "Les barrières se déclenchent-elles", visuels(), rectangle)


if __name__ == "__main__":
    ecrire_page()
    print(f"Page générée : {len(visuels())} visuels dans {(qualite.PAGES / NOM_PAGE).relative_to(qualite.RACINE)}")
