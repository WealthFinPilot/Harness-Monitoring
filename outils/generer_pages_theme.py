"""Génère les pages Vue d'ensemble (jalon 5), Consommation, Contrôle, Barrières et Détail du
rapport PBIR (jalon 4, critère C3 b, c et e), dans le gabarit de la maquette validée.

Gabarit d'une page thème, de haut en bas :
- barre de console ; rangée de navigation : « ← Synthèse », onglets de la Vue d'ensemble et des trois pages thème,
  bouton « ⓘ Règles de lecture » (info-bulle, aucun pavé de texte sur la page) ;
- en-tête : feu de la tuile (badge), robot, titre = mesure Réponse de la tuile ;
- bandeau de quatre cartes d'indicateurs (images SVG de la table Indicateurs) ;
- zone principale : un grand bloc à gauche, deux blocs à droite.

Un visuel natif par projet (Projet[Nom affiché]) sur chaque page thème sert de source à
l'extraction vers la page Détail (clic droit › Extraire › Détail).

Géométrie : les tailles des images SVG sont celles écrites dans outils/generer_mesures_pages.py
(CARTE 438 × 150, COURBE 568 × 250, BARRES 1152 × 440, COLONNES 568 × 250, graphique de tuile
386 × 250).

Usage : python outils/generer_pages_theme.py   (puis powerbi-report-author validate)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charte_console import (CLAY, GRIS_1, GRIS_CLAIR, GRIS_MOYEN, GRIS_TEXTE, IVORY, OAT,  # noqa: E402
                            PAGE_BARRIERES, PAGE_CONSOMMATION, PAGE_CONTROLE, PAGE_DETAIL, PAGE_SYNTHESE,
                            PAGE_VUE,
                            POLICE, POLICE_CONSOLE, SKY, SLATE, barre_console, bouton, carte_texte, colonne,
                            couleur, couleur_mesure, couleur_serie, ecrire_ordre_pages, ecrire_page, filtre_dans,
                            filtre_egal, filtre_premiers, forme, graphique, image_mesure, lit, mesure,
                            page_extraction, segment, zone_texte)

MARGE, ECART = 48, 24
CARTE_L, CARTE_H, CARTES_Y = 438, 150, 262
ZONE_Y, ZONE_BAS = 436, 1040
GAUCHE_L = 1200
DROITE_X, DROITE_L = MARGE + GAUCHE_L + ECART, 600
I = "Indicateurs"

ISSUES = [("du premier coup", CLAY), ("après correction", SKY), ("tranché par Sébastien", OAT)]

REGLES = {
    "vue": (
        "Unités : millions d’équivalents tokens d’entrée (M), jamais des dollars. La page décrit toute la période "
        "mesurée, sans la juger : les feux sont à la Synthèse. Médiane : la valeur du milieu ; la moitié des sessions "
        "(ou des semaines closes) consomme moins, l’autre moitié plus. La semaine en cours compte dans le cumul, pas "
        "dans la médiane ni dans les ratios du rendement. Jalon : contrat accepté, compté à sa semaine de clôture ; "
        "coût par jalon : tokens des seuls projets à jalon. Coût d’une heure : tokens pour une heure de travail effectif de Claude. "
        "Consultation : un lancement de l’agent bibliothécaire. Rien n’est mesuré avant le "
        "2026-10-17 ; avant la première page, la base de connaissances n’existait pas."),
    "consommation": (
        "Unités : millions d’équivalents tokens d’entrée (M), jamais des dollars. Semaine close : semaine ISO "
        "entièrement écoulée à la date d’arrêt des données. Fenêtre active : les quatre dernières semaines closes ; "
        "le Pareto la classe, le cumul ne vient qu’en second. Vert veut dire « rien d’anormal détectable », pas "
        "« bon ». Tirets : semaine partielle, ou médiane de référence. Clic droit sur un projet, puis Extraire : "
        "page Détail."),
    "controle": (
        "Base : les jalons clos passés par l’évaluateur de jalon. Trois issues : validé du premier coup, validé "
        "après correction, tranché par Sébastien. Un contrôle sain refuse assez pour prouver qu’il détecte, et ses "
        "refus se règlent surtout par une correction. Le feu juge l’écart à la cible selon l’effectif (loi binomiale "
        "exacte) : vert veut dire « rien d’anormal détectable ». Clic droit sur un projet, puis Extraire : page Détail."),
    "barrieres": (
        "Demande : la barrière demande une confirmation ; bloque : elle arrête l’action ; signale : elle avertit "
        "sans arrêter. Le feu ne juge que les demandes, rapportées aux sessions exposées : seul l’excès est une "
        "gêne (loi de Poisson exacte). Semaines partielles en clair. Clic droit sur un projet, puis Extraire : "
        "page Détail."),
    "detail": (
        "Détail d’un projet, atteint par clic droit sur un projet d’une page thème, puis Extraire. Les cartes "
        "portent sur ce projet seul ; la fenêtre active reste celle de la date d’arrêt des données."),
}

ONGLETS = [("Vue d’ensemble", PAGE_VUE, 632, 180), ("Consommation", PAGE_CONSOMMATION, 822, 176),
           ("Contrôle", PAGE_CONTROLE, 1008, 130), ("Barrières", PAGE_BARRIERES, 1148, 140)]


# ── Gabarit commun ────────────────────────────────────────────────────────────────────────────
def navigation(page: str | None, regles: str, retour_arriere: bool = False) -> dict[str, dict]:
    v: dict[str, dict] = {}
    if retour_arriere:
        v["nav_retour"] = bouton("← Retour", "Revenir à la page précédente", action="Back", taille=13,
                                 couleur_texte=IVORY, fond=GRIS_1, alignement="center", position=(MARGE, 62, 180, 44))
    else:
        v["nav_retour"] = bouton("← Synthèse", "Revenir à la page Synthèse", cible=PAGE_SYNTHESE, taille=13,
                                 couleur_texte=IVORY, fond=GRIS_1, alignement="center", position=(MARGE, 62, 180, 44))
        for libelle, cible, x, w in ONGLETS:
            actif = cible == page
            v[f"nav_{cible}"] = bouton(libelle, f"Aller à la page {libelle}", cible=cible, taille=12,
                                       couleur_texte=SLATE if actif else GRIS_TEXTE, fond=IVORY if actif else None,
                                       alignement="center", position=(x, 62, w, 44))
    v["nav_regles"] = bouton("ⓘ  Règles de lecture", "Règles de lecture de la page (info-bulle)", taille=13,
                             couleur_texte=IVORY, fond=GRIS_1, alignement="center", infobulle=regles,
                             position=(1672, 62, 200, 44))
    return v


def entete(cle: str | None, titre_table: str = "Synthèse", titre_mesure: str = "Réponse") -> dict[str, dict]:
    """Feu de la tuile, robot, titre lié à une mesure (deux lignes au plus)."""
    v: dict[str, dict] = {}
    f = [filtre_egal(f"entete/{cle}", "Synthèse", "Tuile", cle)] if cle else []
    if cle:
        v["entete_feu"] = image_mesure("Synthèse", "Badge du feu", "Feu de la page et statut en mots",
                                       position=(MARGE, 122, 386, 28), filtres=f)
    v["entete_robot"] = image_mesure("Repère", "Robot Claude Code", "Robot du terminal de Claude Code",
                                     position=(MARGE, 168, 64, 40))
    v["entete_titre"] = carte_texte(titre_table, titre_mesure, "Titre de la page : la réponse à sa question", 20,
                                    IVORY, gras=True, police=POLICE_CONSOLE, position=(MARGE + 80, 160, 1744, 92),
                                    filtres=f)
    return v


def cartes(noms: list[str]) -> dict[str, dict]:
    return {f"carte_{i}": image_mesure(I, n, f"Carte d'indicateur : {n.removeprefix('Carte ')}",
                                       position=(MARGE + i * (CARTE_L + ECART), CARTES_Y, CARTE_L, CARTE_H))
            for i, n in enumerate(noms)}


def bloc(nom: str, x: int, y: int, w: int, h: int, titre: str | None = None,
         titre_mesure: tuple[str, str] | None = None) -> dict[str, dict]:
    """Fond de bloc (gris chaud) et son titre : texte statique sans chiffre, ou mesure."""
    v = {f"{nom}_fond": forme(GRIS_1, f"Fond du bloc {nom}", position=(x, y, w, h))}
    if titre:
        v[f"{nom}_titre"] = zone_texte([(titre, 19, IVORY, True, POLICE)], f"Titre du bloc {nom}",
                                       position=(x + 18, y + 10, w - 36, 36))
    if titre_mesure:
        v[f"{nom}_titre"] = carte_texte(titre_mesure[0], titre_mesure[1], f"Titre du bloc {nom}", 14, IVORY, gras=True,
                                        position=(x + 24, y + 16, w - 48, 30))
    return v


def legende(nom: str, texte_: str, x: int, y: int, w: int) -> dict[str, dict]:
    return {nom: zone_texte([(texte_, 14, GRIS_TEXTE, False, POLICE)], f"Légende : {nom}", position=(x, y, w, 30))}


def page_theme(cle: str, page: str, chemin: str, noms_cartes: list[str]) -> dict[str, dict]:
    v = barre_console(chemin)
    v.update(navigation(page, REGLES[cle]))
    v.update(entete(cle))
    v.update(cartes(noms_cartes))
    return v


# ── Page Vue d'ensemble (décrit toute la période, sans feu) ────────────────────────────────────
def etiquettes(precision: int, hexa: str = IVORY) -> list[dict]:
    """Étiquettes de données claires. `precision` est gardé pour la lisibilité des appels, mais
    n'est pas écrit : le format de la mesure (unité comprise, jalon 6) décide des décimales."""
    del precision
    return [{"properties": {"show": lit("true"), "color": couleur(hexa), "fontSize": lit("12D"),
                            "fontFamily": texte_lit(POLICE), "labelDisplayUnits": lit("1D")}}]


def vue_ensemble() -> dict[str, dict]:
    v = barre_console("vue-ensemble")
    v.update(navigation(PAGE_VUE, REGLES["vue"]))
    v["entete_date"] = carte_texte("Repère", "Date d'arrêt (texte)", "Date d'arrêt des données", 11, GRIS_TEXTE,
                                   position=(MARGE, 122, 700, 28))
    v.update(entete(None, titre_table="Portrait", titre_mesure="Phrase du portrait"))
    v.update(cartes(["Carte consommation cumulée", "Carte session typique", "Carte semaine typique",
                     "Carte base de connaissances"]))
    PS, PE = "Portrait par semaine", "Portrait par élément"
    x, y, w, h1 = MARGE, ZONE_Y, GAUCHE_L, 380
    # Rendement (jalon 6) : un graphique combiné, cinq vues au choix par un segment lié à une table
    # sans relation ; les mesures lisent la vue choisie et laissent vides les séries hors de la vue.
    # Les deux axes restent visibles : masqué, l'axe secondaire ramène les lignes sur l'échelle des
    # barres et la pente des jalons disparaît. Légende : image (Indicateurs), pas la légende native.
    v.update(bloc("cumul", x, y, w, h1, titre="Ce que la consommation livre"))
    v["cumul_vue"] = segment("Vue du rendement", "Vue", "Cumul", "Choix de la vue du graphique de rendement",
                             position=(x + w - 800, y + 10, 782, 40))
    v["cumul_sous_titre"] = carte_texte(PS, "Sous-titre du rendement", "Sous-titre du rendement : la question de la vue choisie",
                                        12, GRIS_CLAIR, position=(x + 18, y + 54, w - 36, 28))
    series = [("Jalons du rendement", SKY, False), ("Part des tokens", CLAY, False), ("Part des jalons", SKY, False),
              ("Coût par jalon cumulé", OAT, False), ("Coût par jalon de la semaine", GRIS_MOYEN, True),
              ("Coût d'une heure", OAT, False)]
    v["cumul_graphique"] = graphique(
        "lineClusteredColumnComboChart",
        {"Category": [colonne(PS, "Semaine du rendement")], "Y": [mesure(PS, "Consommation du rendement")],
         "Y2": [mesure(PS, n) for n, _, _ in series]},
        "Tokens consommés et jalons livrés par semaine ISO, selon la vue choisie : cumul, croissance, "
        "semaine par semaine, coût par jalon ou coût d'une heure ; la semaine en cours est marquée",
        tri=(colonne(PS, "Semaine du rendement"), "Ascending"),
        objets={
            "dataPoint": [{"properties": {"fill": couleur(CLAY)}}]
                         + [{"properties": {"fill": couleur(t)}, "selector": {"metadata": f"{PS}.{n}"}} for n, t, _ in series],
            "lineStyles": [{"properties": {"strokeWidth": lit("3D"), "showMarker": lit("true")}}]
                          + [{"properties": {"lineStyle": texte_lit("dashed"), "strokeWidth": lit("2D")},
                              "selector": {"metadata": f"{PS}.{n}"}} for n, _, pointilles in series if pointilles],
            "valueAxis": [{"properties": {"show": lit("true"), "secShow": lit("true"), "gridlineShow": lit("false"),
                                          "labelColor": couleur(GRIS_TEXTE), "fontSize": lit("11D"),
                                          "showAxisTitle": lit("false"), "secLabelColor": couleur(GRIS_TEXTE),
                                          "secFontSize": lit("11D"), "secShowAxisTitle": lit("false"),
                                          "start": lit("0D"), "secStart": lit("0D")}}],
            # Sans labelPrecision : chaque série garde le format de sa mesure, unité comprise.
            "labels": [{"properties": {"show": lit("true"), "color": couleur(IVORY), "fontSize": lit("12D"),
                                       "fontFamily": texte_lit(POLICE), "labelDisplayUnits": lit("1D")}}],
        },
        position=(x + 12, y + 86, w - 24, h1 - 132))
    v["cumul_legende"] = image_mesure(I, "Légende du rendement", "Légende du graphique de rendement : séries de la vue choisie",
                                      position=(x + 18, y + h1 - 40, w - 36, 30))
    y2 = y + h1 + ECART
    h2 = ZONE_BAS - y2
    v.update(bloc("base", x, y2, w, h2, titre="Base de connaissances, par semaine : écrite et consultée"))
    v["base_graphique"] = graphique(
        "clusteredColumnChart",
        {"Category": [colonne(PS, "Semaine")], "Y": [mesure(PS, "Pages créées"), mesure(PS, "Consultations")]},
        "Pages créées dans la base de connaissances et consultations par le bibliothécaire, par semaine ISO",
        tri=(colonne(PS, "Semaine"), "Ascending"), legende=True,
        objets={"dataPoint": [{"properties": {"fill": couleur(CLAY)}, "selector": {"metadata": f"{PS}.Pages créées"}},
                              {"properties": {"fill": couleur(SKY)}, "selector": {"metadata": f"{PS}.Consultations"}}],
                "labels": etiquettes(0)},
        position=(x + 12, y2 + 48, w - 24, h2 - 58))
    x, w = DROITE_X, DROITE_L
    h = (ZONE_BAS - ZONE_Y - ECART) // 2
    for i, (nom, axe, titre, alt, teinte, dec, valeur) in enumerate([
            ("agents", "Sous-agents", "Sous-agents, depuis le début de la mesure (M)",
             "Types de sous-agents par consommation sur toute la période, les cinq premiers", CLAY, 1, "Cinq premiers"),
            ("skills", "Skills", "Skills, depuis le début de la mesure (appels)",
             "Skills par nombre d'appels sur toute la période, les cinq premiers", SKY, 0, "Cinq premiers en appels")]):
        yi = ZONE_Y + i * (h + ECART)
        v.update(bloc(nom, x, yi, w, h, titre=titre))
        v[f"{nom}_graphique"] = graphique(
            "clusteredBarChart", {"Category": [colonne(PE, "Élément")], "Y": [mesure(PE, valeur)]}, alt,
            tri=(mesure(PE, valeur), "Descending"),
            objets={"dataPoint": [{"properties": {"fill": couleur(teinte)}}], "labels": etiquettes(dec)},
            position=(x + 12, yi + 50, w - 24, h - 60), filtres=[filtre_egal(f"vue/{nom}", PE, "Axe", axe)])
    return v


# ── Page Consommation ─────────────────────────────────────────────────────────────────────────
def consommation() -> dict[str, dict]:
    v = page_theme("consommation", PAGE_CONSOMMATION, "consommation", [
        "Carte consommation de la semaine close", "Carte fenêtre active", "Carte part des sous-agents",
        "Carte projets à 80 %"])
    P = "Pareto de la fenêtre"
    x, y, w, h = MARGE, ZONE_Y, GAUCHE_L, ZONE_BAS - ZONE_Y
    v.update(bloc("pareto", x, y, w, h, titre="Qui consomme en ce moment ? Pareto sur la fenêtre active"))
    v["pareto_sous_titre"] = carte_texte(P, "Sous-titre du Pareto", "Sous-titre du Pareto : axe et fenêtre", 11,
                                         GRIS_TEXTE, position=(x + 18, y + 48, 760, 26))
    v["pareto_axe"] = segment(P, "Axe", "Projets", "Choix de l'axe du Pareto", position=(x + w - 560, y + 14, 542, 40))
    v["pareto_graphique"] = graphique(
        "lineClusteredColumnComboChart",
        {"Category": [colonne(P, "Libellé")], "Y": [mesure(P, "Valeur sur la fenêtre")],
         "Y2": [mesure(P, "Part cumulée (Pareto)"), mesure(P, "Seuil des 80 %")]},
        "Pareto de la fenêtre active : barres de consommation ou d'appels, ligne de part cumulée, seuil en tirets",
        tri=(mesure(P, "Valeur sur la fenêtre"), "Descending"),
        objets={
            "dataPoint": [{"properties": {"fill": couleur_mesure(I, "Couleur du Pareto")},
                           "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}},
                          {"properties": {"fill": couleur(OAT)}, "selector": {"metadata": f"{P}.Part cumulée (Pareto)"}},
                          {"properties": {"fill": couleur(GRIS_MOYEN)}, "selector": {"metadata": f"{P}.Seuil des 80 %"}}],
            "lineStyles": [{"properties": {"strokeWidth": lit("2D"), "showMarker": lit("false")}},
                           {"properties": {"lineStyle": texte_lit("dashed"), "strokeWidth": lit("1D")},
                            "selector": {"metadata": f"{P}.Seuil des 80 %"}}],
            "valueAxis": [{"properties": {"show": lit("false"), "secShow": lit("false"), "gridlineShow": lit("false"),
                                          "secStart": lit("0D"), "secEnd": lit("1D")}}],
            "labels": [{"properties": {"show": lit("true"), "color": couleur(IVORY), "fontSize": lit("12D"),
                                       "fontFamily": texte_lit(POLICE), "labelPrecision": lit("1L")}},
                       {"properties": {"showSeries": lit("false")}, "selector": {"metadata": f"{P}.Part cumulée (Pareto)"}},
                       {"properties": {"showSeries": lit("false")}, "selector": {"metadata": f"{P}.Seuil des 80 %"}}],
        },
        position=(x + 12, y + 84, w - 24, h - 130))
    v.update(legende("pareto_legende", "Barres : consommation (M) ou appels de skills · ligne claire : part cumulée · "
                     "tirets : seuil du Pareto · barres foncées : au-delà du seuil", x + 18, y + h - 42, w - 36))

    x, w = DROITE_X, DROITE_L
    h1 = 330
    v.update(bloc("courbe", x, y, w, h1, titre="Consommation par semaine"))
    v["courbe_image"] = image_mesure(I, "Courbe de consommation", "Consommation par semaine et médiane de référence",
                                     position=(x + 16, y + 50, 568, 250))
    v.update(legende("courbe_legende", "Tirets gris : médiane de référence · tirets orangés : semaine partielle",
                     x + 18, y + h1 - 34, w - 36))
    y2 = y + h1 + ECART
    h2 = ZONE_BAS - y2
    v.update(bloc("cumul", x, y2, w, h2, titre_mesure=(I, "Titre du cumul")))
    v["cumul_graphique"] = graphique(
        "clusteredBarChart",
        {"Category": [colonne("Projet", "Nom affiché")], "Y": [mesure("Coût des sessions", "Coût total")]},
        "Cumul de consommation par projet depuis le début de la mesure, les trois premiers ; source de l'extraction",
        tri=(mesure("Coût des sessions", "Coût total"), "Descending"),
        objets={"dataPoint": [{"properties": {"fill": couleur(GRIS_MOYEN)}}], "labels": [{"properties": {"show": lit("true"), "color": couleur(IVORY), "fontSize": lit("12D"),
                                            "fontFamily": texte_lit(POLICE), "labelPrecision": lit("1L"),
                                            "labelDisplayUnits": lit("1D")}}]},
        position=(x + 12, y2 + 52, w - 24, h2 - 96),
        filtres=[filtre_premiers("Projet", "Nom affiché", "Coût des sessions", "Coût total", 3)])
    v.update(legende("cumul_legende", "Le Pareto suit l’activité récente, pas l’histoire · clic droit, puis Extraire",
                     x + 18, y2 + h2 - 40, w - 36))
    return v


# ── Page Contrôle ─────────────────────────────────────────────────────────────────────────────
def objets_issues() -> dict:
    return {"dataPoint": [couleur_serie("Contrats", "Issue", nom, c) for nom, c in ISSUES],
            "labels": [{"properties": {"show": lit("true"), "color": couleur(SLATE), "fontSize": lit("12D"),
                                       "fontFamily": texte_lit(POLICE)}}]}


def controle() -> dict[str, dict]:
    v = page_theme("controle", PAGE_CONTROLE, "controle", [
        "Carte jalons contrôlés", "Carte validés du premier coup", "Carte validés après correction",
        "Carte tranchés par Sébastien"])
    issues = [n for n, _ in ISSUES]
    x, y, w, h = MARGE, ZONE_Y, GAUCHE_L, ZONE_BAS - ZONE_Y
    v.update(bloc("projets", x, y, w, h, titre="Issues des jalons, par projet"))
    v["projets_graphique"] = graphique(
        "barChart",
        {"Category": [colonne("Projet", "Nom affiché")], "Y": [mesure("Contrats", "Nombre de contrats")],
         "Series": [colonne("Contrats", "Issue")]},
        "Jalons contrôlés par projet, empilés par issue ; source de l'extraction",
        tri=(mesure("Contrats", "Nombre de contrats"), "Descending"), legende=True, objets=objets_issues(),
        position=(x + 12, y + 56, w - 24, h - 104), filtres=[filtre_dans("Contrats", "Issue", issues)])
    v.update(legende("projets_legende", "Clic droit sur un projet, puis Extraire : détail du projet",
                     x + 18, y + h - 42, w - 36))

    x, w = DROITE_X, DROITE_L
    h1 = 300
    v.update(bloc("repartition", x, y, w, h1, titre="Répartition des issues et cible"))
    v["repartition_image"] = image_mesure("Synthèse", "Graphique de la tuile", "Répartition des issues et cible du premier coup",
                                          position=(x + 24, y + 48, 386, 250),
                                          filtres=[filtre_egal("controle/repartition", "Synthèse", "Tuile", "controle")])
    y2 = y + h1 + ECART
    h2 = ZONE_BAS - y2
    v.update(bloc("semaines", x, y2, w, h2, titre="Issues par semaine d’ouverture du jalon"))
    v["semaines_graphique"] = graphique(
        "columnChart",
        {"Category": [colonne("Contrats", "Semaine d'ouverture")], "Y": [mesure("Contrats", "Nombre de contrats")],
         "Series": [colonne("Contrats", "Issue")]},
        "Jalons contrôlés par semaine d'ouverture, empilés par issue",
        tri=(colonne("Contrats", "Semaine d'ouverture"), "Ascending"), objets=objets_issues(),
        position=(x + 12, y2 + 52, w - 24, h2 - 64), filtres=[filtre_dans("Contrats", "Issue", issues)])
    return v


# ── Page Barrières ────────────────────────────────────────────────────────────────────────────
def barrieres() -> dict[str, dict]:
    v = page_theme("barrieres", PAGE_BARRIERES, "barrieres", [
        "Carte demandes de confirmation", "Carte actions bloquées", "Carte signalements sans arrêt",
        "Carte barrières jamais déclenchées"])
    x, y, w, h = MARGE, ZONE_Y, GAUCHE_L, ZONE_BAS - ZONE_Y
    v.update(bloc("hooks", x, y, w, h, titre="Déclenchements pour dix sessions, par barrière"))
    v.update(legende("hooks_legende", "Tirets : cible des demandes de confirmation ; seules les demandes sont jugées",
                     x + 18, y + 48, w - 36))
    v["hooks_image"] = image_mesure(I, "Barres des barrières", "Déclenchements pour dix sessions par hook, cible en tirets",
                                    position=(x + 24, y + 100, 1152, 440))

    x, w = DROITE_X, DROITE_L
    h1 = 330
    v.update(bloc("semaines", x, y, w, h1, titre="Demandes pour dix sessions, par semaine"))
    v["semaines_image"] = image_mesure(I, "Colonnes des demandes", "Demandes pour dix sessions par semaine, cible en tirets",
                                       position=(x + 16, y + 50, 568, 250))
    v.update(legende("semaines_legende", "Semaines partielles en clair · tirets : cible", x + 18, y + h1 - 34, w - 36))
    y2 = y + h1 + ECART
    h2 = ZONE_BAS - y2
    v.update(bloc("projets", x, y2, w, h2, titre="Demandes de confirmation, par projet"))
    v["projets_graphique"] = graphique(
        "clusteredBarChart",
        {"Category": [colonne("Projet", "Nom affiché")], "Y": [mesure("Barrières", "Événements")]},
        "Demandes de confirmation par projet, les cinq premiers ; source de l'extraction",
        tri=(mesure("Barrières", "Événements"), "Descending"),
        objets={"dataPoint": [{"properties": {"fill": couleur(CLAY)}}]},
        position=(x + 12, y2 + 52, w - 24, h2 - 96),
        filtres=[filtre_egal("barrieres/demandes", "Barrières", "Décision", "demande"),
                 filtre_premiers("Projet", "Nom affiché", "Barrières", "Événements", 5)])
    v.update(legende("projets_legende", "Clic droit sur un projet, puis Extraire : détail du projet",
                     x + 18, y2 + h2 - 40, w - 36))
    return v


# ── Page Détail (extraction sur Projet[Nom affiché]) ──────────────────────────────────────────
def detail() -> dict[str, dict]:
    v = barre_console("detail")
    v.update(navigation(None, REGLES["detail"], retour_arriere=True))
    v.update(entete(None, titre_table=I, titre_mesure="Titre du détail"))
    v.update(cartes(["Carte détail fenêtre active", "Carte détail cumul", "Carte détail jalons", "Carte détail demandes"]))
    x, y, w, h = MARGE, ZONE_Y, GAUCHE_L, ZONE_BAS - ZONE_Y
    v.update(bloc("semaines", x, y, w, h, titre="Consommation du projet, par semaine"))
    v["semaines_graphique"] = graphique(
        "clusteredColumnChart",
        {"Category": [colonne("Calendrier", "Semaine ISO")], "Y": [mesure("Coût des sessions", "Coût total")]},
        "Consommation du projet par semaine ISO", tri=(colonne("Calendrier", "Semaine ISO"), "Ascending"),
        objets={"dataPoint": [{"properties": {"fill": couleur(CLAY)}}], "labels": [{"properties": {"show": lit("true"), "color": couleur(IVORY), "fontSize": lit("12D"),
                                            "fontFamily": texte_lit(POLICE), "labelPrecision": lit("1L"),
                                            "labelDisplayUnits": lit("1D")}}]},
        position=(x + 12, y + 56, w - 24, h - 72))
    x, w = DROITE_X, DROITE_L
    h1 = 290
    v.update(bloc("jalons", x, y, w, h1, titre="Jalons du projet, par issue"))
    v["jalons_graphique"] = graphique(
        "clusteredBarChart",
        {"Category": [colonne("Contrats", "Issue")], "Y": [mesure("Contrats", "Nombre de contrats")]},
        "Jalons contrôlés du projet, par issue", tri=(colonne("Contrats", "Issue"), "Ascending"),
        objets={"dataPoint": [{"properties": {"fill": couleur(SKY)}}]},
        position=(x + 12, y + 52, w - 24, h1 - 64),
        filtres=[filtre_dans("Contrats", "Issue", [n for n, _ in ISSUES])])
    y2 = y + h1 + ECART
    h2 = ZONE_BAS - y2
    v.update(bloc("hooks", x, y2, w, h2, titre="Événements de barrière, par hook"))
    v["hooks_graphique"] = graphique(
        "clusteredBarChart",
        {"Category": [colonne("Barrières", "hook")], "Y": [mesure("Barrières", "Événements")]},
        "Événements de barrière dans les sessions du projet, par hook",
        tri=(mesure("Barrières", "Événements"), "Descending"),
        objets={"dataPoint": [{"properties": {"fill": couleur(OAT)}}]},
        position=(x + 12, y2 + 52, w - 24, h2 - 64))
    return v


def texte_lit(valeur: str) -> dict:
    """Littéral texte PBIR (apostrophes)."""
    return lit("'" + valeur.replace("'", "''") + "'")


def ecrire() -> dict[str, int]:
    pages = {
        PAGE_VUE: ("Vue d'ensemble", vue_ensemble(), None),
        PAGE_CONSOMMATION: ("Consommation", consommation(), None),
        PAGE_CONTROLE: ("Contrôle", controle(), None),
        PAGE_BARRIERES: ("Barrières", barrieres(), None),
        PAGE_DETAIL: ("Détail", detail(), page_extraction("Projet", "Nom affiché")),
    }
    for pid, (nom, visuels, extra) in pages.items():
        ecrire_page(pid, nom, visuels, extra)
    ecrire_ordre_pages()
    return {nom: len(v) for nom, v, _ in pages.values()}


if __name__ == "__main__":
    for nom, n in ecrire().items():
        print(f"Page {nom} : {n} visuels")
