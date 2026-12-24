"""Charte « console » du rapport (jalon 7) et briques PBIR partagées par les générateurs.

La maquette validée (jalons/maquettes/iteration-7, hors dépôt) fait foi : fenêtre de console en
thème sombre, barre aux trois points avec la date d'arrêt des données et la mention « projet
personnel, non affilié à Anthropic », onglets de page, cartes à angles droits. Le vert, l'orange et
le rouge sont réservés aux états ; l'argile à l'onglet actif, aux boutons et à l'outillage.

Ce module ne contient aucune donnée : les nombres et les phrases viennent des mesures du modèle,
elles-mêmes lues dans les marts.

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
SIGNETS = RAPPORT / "definition" / "bookmarks"
RESSOURCES = RAPPORT / "StaticResources" / "RegisteredResources"
SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
SCHEMA_VISUEL = SCHEMAS + "visualContainer/2.9.0/schema.json"
SCHEMA_PAGE = SCHEMAS + "page/2.1.0/schema.json"
LARGEUR, HAUTEUR = 1920, 1080

# ── Couleurs (gris chauds, séries lisibles sur fond sombre) ───────────────────────────────────
FOND, CARTE, SURVOL = "#1F1E1D", "#262624", "#30302E"
TEXTE, SECONDAIRE, DISCRET, TRAIT = "#FAF9F5", "#C2C0B6", "#9C9A92", "#3D3D3A"
CIEL, ARGILE, VIOLET, GRIS, NEUTRE = "#5B9AD9", "#D97757", "#9B7FD1", "#87867F", "#73726C"
ENCRE = "#141413"  # étiquette posée sur une barre claire
POLICE, POLICE_CONSOLE = "Segoe UI", "Consolas"

# ── Taille des images calculées, en pixels ────────────────────────────────────────────────────
# Une mesure image dessine à ces dimensions et le visuel les reprend : l'échelle reste de 1.
# Pour les cartes, le troisième nombre est le nombre de colonnes.
IMAGES = {
    "titre": (1832, 84), "pied": (1832, 28), "titre_bloc": (860, 30), "sous_titre": (1784, 30), "sous_titre_etroit": (859, 52), "mention": (900, 26),
    "cartes_synthese": (907, 476, 2), "cartes_vue": (1832, 231, 4), "cartes_controle": (1832, 259, 4),
    "cout_exigence": (907, 330), "decisions": (907, 824), "conduite": (1832, 284), "demandes": (1832, 254),
    "blocages": (1832, 302), "mois_projet": (1832, 162), "legende_cumul": (330, 150),
}

# ── Identifiants des pages (stables : les liens et les extractions les visent) ─────────────────
PAGE_SYNTHESE = "a1f0c3e5b7d9f1a3c5e7"
PAGE_VUE = "b2e4d6f8a0c2e4f6a8b0"
PAGE_CONSOMMATION = "6583580f525f4dbbb8e0"
PAGE_CONTROLE = "ca8bcb3cd52c02583523"
PAGE_BARRIERES = "1ab9b92d23583153e756"
PAGE_DETAIL = "d7e9f1a3c5b7d9e1f3a5"
# Page, nom affiché, largeur de l'onglet au repos puis actif (le gras élargit le texte).
ONGLETS = [(PAGE_SYNTHESE, "Synthèse", 79, 84), (PAGE_VUE, "Vue d'ensemble", 141, 149),
           (PAGE_CONSOMMATION, "Consommation", 135, 143), (PAGE_CONTROLE, "Contrôle", 76, 81),
           (PAGE_BARRIERES, "Garde-fous", 95, 106), (PAGE_DETAIL, "Détail", 50, 55)]
ORDRE_PAGES = [o[0] for o in ONGLETS]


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


def valeur_mesure(table: str, nom: str) -> dict:
    """Propriété dont la valeur est rendue par une mesure."""
    return {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}}}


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
def conteneur(texte_alt: str | tuple[str, str], fond: str | dict | None = None, titre: str | None = None,
              infobulle: str | None = None, marge: int = 0) -> dict:
    """Conteneur sans bordure ni en-tête ; fond transparent, uni ou piloté par une mesure.

    texte_alt : un libellé, ou (table, mesure) quand le visuel est une image de texte."""
    vco: dict = {
        "border": [{"properties": {"show": lit("false")}}],
        "subTitle": [{"properties": {"show": lit("false")}}],
        "visualHeader": [{"properties": {"show": lit("false")}}],
        "padding": [{"properties": {k: lit(f"{marge}D") for k in ("top", "bottom", "left", "right")}}],
        "general": [{"properties": {"altText": texte(texte_alt) if isinstance(texte_alt, str) else valeur_mesure(*texte_alt)}}],
        "dropShadow": [{"properties": {"show": lit("false")}}],
    }
    if fond is None:
        vco["background"] = [{"properties": {"show": lit("false")}}]
    else:
        vco["background"] = [{"properties": {"show": lit("true"), "transparency": lit("0D"),
                                             "color": couleur(fond) if isinstance(fond, str) else fond}}]
    if titre:
        vco["title"] = [{"properties": {"show": lit("true"), "text": texte(titre), "fontSize": lit("13D"),
                                        "fontColor": couleur(SECONDAIRE), "fontFamily": texte(POLICE)}}]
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


def forme(remplissage: str, texte_alt: str, **reste) -> dict:
    """Rectangle plein à angles droits : fond d'un panneau, soulignement de l'onglet actif."""
    return {"visualType": "shape",
            "objects": {"shape": [{"properties": {"tileShape": lit("'rectangle'")}}],
                        "fill": [{"properties": {"show": lit("true"), "fillColor": couleur(remplissage),
                                                 "transparency": lit("0D")}, "selector": {"id": "default"}}],
                        "outline": [{"properties": {"show": lit("false")}}]},
            "vco": conteneur(texte_alt), **reste}


def zone_texte(lignes: list[tuple[str, float, str, bool, str]], texte_alt: str, **reste) -> dict:
    """Zone de texte statique : (texte, taille px, couleur, gras, police). Aucun chiffre en dur."""
    paragraphes = [{"textRuns": [{"value": t, "textStyle": {
        "fontFamily": p, "fontSize": f"{taille}px", "color": c, **({"fontWeight": "bold"} if g else {})}}],
        "horizontalTextAlignment": "left"} for t, taille, c, g, p in lignes]
    return {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paragraphes}}]},
            "vco": conteneur(texte_alt), **reste}


def bouton(libelle: str, texte_alt: str, lien: dict | None = None, taille: float = 15, couleur_texte: str = SECONDAIRE,
           gras: bool = False, contour: str | None = None, alignement: str = "left", **reste) -> dict:
    """Bouton texte. lien = propriétés de visualLink (page, signet ou extraction) ; None = sans action.

    L'état « disabled » recopie l'état par défaut, sinon Desktop grise le texte."""
    etats = [{"id": e} for e in ("default", "disabled")]
    style = {"text": texte(libelle), "fontSize": lit(f"{taille}D"), "fontColor": couleur(couleur_texte),
             "fontFamily": texte(POLICE), "bold": lit("true" if gras else "false"),
             "horizontalAlignment": texte(alignement), "verticalAlignment": texte("middle"),
             **{f"{cote}Margin": lit("0L") for cote in ("left", "right", "top", "bottom")}}
    objets = {
        "text": [{"properties": {"show": lit("true")}}] + [{"properties": style, "selector": e} for e in etats]
                + ([{"properties": {"fontColor": couleur(TEXTE)}, "selector": {"id": "hover"}}] if lien else []),
        "icon": [{"properties": {"show": lit("false")}}],
        "fill": [{"properties": {"show": lit("false")}}],
        "outline": [{"properties": {"show": lit("true" if contour else "false")}}],
        "shape": [{"properties": {"tileShape": texte("rectangle"), "roundEdge": lit("0L")}, "selector": {"id": "default"}}],
    }
    if contour:
        objets["outline"] += [{"properties": {"lineColor": couleur(contour), "weight": lit("1D"), "transparency": lit("0D")},
                               "selector": e} for e in etats]
    vco = conteneur(texte_alt)
    vco["visualLink"] = [{"properties": {"show": lit("true"), **lien} if lien else {"show": lit("false")}}]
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


def graphique(type_visuel: str, roles: dict[str, list[dict]], texte_alt: str, tri: list[tuple[dict, str]] = (),
              objets: dict | None = None, **reste) -> dict:
    """Graphique natif en thème sombre. roles = {"Category": [colonne(...)], "Y": [mesure(...)], "Series": [...]} ;
    objets complète ou remplace, propriété par propriété, l'habillage commun."""
    query: dict = {"queryState": {role: {"projections": p} for role, p in roles.items()}}
    if tri:
        query["sortDefinition"] = {"sort": [{"field": champ["field"], "direction": sens} for champ, sens in tri], "isDefaultSort": False}
    axe = {"labelColor": couleur(SECONDAIRE), "fontSize": lit("12D"), "fontFamily": texte(POLICE), "showAxisTitle": lit("false")}
    o = {
        "categoryAxis": {"show": lit("true"), **axe, "gridlineShow": lit("false")},
        "valueAxis": {"show": lit("true"), **axe, "gridlineShow": lit("true"), "gridlineColor": couleur(TRAIT),
                      "gridlineStyle": texte("solid"), "gridlineThickness": lit("1D")},
        "labels": {"show": lit("true"), "color": couleur(TEXTE), "fontSize": lit("12D"), "fontFamily": texte(POLICE)},
        "legend": {"show": lit("false")},
        # Sans quoi Desktop réduit les textes selon la taille du visuel, au mépris de fontSize.
        "general": {"responsive": lit("false")},
    }
    finis = {nom: [{"properties": p}] for nom, p in o.items()}
    for nom, valeur in (objets or {}).items():
        if isinstance(valeur, dict):
            finis[nom] = [{"properties": {**o.get(nom, {}), **valeur}}]
        else:
            finis[nom] = finis.get(nom, []) + valeur
    return {"visualType": type_visuel, "query": query, "objects": finis, "vco": conteneur(texte_alt), **reste}


def legende(position: str = "TopRight", taille: float = 15) -> dict:
    return {"show": lit("true"), "position": texte(position), "showTitle": lit("false"), "labelColor": couleur(SECONDAIRE),
            "fontSize": lit(f"{taille}D"), "fontFamily": texte(POLICE)}


def tableau(colonnes: list[tuple[dict, str, int, bool]], texte_alt: str, tri: list[tuple[dict, str]], marge_ligne: int = 7,
            **reste) -> dict:
    """Tableau natif sombre, sans total. colonnes = [(champ, en-tête, largeur en px, aligné à droite)]."""
    champs = [{**c, "displayName": nom} for c, nom, _, _ in colonnes]
    police = {"fontFamily": texte(POLICE)}
    vco = conteneur(texte_alt)
    vco["stylePreset"] = [{"properties": {"name": texte("None")}}]
    return {"visualType": "tableEx",
            "query": {"queryState": {"Values": {"projections": champs}},
                      "sortDefinition": {"sort": [{"field": c["field"], "direction": sens} for c, sens in tri], "isDefaultSort": False}},
            "objects": {
                "grid": [{"properties": {"gridVertical": lit("false"), "gridHorizontal": lit("true"), "gridHorizontalColor": couleur(TRAIT),
                                         "gridHorizontalWeight": lit("1D"), "rowPadding": lit(f"{marge_ligne}D"),
                                         "outlineColor": couleur(TRAIT)}}],
                "values": [{"properties": {"fontColorPrimary": couleur(TEXTE), "fontColorSecondary": couleur(TEXTE),
                                           "backColorPrimary": couleur(CARTE), "backColorSecondary": couleur(CARTE),
                                           "fontSize": lit("15D"), **police}}],
                "columnHeaders": [{"properties": {"fontColor": couleur(DISCRET), "backColor": couleur(CARTE), "fontSize": lit("12.75D"),
                                                  "bold": lit("false"), "autoSizeColumnWidth": lit("false"), "wordWrap": lit("false"), **police}}],
                "total": [{"properties": {"totals": lit("false")}}],
                "columnWidth": [{"properties": {"value": lit(f"{largeur}D")}, "selector": {"metadata": c["queryRef"]}}
                                for c, _, largeur, _ in colonnes],
                "columnFormatting": [{"properties": {"alignment": texte("Right" if droite else "Left"), "styleHeader": lit("true")},
                                      "selector": {"metadata": c["queryRef"]}} for c, _, _, droite in colonnes],
            },
            "vco": vco, **reste}


def page_extraction(champs: list[tuple[str, str]]) -> dict:
    """Champs de page.json d'une page d'extraction (drill-through), masquée en lecture. L'un des
    champs suffit à y conduire : le nom du projet d'un tableau, ou l'étiquette d'une barre."""
    filtres, parametres = [], []
    for table, col in champs:
        fid = "Filter" + identifiant(f"extraction/{table}/{col}")[:14]
        champ = champ_colonne(table, col)
        filtres.append({"name": fid, "field": champ, "type": "Categorical", "howCreated": "Drillthrough"})
        parametres.append({"name": "Param_" + fid, "boundFilter": fid, "fieldExpr": champ})
    return {"filterConfig": {"filters": filtres},
            "pageBinding": {"name": "Pod", "type": "Drillthrough", "parameters": parametres},
            "visibility": "HiddenInViewMode"}


def entete(page: str) -> dict[str, dict]:
    """Haut de page commun : trois points, chemin, date d'arrêt et mention, onglets."""
    nom = next(n for p, n, *_ in ONGLETS if p == page)
    lm, hm = IMAGES["mention"]
    v = {"console_points": image_mesure("Repère", "Trois points de console", "Trois points de fenêtre", position=(44, 29, 64, 20)),
         "console_chemin": zone_texte([(f"~/harness-monitoring › {nom.lower()}", 17, DISCRET, False, POLICE_CONSOLE)],
                                      "Chemin de la page dans la console", position=(102, 29, 600, 34)),
         "console_mention": image_mesure("Repère", "Image de la mention", ("Repère", "Texte de la mention"), position=(1876 - lm, 24, lm, hm))}
    x = 44
    for cible, libelle, large, large_actif in ONGLETS:
        actif = cible == page
        w = large_actif if actif else large
        if actif:
            lien, alt = None, f"Page affichée : {libelle}"
        elif cible == PAGE_DETAIL:
            lien = {"type": texte("Drillthrough"), "drillthroughSection": texte(cible),
                    "disabledTooltip": texte("Cliquer d'abord sur un projet : une barre du graphique (Consommation) ou une ligne du tableau (Contrôle)."),
                    "enabledTooltip": texte("Ouvrir le détail du projet sélectionné")}
            alt = "Ouvrir le détail du projet sélectionné"
        else:
            lien, alt = {"type": texte("PageNavigation"), "navigationSection": texte(cible)}, f"Aller à la page {libelle}"
        # Six pixels de réserve : au pixel près, Desktop couperait le mot par « … ».
        v[f"onglet_{libelle}"] = bouton(libelle, alt, lien, couleur_texte=ARGILE if actif else DISCRET, gras=actif, position=(x, 66, w + 6, 30))
        if actif:
            v["onglet_filet"] = forme(ARGILE, "Soulignement de l'onglet actif", position=(x, 94, w, 2))
        x += w + 30
    return v


# ── Écriture ──────────────────────────────────────────────────────────────────────────────────
def ecrire_page(page_id: str, nom_affiche: str, visuels: dict[str, dict], page_extra: dict | None = None) -> None:
    """Réécrit page.json (FHD, fond sombre) et tout le dossier visuals/ de la page.

    Chaque visuel porte « position » = (x, y, largeur, hauteur) en pixels ; l'ordre du dict donne
    l'ordre d'empilement (z) et de tabulation."""
    dossier = PAGES / page_id
    dossier.mkdir(parents=True, exist_ok=True)
    page = {"$schema": SCHEMA_PAGE, "name": page_id, "displayName": nom_affiche, "displayOption": "FitToPage",
            "height": HAUTEUR, "width": LARGEUR,
            "objects": {"background": [{"properties": {"color": couleur(FOND), "transparency": lit("0D")}}],
                        "outspace": [{"properties": {"color": couleur(FOND)}}]},
            **(page_extra or {})}
    (dossier / "page.json").write_text(json.dumps(page, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.rmtree(dossier / "visuals", ignore_errors=True)
    for rang, (nom, d) in enumerate(visuels.items(), start=1):
        vid = id_visuel(page_id, nom)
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
        if d.get("masque"):
            visuel["isHidden"] = True
        if d.get("filtres"):
            # Un nom de filtre est unique dans tout le rapport : il dérive du visuel qui le porte.
            filtres = [{**f, "name": "Filter" + identifiant(f"filtre/{vid}/{i}")} for i, f in enumerate(d["filtres"])]
            visuel["filterConfig"] = {"filters": filtres}
        (dossier / "visuals" / vid).mkdir(parents=True)
        (dossier / "visuals" / vid / "visual.json").write_text(
            json.dumps(visuel, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def id_visuel(page_id: str, nom: str) -> str:
    return identifiant(f"{page_id}/{nom}")


def id_signet(page_id: str, vue: str) -> str:
    return "Bookmark" + identifiant(f"signet/{page_id}/{vue}")[:12]


def ecrire_signets(groupes: list[tuple[str, str, dict[str, set[str]]]]) -> None:
    """Signets des boutons de vue : chacun ne change que la visibilité des visuels qu'il cible.

    groupes = [(page, nom du groupe, {vue: noms logiques des visuels qu'elle montre})]. Un signet
    porte tous les visuels du groupe : ceux de sa vue affichés, les autres masqués. suppressData
    laisse les filtres et la sélection du lecteur en place."""
    shutil.rmtree(SIGNETS, ignore_errors=True)
    SIGNETS.mkdir(parents=True)
    index = []
    for page_id, nom_groupe, vues in groupes:
        tous = sorted(set().union(*vues.values()))
        enfants = []
        for vue, montres in vues.items():
            nom = id_signet(page_id, vue)
            enfants.append(nom)
            etats = {id_visuel(page_id, v): {"singleVisual": {} if v in montres else {"display": {"mode": "hidden"}}} for v in tous}
            signet = {"$schema": SCHEMAS + "bookmark/2.1.0/schema.json", "displayName": vue, "name": nom,
                      "options": {"applyOnlyToTargetVisuals": True, "targetVisualNames": list(etats), "suppressData": True,
                                  "suppressActiveSection": True},
                      "explorationState": {"version": "1.3", "activeSection": page_id, "sections": {page_id: {"visualContainers": etats}}}}
            (SIGNETS / f"{nom}.bookmark.json").write_text(json.dumps(signet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        index.append({"displayName": nom_groupe, "name": "Group" + identifiant(f"groupe/{page_id}")[:12], "children": enfants})
    meta = {"$schema": SCHEMAS + "bookmarksMetadata/1.0.0/schema.json", "items": index}
    (SIGNETS / "bookmarks.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ecrire_ordre_pages() -> None:
    """pages.json : Synthèse en premier et active ; les pages absentes du disque sont ignorées."""
    presentes = [p for p in ORDRE_PAGES if (PAGES / p / "page.json").exists()]
    meta = {"$schema": SCHEMAS + "pagesMetadata/1.1.0/schema.json",
            "pageOrder": presentes, "activePageName": PAGE_SYNTHESE}
    (PAGES / "pages.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ── Thème sombre « console » ──────────────────────────────────────────────────────────────────
NOM_THEME = "ConsoleAnthropic"


def ecrire_theme() -> str:
    """Écrit le thème JSON (fond sombre, textes ivoire, séries ciel / argile / violet) et l'enregistre dans
    report.json. Le nom de fichier porte un suffixe dérivé du contenu : Desktop met les thèmes en
    cache par nom, un contenu changé doit changer de nom."""
    theme = {
        "dataColors": [CIEL, ARGILE, VIOLET, GRIS, NEUTRE, "#3F78B0", "#B5634A", SECONDAIRE],
        "foreground": TEXTE, "firstLevelElements": TEXTE, "secondLevelElements": SECONDAIRE,
        "thirdLevelElements": TRAIT, "fourthLevelElements": DISCRET, "background": FOND,
        "secondaryBackground": SURVOL, "tableAccent": ARGILE,
        "good": "#3FC45C", "neutral": "#E0A63A", "bad": "#E5604D",
        "textClasses": {
            "callout": {"fontSize": 28, "fontFace": POLICE, "color": TEXTE},
            "title": {"fontSize": 11, "fontFace": POLICE, "color": SECONDAIRE},
            "header": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": TEXTE},
            "label": {"fontSize": 10, "fontFace": POLICE, "color": TEXTE},
        },
        "visualStyles": {"*": {"*": {
            "background": [{"show": False}],
            "border": [{"show": False}],
            "visualHeader": [{"show": False}],
            "dropShadow": [{"show": False}],
            "title": [{"fontColor": {"solid": {"color": SECONDAIRE}}, "fontFamily": POLICE}],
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
