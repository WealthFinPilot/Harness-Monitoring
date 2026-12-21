"""Charte « console » du rapport (jalon 4) et briques PBIR partagées par les générateurs de pages.

La maquette validée (artifact privé « Maquette — Synthèse de pilotage du harness ») fait foi :
fenêtre de console en thème sombre aux couleurs d'Anthropic, barre aux trois points avec la
mention « projet personnel, non affilié à Anthropic », robot du terminal de Claude Code devant le
titre de page. Les seuls signaux colorés sont les feux ; le Clay est réservé au robot, aux liens
et aux données.

Ce module ne contient aucune donnée : les nombres et les phrases viennent des mesures du modèle
(elles-mêmes lues dans les marts). Les textes écrits ici sont des libellés sans chiffre, hors dates
de règle listées dans outils/controle_rapport.py.

Pourquoi un générateur : la géométrie et les couleurs vivent à un seul endroit ; une retouche se
fait ici puis se régénère, au lieu de corriger des dizaines de visual.json à la main. Les
identifiants des visuels dérivent de leur nom logique : git ne voit que les vrais changements.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
RAPPORT = RACINE / "powerbi" / "HarnessMonitoring.Report"
PAGES = RAPPORT / "definition" / "pages"
RESSOURCES = RAPPORT / "StaticResources" / "RegisteredResources"
SCHEMA_VISUEL = ("https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
                 "visualContainer/2.9.0/schema.json")
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
LARGEUR, HAUTEUR = 1920, 1080

# ── Couleurs (Anthropic, gris chauds) ─────────────────────────────────────────────────────────
SLATE, IVORY, BLANC = "#141413", "#FAF9F5", "#FFFFFF"
GRIS_1, GRIS_2, GRIS_3 = "#1F1E1D", "#262624", "#30302E"  # fonds : fenêtre, carte, boîte d'icône
TRAIT, GRIS_MOYEN, GRIS_TEXTE, GRIS_CLAIR = "#3D3D3A", "#87867F", "#9C9A92", "#C2C0B6"
CLAY, SKY, OAT = "#D97757", "#5B9AD9", "#E3DACC"  # séries validées sur fond sombre (skill dataviz)
POINTS = ("#FF5F57", "#FEBC2E", "#28C840")  # les trois points de la barre de console
POLICE, POLICE_CONSOLE = "Segoe UI", "Consolas"

# ── Identifiants des pages (stables : les liens et les extractions les visent) ─────────────────
PAGE_SYNTHESE = "a1f0c3e5b7d9f1a3c5e7"
PAGE_VUE = "b2e4d6f8a0c2e4f6a8b0"
PAGE_CONSOMMATION = "6583580f525f4dbbb8e0"
PAGE_CONTROLE = "ca8bcb3cd52c02583523"
PAGE_BARRIERES = "1ab9b92d23583153e756"
PAGE_DETAIL = "d7e9f1a3c5b7d9e1f3a5"
ORDRE_PAGES = [PAGE_SYNTHESE, PAGE_VUE, PAGE_CONSOMMATION, PAGE_CONTROLE, PAGE_BARRIERES, PAGE_DETAIL]


# ── Expressions PBIR ──────────────────────────────────────────────────────────────────────────
def lit(valeur: str) -> dict:
    """Littéral PBIR : texte entre apostrophes, nombres suffixés D (décimal) ou L (entier)."""
    return {"expr": {"Literal": {"Value": valeur}}}


def texte(valeur: str) -> dict:
    """Littéral texte ; une apostrophe du texte est doublée."""
    return lit("'" + valeur.replace("'", "''") + "'")


def couleur(hexa: str) -> dict:
    """Remplissage uni en hexadécimal littéral."""
    return {"solid": {"color": lit(f"'{hexa}'")}}


def couleur_mesure(table: str, nom: str) -> dict:
    """Remplissage piloté par une mesure qui rend un code couleur (mise en forme « fx »)."""
    return {"solid": {"color": {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": table}},
                                                     "Property": nom}}}}}


def mesure(table: str, nom: str) -> dict:
    """Projection d'une mesure du modèle."""
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}


def colonne(table: str, nom: str) -> dict:
    """Projection d'une colonne du modèle."""
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}


def identifiant(nom: str) -> str:
    """Identifiant PBIR de 20 caractères hexadécimaux, dérivé du nom logique (stable)."""
    return hashlib.sha256(f"harness-monitoring/{nom}".encode()).hexdigest()[:20]


def filtre_egal(nom: str, table: str, col: str, valeur: str) -> dict:
    """Filtre de visuel « colonne = valeur », masqué et verrouillé pour le lecteur."""
    return {"name": "Filter" + identifiant(f"filtre/{nom}")[:20],
            "field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}},
            "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}],
                           "Values": [[{"Literal": {"Value": "'" + valeur.replace("'", "''") + "'"}}]]}}}]},
            "howCreated": "User", "isHiddenInViewMode": True, "isLockedInViewMode": True}


# ── Habillage du conteneur ────────────────────────────────────────────────────────────────────
def conteneur(texte_alt: str, fond: str | dict | None = None, titre: str | None = None,
              infobulle: str | None = None, marge: int = 0) -> dict:
    """Conteneur sans bordure ni en-tête ; fond transparent, uni ou piloté par une mesure."""
    vco: dict = {
        "border": [{"properties": {"show": lit("false")}}],
        "subTitle": [{"properties": {"show": lit("false")}}],
        "visualHeader": [{"properties": {"show": lit("false")}}],
        "padding": [{"properties": {k: lit(f"{marge}D") for k in ("top", "bottom", "left", "right")}}],
        "general": [{"properties": {"altText": texte(texte_alt)}}],
        "dropShadow": [{"properties": {"show": lit("false")}}],
    }
    if fond is None:
        vco["background"] = [{"properties": {"show": lit("false")}}]
    else:
        vco["background"] = [{"properties": {"show": lit("true"), "transparency": lit("0D"),
                                             "color": couleur(fond) if isinstance(fond, str) else fond}}]
    if titre:
        vco["title"] = [{"properties": {"show": lit("true"), "text": texte(titre), "fontSize": lit("13D"),
                                        "fontColor": couleur(GRIS_CLAIR), "fontFamily": texte(POLICE)}}]
    else:
        vco["title"] = [{"properties": {"show": lit("false")}}]
    if infobulle:
        vco["visualTooltip"] = [{"properties": {"show": lit("true"), "type": lit("'Default'")}}]
    return vco


# ── Briques de visuels ────────────────────────────────────────────────────────────────────────
def image_mesure(table: str, nom: str, texte_alt: str, ajustement: str = "Fit", **reste) -> dict:
    """Image SVG calculée par une mesure ImageUrl (dataCategory ImageUrl dans le modèle)."""
    return {"visualType": "image",
            "objects": {"image": [{"properties": {
                "sourceType": lit("'imageData'"),
                "sourceField": {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}}},
                "fit": lit(f"'{ajustement}'")}}]},
            "vco": conteneur(texte_alt), **reste}


def carte_texte(table: str, nom: str, texte_alt: str, taille: float, couleur_texte: str = IVORY,
                gras: bool = False, police: str = POLICE, alignement: str = "left",
                fond: str | dict | None = None, marge: int = 0, **reste) -> dict:
    """Texte d'une mesure, à retour à la ligne : carte sans étiquette ni cadre, alignée à gauche."""
    defaut = {"id": "default"}
    return {"visualType": "cardVisual",
            "query": {"queryState": {"Data": {"projections": [mesure(table, nom)]}}},
            "objects": {
                "value": [{"properties": {"fontSize": lit(f"{taille}D"), "fontColor": couleur(couleur_texte),
                                          "bold": lit("true" if gras else "false"), "fontFamily": texte(police),
                                          "horizontalAlignment": texte(alignement), "textWrap": lit("true")},
                           "selector": defaut}],
                "label": [{"properties": {"show": lit("false")}, "selector": defaut}],
                "outline": [{"properties": {"show": lit("false")}, "selector": defaut}],
                # Desktop ignore show=false sur le fond de la carte : seule la transparence l'efface
                # (vérifié par une couleur témoin le 2026-12-05).
                "fillCustom": [{"properties": {"show": lit("true"), "transparency": lit("100D")},
                                "selector": defaut}],
                # Marge interne de la carte (~12 px par côté par défaut) : c'est elle qui tronquait
                # les textes par « … » avant le retour à la ligne.
                "padding": [{"properties": {"paddingSelection": texte("Custom"), "topMargin": lit("0L"),
                                            "bottomMargin": lit("0L"), "leftMargin": lit("0L"),
                                            "rightMargin": lit("0L")},
                             "selector": defaut}],
                # Sans fond ni marge propres à la carte : le texte occupe tout le visuel, le fond
                # éventuel est celui du conteneur (VCO).
                "layout": [{"properties": {"paddingUniform": lit("0L"), "alignment": texte("top"),
                                           "backgroundShow": lit("false"), "cellPadding": lit("0L"),
                                           "leftOuterMargin": lit("0L"), "rightOuterMargin": lit("0L"),
                                           "topOuterMargin": lit("0L"), "bottomOuterMargin": lit("0L")},
                            "selector": defaut}],
                "cardCalloutArea": [{"properties": {"paddingUniform": lit("0L"),
                                                    "backgroundTransparency": lit("100D")},
                                     "selector": defaut}],
            },
            "vco": conteneur(texte_alt, fond=fond, marge=marge), **reste}


def zone_texte(lignes: list[tuple[str, float, str, bool, str]], texte_alt: str, **reste) -> dict:
    """Zone de texte statique : (texte, taille px, couleur, gras, police). Aucun chiffre en dur."""
    paragraphes = [{"textRuns": [{"value": t, "textStyle": {
        "fontFamily": p, "fontSize": f"{taille}px", "color": c, **({"fontWeight": "bold"} if g else {})}}],
        "horizontalTextAlignment": "left"} for t, taille, c, g, p in lignes]
    return {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paragraphes}}]},
            "vco": conteneur(texte_alt), **reste}


def forme(remplissage: str, texte_alt: str, arrondi: int = 0, **reste) -> dict:
    """Rectangle plein (fonds, filets)."""
    return {"visualType": "shape",
            "objects": {"shape": [{"properties": {"tileShape": lit("'rectangleRounded'" if arrondi else "'rectangle'"),
                                                  **({"roundEdge": lit(f"{arrondi}L")} if arrondi else {})}}],
                        "fill": [{"properties": {"show": lit("true"), "fillColor": couleur(remplissage),
                                                 "transparency": lit("0D")}, "selector": {"id": "default"}}],
                        "outline": [{"properties": {"show": lit("false")}}]},
            "vco": conteneur(texte_alt), **reste}


def bouton(libelle: str, texte_alt: str, cible: str | None = None, action: str = "PageNavigation",
           taille: float = 12, couleur_texte: str = CLAY, fond: str | None = None,
           icone: str | None = None, alignement: str = "left", infobulle: str | None = None,
           marge_gauche: int = 0, **reste) -> dict:
    """Bouton de navigation (PageNavigation, Back, Drillthrough) ou bouton d'information.

    Avec « infobulle » : bouton de navigation sans destination, donc inactif ; son info-bulle
    d'état inactif porte le texte (règles de lecture « ⓘ »). Le style de l'état inactif recopie
    celui de l'état par défaut, sinon Desktop le grise."""
    etats = [{"id": "default"}] + ([{"id": "disabled"}] if infobulle else [])
    style = {"text": texte(libelle), "fontSize": lit(f"{taille}D"), "fontColor": couleur(couleur_texte),
             "fontFamily": texte(POLICE), "bold": lit("true"),
             "horizontalAlignment": texte(alignement), "leftMargin": lit(f"{marge_gauche}L")}
    objets = {
        "text": [{"properties": {"show": lit("true")}}] + [{"properties": style, "selector": e} for e in etats],
        "icon": [{"properties": {"show": lit("true" if icone else "false")}}],
        "fill": [{"properties": {"show": lit("true" if fond else "false")}}],
        "outline": [{"properties": {"show": lit("false")}}],
    }
    if icone:
        objets["icon"].append({"properties": {"shapeType": texte(icone), "lineColor": couleur(couleur_texte),
                                              "placement": texte("left")}, "selector": etats[0]})
    if fond:
        objets["fill"] += [{"properties": {"fillColor": couleur(fond), "transparency": lit("0D")}, "selector": e}
                           for e in etats]
        objets["shape"] = [{"properties": {"tileShape": lit("'rectangleRounded'"), "roundEdge": lit("8L")}}]
    vco = conteneur(texte_alt)
    lien = {"show": lit("true"), "type": texte(action)}
    if cible and action == "PageNavigation":
        lien["navigationSection"] = texte(cible)
    if cible and action == "Drillthrough":
        lien["drillthroughSection"] = texte(cible)
    if infobulle:
        lien = {"show": lit("true"), "type": texte("PageNavigation"), "disabledTooltip": texte(infobulle)}
    if action == "None":
        lien = {"show": lit("false")}
    vco["visualLink"] = [{"properties": lien}]
    return {"visualType": "actionButton", "objects": objets, "vco": vco, **reste}


# ── Visuels natifs ────────────────────────────────────────────────────────────────────────────
def champ_colonne(table: str, col: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def couleur_serie(table: str, col: str, valeur: str, hexa: str) -> dict:
    """Couleur d'une série (légende) désignée par sa valeur."""
    return {"properties": {"fill": couleur(hexa)},
            "selector": {"data": [{"scopeId": {"Comparison": {
                "ComparisonKind": 0, "Left": champ_colonne(table, col),
                "Right": {"Literal": {"Value": "'" + valeur.replace("'", "''") + "'"}}}}}]}}


def graphique(type_visuel: str, roles: dict[str, list[dict]], texte_alt: str, tri: tuple[dict, str] | None = None,
              legende: bool = False, axe_valeurs: bool = False, etiquettes: bool = True,
              objets: dict | None = None, **reste) -> dict:
    """Graphique natif en thème sombre : axes discrets, étiquettes de données claires, sans
    quadrillage. roles = {"Category": [colonne(...)], "Y": [mesure(...)], "Series": [...]}."""
    query: dict = {"queryState": {role: {"projections": p} for role, p in roles.items()}}
    if tri:
        query["sortDefinition"] = {"sort": [{"field": tri[0]["field"], "direction": tri[1]}], "isDefaultSort": True}
    o = {
        "categoryAxis": [{"properties": {"labelColor": couleur(GRIS_CLAIR), "fontSize": lit("12D"),
                                         "fontFamily": texte(POLICE), "showAxisTitle": lit("false"),
                                         "gridlineShow": lit("false")}}],
        "valueAxis": [{"properties": {"show": lit("true" if axe_valeurs else "false"), "labelColor": couleur(GRIS_TEXTE),
                                      "fontSize": lit("11D"), "showAxisTitle": lit("false"),
                                      "gridlineShow": lit("false")}}],
        "labels": [{"properties": {"show": lit("true" if etiquettes else "false"), "color": couleur(IVORY),
                                   "fontSize": lit("12D"), "fontFamily": texte(POLICE)}}],
        "legend": [{"properties": {"show": lit("true" if legende else "false"), "position": texte("Top"),
                                   "showTitle": lit("false"), "labelColor": couleur(GRIS_CLAIR),
                                   "fontSize": lit("12D"), "fontFamily": texte(POLICE)}}],
    }
    o.update(objets or {})
    return {"visualType": type_visuel, "query": query, "objects": o, "vco": conteneur(texte_alt), **reste}


def segment(table: str, col: str, valeur: str, texte_alt: str, **reste) -> dict:
    """Segment en boutons horizontaux, une seule valeur sélectionnée à la fois (valeur imposée à
    l'ouverture)."""
    filtre = {"filter": {"Version": 2, "From": [{"Name": "s", "Entity": table, "Type": 0}],
                         "Where": [{"Condition": {"In": {
                             "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": col}}],
                             "Values": [[{"Literal": {"Value": "'" + valeur + "'"}}]]}}}]}}
    return {"visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [colonne(table, col)]}}},
            "objects": {
                "data": [{"properties": {"mode": texte("Basic")}}],
                "selection": [{"properties": {"singleSelect": lit("true"), "strictSingleSelect": lit("true"),
                                              "selectAllCheckboxEnabled": lit("false")}}],
                "header": [{"properties": {"show": lit("false")}}],
                "items": [{"properties": {"fontColor": couleur(IVORY), "background": couleur(GRIS_3),
                                          "textSize": lit("12D"), "fontFamily": texte(POLICE)}}],
                # Orientation 1 = tuiles horizontales (boutons côte à côte).
                "general": [{"properties": {"filter": filtre, "orientation": lit("1D")}}],
            },
            "vco": conteneur(texte_alt), **reste}


def filtre_premiers(table: str, col: str, table_mesure: str, nom_mesure: str, n: int) -> dict:
    """Filtre de visuel Top N : les n valeurs de table[col] les plus fortes selon une mesure."""
    return {"name": "FilterTop", "field": champ_colonne(table, col), "type": "TopN",
            "filter": {"Version": 2, "From": [
                {"Name": "subquery", "Type": 2, "Expression": {"Subquery": {"Query": {
                    "Version": 2,
                    "From": [{"Name": "t", "Entity": table, "Type": 0}, {"Name": "m", "Entity": table_mesure, "Type": 0}],
                    "Select": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}, "Name": "field"}],
                    "OrderBy": [{"Direction": 2, "Expression": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}},
                                                                            "Property": nom_mesure}}}],
                    "Top": n}}}},
                {"Name": "t", "Entity": table, "Type": 0}],
                "Where": [{"Condition": {"In": {
                    "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}],
                    "Table": {"SourceRef": {"Source": "subquery"}}}}}]},
            "howCreated": "User", "isHiddenInViewMode": True, "isLockedInViewMode": True}


def filtre_dans(table: str, col: str, valeurs: list[str]) -> dict:
    """Filtre de visuel « colonne dans la liste », masqué et verrouillé."""
    return {"name": "FilterIn", "field": champ_colonne(table, col), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}],
                           "Values": [[{"Literal": {"Value": "'" + v.replace("'", "''") + "'"}}] for v in valeurs]}}}]},
            "howCreated": "User", "isHiddenInViewMode": True, "isLockedInViewMode": True}


def page_extraction(table: str, col: str) -> dict:
    """Champs de page.json d'une page d'extraction (drill-through) sur table[col], masquée en
    lecture : on n'y arrive que par clic droit › Extraire."""
    fid = "Filter" + identifiant(f"extraction/{table}/{col}")
    champ = champ_colonne(table, col)
    return {"filterConfig": {"filters": [{"name": fid, "field": champ, "type": "Categorical",
                                          "howCreated": "Drillthrough"}]},
            "pageBinding": {"name": "Pod", "type": "Drillthrough",
                            "parameters": [{"name": "Param_" + fid, "boundFilter": fid, "fieldExpr": champ}]},
            "visibility": "HiddenInViewMode"}


def barre_console(chemin: str) -> dict[str, dict]:
    """Barre de titre de la fenêtre de console : trois points, chemin, mention de non-affiliation."""
    v = {"console_barre": forme(GRIS_1, "Barre de la fenêtre de console", position=(0, 0, LARGEUR, 46))}
    v["console_filet"] = forme(TRAIT, "Filet sous la barre de console", position=(0, 46, LARGEUR, 1))
    v["console_points"] = image_mesure("Repère", "Trois points de console", "Trois points de fenêtre",
                                       ajustement="Normal", position=(16, 13, 64, 20))
    v["console_chemin"] = zone_texte([(f"~/harness-monitoring › {chemin}", 15, GRIS_TEXTE, False, POLICE_CONSOLE)],
                                     "Chemin de la page dans la console", position=(760, 4, 400, 40))
    v["console_mention"] = zone_texte([("projet personnel, non affilié à Anthropic", 14, GRIS_MOYEN, False, POLICE)],
                                      "Mention de non-affiliation", position=(1560, 5, 344, 40))
    return v


# ── Écriture ──────────────────────────────────────────────────────────────────────────────────
def ecrire_page(page_id: str, nom_affiche: str, visuels: dict[str, dict], page_extra: dict | None = None) -> None:
    """Réécrit page.json (FHD, fond Slate) et tout le dossier visuals/ de la page.

    Chaque visuel porte « position » = (x, y, largeur, hauteur) en pixels ; l'ordre du dict donne
    l'ordre d'empilement (z) et de tabulation."""
    dossier = PAGES / page_id
    dossier.mkdir(parents=True, exist_ok=True)
    page = {"$schema": SCHEMA_PAGE, "name": page_id, "displayName": nom_affiche, "displayOption": "FitToPage",
            "height": HAUTEUR, "width": LARGEUR,
            "objects": {"background": [{"properties": {"color": couleur(SLATE), "transparency": lit("0D")}}],
                        "outspace": [{"properties": {"color": couleur(SLATE)}}]},
            **(page_extra or {})}
    (dossier / "page.json").write_text(json.dumps(page, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.rmtree(dossier / "visuals", ignore_errors=True)
    for rang, (nom, d) in enumerate(visuels.items(), start=1):
        vid = identifiant(f"{page_id}/{nom}")
        x, y, w, h = d["position"]
        corps: dict = {"visualType": d["visualType"]}
        for cle in ("query", "objects"):
            if cle in d:
                corps[cle] = d[cle]
        corps["visualContainerObjects"] = d["vco"]
        if d["visualType"] not in ("shape", "textbox", "actionButton", "image"):
            corps["drillFilterOtherVisuals"] = True
        visuel: dict = {"$schema": SCHEMA_VISUEL, "name": vid,
                        "position": {"x": x, "y": y, "z": rang * 100, "height": h, "width": w, "tabOrder": rang * 100},
                        "visual": corps}
        if d.get("filtres"):
            # Un nom de filtre est unique dans tout le rapport : il dérive du visuel qui le porte.
            filtres = [{**f, "name": "Filter" + identifiant(f"filtre/{vid}/{i}")} for i, f in enumerate(d["filtres"])]
            visuel["filterConfig"] = {"filters": filtres}
        (dossier / "visuals" / vid).mkdir(parents=True)
        (dossier / "visuals" / vid / "visual.json").write_text(
            json.dumps(visuel, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ecrire_ordre_pages() -> None:
    """pages.json : Synthèse en premier et active ; les pages absentes du disque sont ignorées."""
    presentes = [p for p in ORDRE_PAGES if (PAGES / p / "page.json").exists()]
    meta = {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
            "pageOrder": presentes, "activePageName": PAGE_SYNTHESE}
    (PAGES / "pages.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ── Thème sombre « console » ──────────────────────────────────────────────────────────────────
NOM_THEME = "ConsoleAnthropic"


def ecrire_theme() -> str:
    """Écrit le thème JSON (fond Slate, textes Ivory, séries Clay / Sky / Oat) et l'enregistre dans
    report.json. Le nom de fichier porte un suffixe dérivé du contenu : Desktop met les thèmes en
    cache par nom, un contenu changé doit changer de nom."""
    theme = {
        "dataColors": [CLAY, SKY, OAT, GRIS_MOYEN, GRIS_CLAIR, "#B5634A", "#3F78B0", "#B8AE9F"],
        "foreground": IVORY, "firstLevelElements": IVORY, "secondLevelElements": GRIS_CLAIR,
        "thirdLevelElements": TRAIT, "fourthLevelElements": GRIS_TEXTE, "background": SLATE,
        "secondaryBackground": GRIS_3, "tableAccent": CLAY,
        "good": "#0AAC23", "neutral": "#D29922", "bad": "#DC3C3D",
        "textClasses": {
            "callout": {"fontSize": 28, "fontFace": POLICE, "color": IVORY},
            "title": {"fontSize": 11, "fontFace": POLICE, "color": GRIS_CLAIR},
            "header": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": IVORY},
            "label": {"fontSize": 10, "fontFace": POLICE, "color": IVORY},
        },
        "visualStyles": {"*": {"*": {
            "background": [{"show": False}],
            "border": [{"show": False}],
            "visualHeader": [{"show": False}],
            "dropShadow": [{"show": False}],
            "title": [{"fontColor": {"solid": {"color": GRIS_CLAIR}}, "fontFamily": POLICE}],
        }}},
    }
    corps = json.dumps(theme, ensure_ascii=False, indent=2, sort_keys=True)
    nom = f"{NOM_THEME}-{hashlib.sha256(corps.encode()).hexdigest()[:8]}.json"
    theme["name"] = nom
    RESSOURCES.mkdir(parents=True, exist_ok=True)
    for ancien in RESSOURCES.glob(f"{NOM_THEME}-*.json"):
        ancien.unlink()
    (RESSOURCES / nom).write_text(json.dumps(theme, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    chemin = RAPPORT / "definition" / "report.json"
    rapport = json.loads(chemin.read_text(encoding="utf-8"))
    base = rapport["themeCollection"]["baseTheme"]
    rapport["themeCollection"]["customTheme"] = {"name": nom, "reportVersionAtImport": base["reportVersionAtImport"],
                                                 "type": "RegisteredResources"}
    paquets = [p for p in rapport["resourcePackages"] if p["name"] != "RegisteredResources"]
    paquets.append({"name": "RegisteredResources", "type": "RegisteredResources",
                    "items": [{"name": nom, "path": nom, "type": "CustomTheme"}]})
    rapport["resourcePackages"] = paquets
    # Volet Filtres masqué en lecture : les filtres de visuel sont des réglages de construction,
    # pas des choix offerts au lecteur.
    rapport.setdefault("objects", {})["outspacePane"] = [{"properties": {
        "expanded": lit("false"), "visible": lit("false")}}]
    chemin.write_text(json.dumps(rapport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return nom
