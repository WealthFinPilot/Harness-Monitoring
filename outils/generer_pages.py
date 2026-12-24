"""Écrit les six pages du rapport (PBIR), les signets des boutons de vue et le thème (jalon 7).

Une page est un dict {nom logique: visuel}, posé dans l'ordre d'empilement. Deux familles :
- les images calculées (titres, cartes, tableaux à badge) : une mesure du modèle les dessine, le
  visuel se contente d'un filtre « cle = … » ou « page = … » et de la taille prévue par la charte ;
- les visuels natifs (graphiques, tableaux) : ils gardent infobulles, tri et clic droit > Extraire.

Boutons de vue : les visuels des trois vues sont superposés, une seule est visible. Chaque bouton
existe en deux versions (bordée d'argile, ou grise et cliquable) ; un signet bascule le tout.

Aucun chiffre ni seuil ici : les phrases viennent de fait_titres, les nombres des marts.

Usage : .venv/Scripts/python outils/generer_pages.py [--vue-ensemble NOM] [--pareto NOM] [--projet P13]
Les options changent la vue ouverte par défaut et le projet de la page Détail, le temps d'une
capture ; relancer sans option avant de commiter.
"""
from __future__ import annotations

import argparse

import charte_console as c
from charte_console import colonne, couleur, filtre_egal, graphique, image_mesure, legende, lit, mesure, texte

SEMAINES = "Dépense par semaine"
VUES_ENSEMBLE = {"Consommation cumulée": (68, 249), "Trajectoire des jalons": (325, 219), "Coût par jalon": (552, 158)}
VUES_PARETO = {"Projets": (68, 94), "Sous-agents": (170, 144), "Skills": (322, 77)}


def image(nom_image: str, table: str, mesure_image: str, alt, x: int, y: int, filtre: tuple[str, str] | None = None) -> dict:
    """Image calculée posée à sa taille native."""
    w, h = c.IMAGES[nom_image][:2]
    reste = {"filtres": [filtre_egal(nom_image, table, *filtre)]} if filtre else {}
    return image_mesure(table, mesure_image, alt, position=(x, y, w, h), **reste)


def bloc(genre: str, cle: str, x: int, y: int) -> dict:
    """Texte de fait_titres : « titre », « pied », « titre_bloc » ou « sous_titre »."""
    nom = {"titre": "Image du titre", "pied": "Image du pied", "titre_bloc": "Image du titre de bloc", "sous_titre": "Image du sous-titre"}[genre]
    return image(genre, "Titres", nom, ("Titres", "Texte du bloc"), x, y, ("cle", cle))


def cadre(page: str, cle: str) -> dict[str, dict]:
    """Haut de page, titre et pied, communs aux six pages."""
    return {**c.entete(page), "titre": bloc("titre", cle, 44, 111), "pied": bloc("pied", cle, 44, 1040)}


def cartes(page: str) -> dict:
    y = 567 if page == "synthese" else 206
    return image(f"cartes_{page}", "Cartes", "Image des cartes", ("Cartes", "Texte des cartes"), 44, y, ("page", page))


def panneau(x: int, y: int, w: int, h: int, alt: str) -> dict:
    return c.forme(c.CARTE, alt, position=(x, y, w, h))


def titre_fixe(libelle: str, x: int, y: int, w: int = 700) -> dict:
    """Titre de bloc sans donnée."""
    return c.zone_texte([(libelle, 21, c.TEXTE, True, "Segoe UI Semibold")], libelle, position=(x - 1, y, w, 40))


def boutons_de_vue(page: str, vues: dict[str, tuple[int, int]], y: int, ouverte: str) -> tuple[dict[str, dict], dict[str, set[str]]]:
    """Boutons en deux versions et, pour chaque vue, l'ensemble des boutons qu'elle montre."""
    visuels, montres = {}, {vue: set() for vue in vues}
    for libelle, (x, w) in vues.items():
        pos = (x, y, w, 40)
        visuels[f"bouton_{libelle}_actif"] = c.bouton(libelle, f"Vue affichée : {libelle}", None, couleur_texte=c.TEXTE, contour=c.ARGILE,
                                                       alignement="center", position=pos, masque=libelle != ouverte)
        lien = {"type": texte("Bookmark"), "bookmark": texte(c.id_signet(page, libelle))}
        visuels[f"bouton_{libelle}"] = c.bouton(libelle, f"Afficher la vue {libelle}", lien, contour=c.TRAIT, alignement="center",
                                                position=pos, masque=libelle == ouverte)
        for vue in vues:
            montres[vue].add(f"bouton_{libelle}_actif" if vue == libelle else f"bouton_{libelle}")
    return visuels, montres


def couleurs_postes(propriete: str = "fill") -> list[dict]:
    return [c.couleur_serie(SEMAINES, "Poste", nom, hexa) for nom, hexa in
            (("Jalons de projet", c.CIEL), ("Outillage (harness, wiki)", c.ARGILE), ("Sans contrat", c.NEUTRE))]


def filtre_vrai(table: str, col: str) -> dict:
    """Filtre de visuel « colonne booléenne = vrai »."""
    f = filtre_egal("vrai", table, col, "x")
    f["filter"]["Where"][0]["Condition"]["In"]["Values"] = [[{"Literal": {"Value": "true"}}]]
    return f


# ── Pages ─────────────────────────────────────────────────────────────────────────────────────
def synthese() -> dict[str, dict]:
    return {**cadre(c.PAGE_SYNTHESE, "synthese"),
            "cout_critere": image("cout_critere", "Mois", "Image du coût par critère", ("Mois", "Texte du coût par critère"), 44, 206),
            "cartes": cartes("synthese"),
            "decisions": image("decisions", "Décisions", "Image des décisions", ("Décisions", "Texte des décisions"), 969, 206)}


def vue_ensemble(ouverte: str) -> tuple[dict[str, dict], dict[str, set[str]]]:
    boutons, montres = boutons_de_vue(c.PAGE_VUE, VUES_ENSEMBLE, 469, ouverte)
    semaine = colonne(SEMAINES, "Semaine")
    zone = (60, 560, 1800, 220)
    ligne = {"strokeWidth": lit("2D"), "showMarker": lit("true"), "markerShape": texte("circle"), "markerSize": lit("7D"), "lineChartType": texte("linear")}
    contenus = {
        "Consommation cumulée": {
            "sous_titre_cumul": bloc("sous_titre", "vue_cumul", 68, 521),
            "cumul": graphique("stackedAreaChart", {"Category": [semaine], "Series": [colonne(SEMAINES, "Poste")], "Y": [mesure(SEMAINES, "Dépense cumulée")]},
                               "Dépense cumulée par poste, semaine après semaine", [(semaine, "Ascending")],
                               {"labels": {"show": lit("false")}, "dataPoint": couleurs_postes(), "lineStyles": {"strokeWidth": lit("2D"), "lineChartType": texte("linear")},
                                "categoryAxis": {"concatenateLabels": lit("false")}}, position=(60, 560, 1460, 220)),
            "legende_cumul": image("legende_cumul", SEMAINES, "Image de la légende du cumul", (SEMAINES, "Texte de la légende du cumul"), 1530, 590)},
        "Trajectoire des jalons": {
            "sous_titre_trajectoire": bloc("sous_titre", "vue_trajectoire", 68, 521),
            "trajectoire": graphique("lineChart", {"Category": [colonne("Trajectoire", "Effort cumulé")], "Y": [mesure("Trajectoire", "Jalons cumulés")]},
                                     "Jalons de projet terminés selon l'effort cumulé", [(colonne("Trajectoire", "Effort cumulé"), "Ascending")],
                                     {"categoryAxis": {"axisType": texte("Scalar"), "showAxisTitle": lit("true"), "titleText": texte("Effort cumulé des jalons terminés"),
                                                       "titleColor": couleur(c.DISCRET), "titleFontSize": lit("12D"), "start": lit("0D")},
                                      "valueAxis": {"start": lit("0D"), "end": c.valeur_mesure("Trajectoire", "Haut de l'axe des jalons")}, "lineStyles": ligne,
                                      "labels": [{"properties": {"show": lit("true"), "color": couleur(c.TEXTE), "fontSize": lit("12D"), "labelPosition": texte("Above"),
                                                                 "enableTitleDataLabel": lit("false"), "dynamicLabelValue": c.valeur_mesure("Trajectoire", "Étiquette du point")},
                                                  "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "highlightMatching": 1}}]},
                                     position=zone)},
        "Coût par jalon": {
            "sous_titre_cout": bloc("sous_titre", "vue_cout_jalon", 68, 521),
            "cout_jalon": graphique("lineChart", {"Category": [colonne("Coût par jalon", "Semaine et effectif")], "Y": [mesure("Coût par jalon", "Coût médian")]},
                                    "Coût médian d'un jalon de projet sous contrat, par semaine", [(colonne("Coût par jalon", "Semaine et effectif"), "Ascending")],
                                    {"valueAxis": {"start": lit("0D"), "end": c.valeur_mesure("Coût par jalon", "Haut de l'axe du coût")}, "lineStyles": ligne, "labels": {"labelPosition": texte("Above")}}, position=zone)},
    }
    v = {**cadre(c.PAGE_VUE, "vue"), "cartes": cartes("vue"), "panneau_vues": panneau(44, 455, 1832, 334, "Fond du panneau à trois vues"), **boutons}
    for vue, visuels in contenus.items():
        for nom, visuel in visuels.items():
            v[nom] = {**visuel, "masque": vue != ouverte}
            montres[vue].add(nom)
    v["panneau_postes"] = panneau(44, 807, 1832, 208, "Fond du panneau des postes")
    v["postes"] = graphique("columnChart", {"Category": [semaine], "Series": [colonne(SEMAINES, "Poste")], "Y": [mesure(SEMAINES, "Dépense")]},
                            "Dépense par semaine et par poste", [(semaine, "Ascending")],
                            {"labels": {"show": lit("false")}, "dataPoint": couleurs_postes(), "legend": legende(),
                             "totals": {"show": lit("true"), "color": couleur(c.TEXTE), "fontSize": lit("12D"), "fontFamily": texte(c.POLICE)}},
                            filtres=[filtre_vrai(SEMAINES, "dans_vues")], position=(60, 817, 1800, 194))
    v["titre_postes"] = titre_fixe("Dépense par semaine et par poste", 68, 816, 500)
    return v, montres


def consommation(ouverte: str) -> tuple[dict[str, dict], dict[str, set[str]]]:
    boutons, montres = boutons_de_vue(c.PAGE_CONSOMMATION, VUES_PARETO, 517, ouverte)
    v = {**cadre(c.PAGE_CONSOMMATION, "consommation"),
         "conduite": image("conduite", "Conduite", "Image de la conduite", ("Conduite", "Texte de la conduite"), 44, 206),
         "panneau_pareto": panneau(44, 468, 1832, 495, "Fond du Pareto"), "titre_pareto": bloc("titre_bloc", "pareto", 68, 482), **boutons}
    montant, element = colonne("Pareto", "Montant et part"), colonne("Pareto", "Élément")
    par_point = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}
    for vue, cle in zip(VUES_PARETO, ("pareto_projets", "pareto_sous_agents", "pareto_skills")):
        visuels = {
            f"sous_titre_{cle}": bloc("sous_titre", cle, 68, 569),
            cle: graphique("lineClusteredColumnComboChart", {"Category": [{**montant, "active": True}, {**element, "active": True}], "Y": [mesure("Pareto", "Part")], "Y2": [mesure("Pareto", "Cumul")]},
                           f"Pareto, axe {vue} : part de chaque élément et cumul", [(montant, "Ascending"), (element, "Ascending")],
                           {"valueAxis": {"start": lit("0D"), "end": lit("1.1D"), "secShow": lit("false"), "secStart": lit("0D"), "secEnd": lit("1.1D")},
                            "categoryAxis": {"labelColor": couleur(c.TEXTE), "maxMarginFactor": lit("40L"), "concatenateLabels": lit("false")},
                            "labels": [{"properties": {"show": lit("false")}, "selector": {"metadata": "Pareto.Part"}},
                                       {"properties": {"labelPosition": texte("Above"), "enableBackground": lit("false")}, "selector": {"metadata": "Pareto.Cumul"}}],
                            "dataPoint": [{"properties": {"fill": c.couleur_mesure("Pareto", "Couleur de barre")}, "selector": par_point},
                                          {"properties": {"fill": couleur(c.TEXTE)}, "selector": {"metadata": "Pareto.Cumul"}}],
                            "lineStyles": {"strokeWidth": lit("2D"), "showMarker": lit("true"), "markerShape": texte("circle"), "markerSize": lit("7D"),
                                           "lineChartType": texte("linear")},
                            "y1AxisReferenceLine": [{"properties": {"show": lit("true"), "displayName": texte("Seuil"), "value": c.valeur_mesure("Pareto", "Seuil du Pareto"),
                                                                    "lineColor": couleur(c.SECONDAIRE), "style": texte("dashed"), "width": lit("1D"), "transparency": lit("0D"),
                                                                    "dataLabelShow": lit("true"), "dataLabelColor": couleur(c.TEXTE), "dataLabelText": texte("Value"),
                                                                    "dataLabelHorizontalPosition": texte("right"), "dataLabelVerticalPosition": texte("under")},
                                                     "selector": {"id": "1"}}]},
                           filtres=[filtre_egal(cle, "Pareto", "Axe", vue)], position=(60, 598, 1800, 360))}
        for nom, visuel in visuels.items():
            v[nom] = {**visuel, "masque": vue != ouverte}
            montres[vue].add(nom)
    return v, montres


def controle() -> dict[str, dict]:
    mois = colonne("Issues par mois", "Mois")
    projet = colonne("Projet", "Nom affiché")
    acceptes = mesure("Issues par projet", "Jalons acceptés")
    teintes = [c.couleur_serie("Issues par mois", "Issue", nom, hexa) for nom, hexa in
               (("Premier coup", c.CIEL), ("Après correction", c.ARGILE), ("Tranché", c.VIOLET), ("Sans évaluateur", c.GRIS))]
    return {**cadre(c.PAGE_CONTROLE, "controle"), "cartes": cartes("controle"),
            "panneau_issues": panneau(44, 483, 907, 482, "Fond des issues par mois"),
            "titre_issues": titre_fixe("Issue des jalons acceptés, par mois de clôture", 68, 498),
            "issues": graphique("barChart", {"Category": [mois], "Series": [colonne("Issues par mois", "Issue")], "Y": [mesure("Issues par mois", "Jalons clos")]},
                                "Issue des jalons acceptés, par mois de clôture", [(mois, "Ascending")],
                                {"valueAxis": {"show": lit("false"), "gridlineShow": lit("false")}, "legend": legende("Top"), "dataPoint": teintes,
                                 "categoryAxis": {"fontSize": lit("15D"), "labelColor": couleur(c.TEXTE)},
                                 "labels": {"color": couleur(c.ENCRE), "fontSize": lit("10.5D"), "bold": lit("true"), "labelPosition": texte("InsideCenter")}},
                                position=(60, 542, 870, 230)),
            "panneau_projets": panneau(969, 483, 907, 482, "Fond du tableau par projet"),
            "titre_projets": titre_fixe("Par projet, depuis le début", 993, 498),
            "projets": c.tableau([(projet, "Projet", 180, False), (acceptes, "Jalons", 110, True),
                                  (mesure("Issues par projet", "Acceptés du premier coup"), "Premier coup", 150, True),
                                  (mesure("Issues par projet", "Acceptés après correction"), "Après corr.", 140, True),
                                  (mesure("Issues par projet", "Tranchés par l'auteur"), "Tranché", 120, True),
                                  (mesure("Issues par projet", "Clos sans évaluateur"), "Sans éval.", 130, True)],
                                 "Issue des jalons acceptés par projet, depuis le début", [(acceptes, "Descending"), (projet, "Ascending")],
                                 marge_ligne=5, position=(988, 540, 870, 420))}


def barrieres() -> dict[str, dict]:
    alt = ("Barrières", "Texte des barrières")
    return {**cadre(c.PAGE_BARRIERES, "barrieres"),
            "demandes": image("demandes", "Barrières", "Image des demandes", alt, 44, 206),
            "blocages": image("blocages", "Barrières", "Image des blocages", alt, 44, 478)}


def detail(projet: str | None) -> dict[str, dict]:
    v = {**cadre(c.PAGE_DETAIL, "detail"),
         "titre": image("titre", "Projet", "Image du titre de détail", ("Projet", "Texte du titre de détail"), 44, 111),
         "mois": image("mois_projet", "Projet par mois", "Image des mois du projet", ("Projet par mois", "Texte des mois du projet"), 44, 206),
         "panneau_contrats": panneau(44, 386, 1832, 640, "Fond du tableau des jalons"),
         "titre_contrats": titre_fixe("Jalons du projet", 68, 401)}
    clos = colonne("Contrats", "Clos")
    contrat = colonne("Contrats", "Contrat")
    v["contrats"] = c.tableau([(contrat, "Contrat", 420, False), (clos, "Clos", 260, False), (colonne("Contrats", "Statut"), "Statut", 260, False),
                               (colonne("Contrats", "Critères"), "Critères", 200, True), (colonne("Contrats", "Coût réparti"), "Coût réparti", 280, True),
                               (colonne("Contrats", "Coût par critère"), "Coût par critère", 300, True)],
                              "Jalons du projet extrait", [(clos, "Descending"), (contrat, "Descending")], position=(63, 443, 1790, 575))
    if projet:  # le temps d'une capture : ce que ferait une extraction
        for nom in ("titre", "mois", "contrats"):
            v[nom]["filtres"] = [filtre_egal(nom, "Projet", "Projet", projet)]
    return v


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--vue-ensemble", choices=VUES_ENSEMBLE, default="Coût par jalon")
    a.add_argument("--pareto", choices=VUES_PARETO, default="Projets")
    a.add_argument("--projet")
    o = a.parse_args()
    vue, vues_ensemble = vue_ensemble(o.vue_ensemble)
    conso, vues_pareto = consommation(o.pareto)
    extraction = c.page_extraction([("Projet", "Nom affiché"), ("Pareto", "Élément")])
    pages = {c.PAGE_SYNTHESE: synthese(), c.PAGE_VUE: vue, c.PAGE_CONSOMMATION: conso, c.PAGE_CONTROLE: controle(),
             c.PAGE_BARRIERES: barrieres(), c.PAGE_DETAIL: detail(o.projet)}
    noms = {page: nom for page, nom, *_ in c.ONGLETS}
    for page, visuels in pages.items():
        c.ecrire_page(page, noms[page], visuels, extraction if page == c.PAGE_DETAIL else None)
    for dossier in c.PAGES.iterdir():
        if dossier.is_dir() and dossier.name not in pages:
            c.shutil.rmtree(dossier)
    c.ecrire_ordre_pages()
    c.ecrire_signets([(c.PAGE_VUE, "Vue d'ensemble", vues_ensemble), (c.PAGE_CONSOMMATION, "Pareto", vues_pareto)])
    print(f"{len(pages)} pages, {sum(map(len, pages.values()))} visuels, 6 signets, thème {c.ecrire_theme()}")


if __name__ == "__main__":
    main()
