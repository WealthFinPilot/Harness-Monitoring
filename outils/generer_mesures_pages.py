"""Génère la table de mesures « Indicateurs » du modèle (TMDL) pour les pages Consommation,
Contrôle, Barrières, Détail (jalon 4, critère C3 b et c) et Vue d'ensemble (jalon 5).

Pourquoi un générateur : chaque carte d'indicateur et chaque graphique SVG répète le même
squelette (fond, libellé, valeur, précision, mini-courbe ou icône). Le DAX est écrit une fois
ici, en Python, et recopié carte par carte avec ses expressions propres ; une retouche du
squelette se fait à un seul endroit.

Règles tenues par les mesures générées :
- aucune date du jour : toute borne de temps vient de la table Repère (dim_maintenant) ;
- aucun poids en dur : cibles et références viennent de la table Synthèse (mart fait_synthese,
  qui les lit dans le seed) ;
- nombres affichés au format français (FORMAT …, "fr-FR"), coordonnées SVG au format "en-US"
  (point décimal) ;
- tout texte venu des données passe par un échappement XML (&, <, >).

Les tailles SVG sont celles des visuels écrits par outils/generer_pages_theme.py : changer l'une
impose de changer l'autre (CARTE_L × CARTE_H, etc.).

Usage : python outils/generer_mesures_pages.py
"""
from __future__ import annotations

import uuid
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DEFINITION = RACINE / "powerbi" / "HarnessMonitoring.SemanticModel" / "definition"
FICHIER = DEFINITION / "tables" / "Indicateurs.tmdl"
MODELE = DEFINITION / "model.tmdl"

# Tailles d'affichage (pixels du canevas 1920 × 1080) partagées avec generer_pages_theme.py.
CARTE_L, CARTE_H = 438, 150
COURBE_L, COURBE_H = 568, 250
BARRES_L, BARRES_H = 1152, 440
COLONNES_L, COLONNES_H = 568, 250
LEGENDE_L, LEGENDE_H = 1164, 30

CLAY, SKY, OAT = "#D97757", "#5B9AD9", "#E3DACC"
CLAY_FONCE = "#7A4636"
IVORY, GRIS_1, TRAIT = "#FAF9F5", "#1F1E1D", "#3D3D3A"
GRIS_MOYEN, GRIS_TEXTE, GRIS_CLAIR = "#87867F", "#9C9A92", "#C2C0B6"
ROUGE_TEXTE = "#F85149"

S = "'Séries hebdomadaires'"
SY = "'Synthèse'"
R = "'Repère'"


# ── Briques DAX ───────────────────────────────────────────────────────────────────────────────
def fr(expr: str, decimales: int = 0) -> str:
    """Nombre au format français (virgule décimale)."""
    motif = "0" if decimales == 0 else "0." + "0" * decimales
    return f'FORMAT ( {expr}, "{motif}", "fr-FR" )'


def xy(expr: str) -> str:
    """Coordonnée SVG (point décimal)."""
    return f'FORMAT ( {expr}, "0.0", "en-US" )'


def esc(expr: str) -> str:
    """Échappement XML d'un texte venu des données."""
    return f'SUBSTITUTE ( SUBSTITUTE ( SUBSTITUTE ( {expr}, "&", "&amp;" ), "<", "&lt;" ), ">", "&gt;" )'


def uri(svg_var: str) -> str:
    """URI de données d'une image SVG ; % et # sont encodés (sinon l'URI est coupée)."""
    return f'"data:image/svg+xml;utf8," & SUBSTITUTE ( SUBSTITUTE ( {svg_var}, "%", "%25" ), "#", "%23" )'


def tuile(colonne: str, cle: str) -> str:
    """Valeur d'une colonne de la table Synthèse pour une tuile donnée."""
    return f'CALCULATE ( SELECTEDVALUE ( {SY}[{colonne}] ), ALL ( {SY} ), {SY}[Tuile] = "{cle}" )'


def semaine_courte(expr: str) -> str:
    """« S48 » depuis une date."""
    return f'"S" & FORMAT ( WEEKNUM ( {expr}, 21 ), "00" )'


def courbe(p: str, serie: str, x0: float, y0: float, w: float, h: float,
           inclure: str | None = None, epaisseur: float = 2, rayon: float = 3.5) -> tuple[str, str]:
    """Tracé hebdomadaire d'une série de Séries hebdomadaires dans la boîte (x0, y0, w, h).

    Toutes les semaines en tirets, les semaines complètes en trait plein par-dessus (une semaine
    partielle reste donc en tirets), un point sur la dernière semaine close. Rend (VAR …, nom de la
    variable SVG). Les variables {p}bas et {p}haut bornent l'échelle ; « inclure » ajoute une
    valeur à l'échelle (la médiane, par exemple)."""
    haut = f"MAXX ( {p}s, {S}[valeur] )"
    if inclure:
        haut = f"MAX ( {haut}, {inclure} )"
    v = f"""
			VAR {p}s = FILTER ( ALL ( {S} ), {S}[Série] = "{serie}" && NOT ISBLANK ( {S}[valeur] ) )
			VAR {p}n = COUNTROWS ( {p}s )
			VAR {p}haut = {haut} * 1.08
			VAR {p}bas = MIN ( MINX ( {p}s, {S}[valeur] ), 0 )
			VAR {p}pts =
				ADDCOLUMNS (
					{p}s,
					"@x", {x0} + ( RANKX ( {p}s, {S}[Début de semaine], , ASC ) - 1 ) * {w} / MAX ( {p}n - 1, 1 ),
					"@y", {y0 + h} - DIVIDE ( {S}[valeur] - {p}bas, {p}haut - {p}bas ) * {h}
				)
			VAR {p}tout = CONCATENATEX ( {p}pts, {xy("[@x]")} & "," & {xy("[@y]")}, " ", {S}[Début de semaine], ASC )
			VAR {p}plein = CONCATENATEX ( FILTER ( {p}pts, NOT {S}[Partielle] ), {xy("[@x]")} & "," & {xy("[@y]")}, " ", {S}[Début de semaine], ASC )
			VAR {p}pt = FILTER ( {p}pts, {S}[Semaine ISO] = MAX ( {R}[Dernière semaine close] ) )
			VAR {p}svg =
				IF (
					{p}n > 0,
					"<polyline points='" & {p}tout & "' fill='none' stroke='{CLAY}' stroke-width='{epaisseur}' stroke-dasharray='4 4'/>"
						& "<polyline points='" & {p}plein & "' fill='none' stroke='{CLAY}' stroke-width='{epaisseur}' stroke-linejoin='round'/>"
						& IF ( NOT ISEMPTY ( {p}pt ), "<circle cx='" & {xy(f"MAXX ( {p}pt, [@x] )")} & "' cy='" & {xy(f"MAXX ( {p}pt, [@y] )")} & "' r='{rayon}' fill='{CLAY}'/>" )
				)"""
    return v, f"{p}svg"


ICONES = {  # tracés 24 × 24, trait gris chaud (Lucide-like, dessinés pour ce projet)
    "bulle": "<path d='M4 5h16v11H10l-5 4v-4H4z'/><path d='M10 9a2 2 0 1 1 2.6 1.9c-.4.2-.6.5-.6.9v.4'/><path d='M12 14.5h.01'/>",
    "interdit": "<circle cx='12' cy='12' r='8'/><path d='M6.4 6.4l11.2 11.2'/>",
    "drapeau": "<path d='M5 21V4'/><path d='M5 4h12l-2.5 4 2.5 4H5'/>",
    "sommeil": "<path d='M4 9h6l-6 8h6'/><path d='M13 4h6l-6 7h6'/>",
    "loupe": "<circle cx='11' cy='11' r='6'/><path d='M20 20l-4.5-4.5'/><path d='M8.5 11l2 2 3.5-4'/>",
    "coche": "<circle cx='12' cy='12' r='8'/><path d='M8 12.5l2.5 2.5 5.5-6'/>",
    "boucle": "<path d='M20 12a8 8 0 1 1-2.3-5.7'/><path d='M20 4v5h-5'/>",
    "pile": "<path d='M4 8l8-4 8 4-8 4z'/><path d='M4 12l8 4 8-4'/><path d='M4 16l8 4 8-4'/>",
    "milieu": "<path d='M4 19V13'/><path d='M8 19V9'/><path d='M12 21V3'/><path d='M16 19V9'/><path d='M20 19V13'/>",
    "calendrier": "<rect x='4' y='5' width='16' height='15' rx='2'/><path d='M4 10h16'/><path d='M8 3v4'/><path d='M16 3v4'/>",
    "livre": "<path d='M12 6c-2-1.5-5-2-8-1.5v13c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5v-13c-3-.5-6 0-8 1.5z'/><path d='M12 6v13'/>",
    "maillet": "<path d='M14 4l6 6'/><path d='M11 7l6 6'/><path d='M12.5 5.5l-4 4 6 6 4-4'/><path d='M10 12l-6 6'/>",
}


def carte(nom: str, description: str, libelle: str, valeur: str, precision: str,
          precision2: str | None = None, serie: str | None = None, legende: str | None = None,
          icone: str | None = None, couleur_precision: str = f'"{GRIS_TEXTE}"',
          variables: str = "") -> tuple[str, str, str]:
    """Carte d'indicateur SVG CARTE_L × CARTE_H : libellé, valeur, une ou deux lignes de
    précision, et en bas à droite soit une mini-courbe hebdomadaire, soit une icône."""
    L, H = CARTE_L, CARTE_H
    bas_droite = ""
    vars_courbe = ""
    if serie:
        vars_courbe, nom_svg = courbe("c_", serie, L - 168, 58, 146, 44)
        bas_droite = f' & {nom_svg} & "<text x=\'{L - 22}\' y=\'{H - 14}\' font-family=\'Segoe UI\' font-size=\'12\' fill=\'{GRIS_MOYEN}\' text-anchor=\'end\'>{legende}</text>"'
    elif icone:
        bas_droite = (f' & "<g transform=\'translate({L - 62},{H - 60}) scale(1.6)\' fill=\'none\' stroke=\'{GRIS_MOYEN}\' '
                      f'stroke-width=\'2\' stroke-linecap=\'round\' stroke-linejoin=\'round\'>{ICONES[icone]}</g>"')
    ligne2 = ""
    if precision2:
        ligne2 = (f' & "<text x=\'22\' y=\'{H - 14}\' font-family=\'Segoe UI\' font-size=\'14\' fill=\'{GRIS_TEXTE}\'>"'
                  f' & {esc("p2")} & "</text>"')
    dax = f"""{variables}
			VAR lib = {libelle}
			VAR val = {valeur}
			VAR p1 = {precision}
			VAR p2 = {precision2 or '""'}
			VAR coul = {couleur_precision}{vars_courbe}
			VAR svg =
				"<svg xmlns='http://www.w3.org/2000/svg' width='{L}' height='{H}' viewBox='0 0 {L} {H}'>"
					& "<rect width='{L}' height='{H}' rx='10' fill='{GRIS_1}'/>"
					& "<text x='22' y='36' font-family='Segoe UI' font-size='16' fill='{GRIS_TEXTE}'>" & {esc("lib")} & "</text>"
					& "<text x='22' y='86' font-family='Segoe UI' font-size='38' font-weight='600' fill='{IVORY}'>" & {esc('IF ( ISBLANK ( val ) || val = "", "—", val )')} & "</text>"
					& "<text x='22' y='{H - 38 if precision2 else H - 24}' font-family='Segoe UI' font-size='14' fill='" & coul & "'>" & {esc("p1")} & "</text>"{ligne2}{bas_droite}
					& "</svg>"
			RETURN {uri("svg")}"""
    return nom, description, dax


# ── Fenêtre active et effectifs ───────────────────────────────────────────────────────────────
FENETRE = f"""
			VAR deb = MAX ( {R}[Début de la fenêtre] )
			VAR fin = MAX ( {R}[Fin de la fenêtre] )
			VAR sess = FILTER ( ALL ( 'Coût des sessions' ), 'Coût des sessions'[jour] >= deb && 'Coût des sessions'[jour] <= fin )"""

CONTROLE = f"""
			VAR pc = {tuile("Du premier coup", "controle")}
			VAR ac = {tuile("Après correction", "controle")}
			VAR tr = {tuile("Tranchés", "controle")}
			VAR n = pc + ac + tr"""


def mesures() -> list[tuple[str, str, str]]:
    m: list[tuple[str, str, str]] = []

    # Page Vue d'ensemble (table Portrait, une ligne : le mart porte les médianes)
    p = lambda col: f"MAX ( Portrait[{col}] )"  # noqa: E731
    m.append(carte(
        "Carte consommation cumulée",
        "Carte 1 de la page Vue d'ensemble : consommation depuis le premier jour mesuré, et nombre de sessions.",
        '"Consommation cumulée"', f'{fr(p("conso_cumulee_m"), 1)} & " M"',
        f'{p("sessions")} & " sessions depuis le " & FORMAT ( MAX ( {R}[Début de la mesure] ), "d mmmm", "fr-FR" )',
        icone="pile"))
    m.append(carte(
        "Carte session typique",
        "Carte 2 de la page Vue d'ensemble : médiane de la consommation par session, et moyenne pour montrer l'écart.",
        '"Session typique (médiane)"', f'{fr(p("mediane_session_m"), 1)} & " M"',
        f'"moyenne : " & {fr(p("moyenne_session_m"), 1)} & " M"'
        f' & IF ( {p("moyenne_session_m")} > {p("mediane_session_m")}, ", tirée par les plus grosses" )',
        icone="milieu"))
    m.append(carte(
        "Carte semaine typique",
        "Carte 3 de la page Vue d'ensemble : médiane de la consommation par semaine close.",
        '"Semaine typique (médiane)"',
        f'IF ( NOT ISBLANK ( {p("mediane_semaine_m")} ), {fr(p("mediane_semaine_m"), 1)} & " M" )',
        f'"sur " & {p("semaines_closes")} + 0 & " semaines closes"', icone="calendrier"))
    m.append(carte(
        "Carte base de connaissances",
        "Carte 4 de la page Vue d'ensemble : pages créées et lecture par le bibliothécaire ; « — » si l'historique de la base n'a pas été lu à l'export.",
        '"Base de connaissances"',
        f'IF ( NOT ISBLANK ( {p("pages_creees")} ), {p("pages_creees")} & " pages créées" )',
        f'IF ( ISBLANK ( {p("pages_creees")} ), "historique non lu à l’export · ", "" ) & "consultée " & {p("consultations")} + 0 & " fois par le bibliothécaire"',
        precision2=f'{fr("100 * " + p("part_bibliothecaire"), 1)} & " % de la consommation des sous-agents"',
        icone="livre"))

    # Page Consommation
    m.append(carte(
        "Carte consommation de la semaine close",
        "Carte 1 de la page Consommation : consommation de la dernière semaine close, médiane de référence (mart) et projet en tête de cette semaine.",
        f'"Consommation de S" & RIGHT ( MAX ( {R}[Dernière semaine close] ), 2 )',
        f'{fr(tuile("Consommation de la semaine", "consommation"), 1)} & " M"',
        f'"médiane de référence " & {fr(tuile("Référence", "consommation"), 1)} & " M"',
        precision2='"en tête : " & [Projet en tête (semaine close)]',
        serie="consommation", legende="consommation / semaine"))
    m.append(carte(
        "Carte fenêtre active",
        "Carte 2 de la page Consommation : consommation, sessions et projets actifs sur la fenêtre active (table Repère).",
        f'"Fenêtre active (" & {semaine_courte("deb")} & " à " & {semaine_courte("fin")} & ")"',
        f'{fr("SUMX ( sess, \'Coût des sessions\'[cout_total_m] )", 1)} & " M"',
        '''COUNTROWS ( sess ) & " sessions · " & COUNTROWS ( DISTINCT ( SELECTCOLUMNS ( sess, "p", RELATED ( Projet[Projet actuel] ) ) ) ) & " projets actifs"''',
        serie="sessions", legende="sessions / semaine", variables=FENETRE))
    m.append(carte(
        "Carte part des sous-agents",
        "Carte 3 de la page Consommation : part des sous-agents dans la consommation de la fenêtre active.",
        '"Part des sous-agents"',
        f'''{fr("100 * DIVIDE ( SUMX ( sess, 'Coût des sessions'[cout_sous_agents_m] ), SUMX ( sess, 'Coût des sessions'[cout_total_m] ) )", 1)} & " %"''',
        '"sur la fenêtre active"',
        serie="part_sous_agents", legende="part des sous-agents / semaine", variables=FENETRE))
    m.append(carte(
        "Carte projets à 80 %",
        "Carte 4 de la page Consommation : nombre de projets qui font 80 % de la consommation de la fenêtre active (Pareto du mart).",
        '"Projets qui font 80 %"',
        '''COUNTROWS ( FILTER ( pp, 'Pareto de la fenêtre'[Dans les 80 %] ) ) & " sur " & COUNTROWS ( pp )''',
        '"sur la fenêtre active"',
        serie="projets_80", legende="projets à 80 % / semaine",
        variables="""
			VAR pp = FILTER ( ALL ( 'Pareto de la fenêtre' ), 'Pareto de la fenêtre'[Axe] = "Projets" )"""))

    # Page Contrôle
    m.append(carte(
        "Carte jalons contrôlés",
        "Carte 1 de la page Contrôle : effectif de la tuile, contrats clos passés par l'évaluateur de jalon.",
        '"Jalons contrôlés"', "FORMAT ( n, \"0\" )", '"clos et passés par l\'évaluateur"',
        icone="loupe", variables=CONTROLE))
    m.append(carte(
        "Carte validés du premier coup",
        "Carte 2 de la page Contrôle : part des jalons validés du premier coup, rapportée à la cible du seed.",
        '"Validés du premier coup"', f'{fr("100 * DIVIDE ( pc, n )")} & " %"',
        f'pc & " sur " & n & " · cible " & {fr("100 * " + tuile("Référence", "controle"))} & " %"',
        icone="coche", variables=CONTROLE))
    m.append(carte(
        "Carte validés après correction",
        "Carte 3 de la page Contrôle : refus réglés par une correction puis une validation de l'évaluateur.",
        '"Validés après correction"', 'FORMAT ( ac, "0" )', '"sur " & ( ac + tr ) & " refus"',
        icone="boucle", variables=CONTROLE))
    m.append(carte(
        "Carte tranchés par Sébastien",
        "Carte 4 de la page Contrôle : refus clos sur décision de Sébastien, sans validation de l'évaluateur.",
        '"Tranchés par Sébastien"', 'FORMAT ( tr, "0" )', '"sur " & ( ac + tr ) & " refus"',
        icone="maillet", variables=CONTROLE))

    # Page Barrières
    evenements = lambda decision: f"""
			VAR ev = FILTER ( ALL ( 'Barrières' ), 'Barrières'[Décision] = "{decision}" )
			VAR parHook = GROUPBY ( ev, 'Barrières'[hook], "@n", SUMX ( CURRENTGROUP (), 1 ) )"""  # noqa: E731
    m.append(carte(
        "Carte demandes de confirmation",
        "Carte 1 de la page Barrières : demandes de confirmation depuis le début de la collecte, contre le nombre attendu pour les sessions exposées (mart).",
        '"Demandes de confirmation"', f'FORMAT ( {tuile("Demandes", "barrieres")}, "0" )',
        f'{fr(tuile("Attendues", "barrieres"))} & " attendues pour " & {tuile("Effectif", "barrieres")} & " sessions"',
        icone="bulle",
        couleur_precision=f'IF ( {tuile("Feu", "barrieres")} = "rouge", "{ROUGE_TEXTE}", "{GRIS_TEXTE}" )'))
    m.append(carte(
        "Carte actions bloquées",
        "Carte 2 de la page Barrières : actions arrêtées par une barrière, par hook.",
        '"Actions bloquées"', 'FORMAT ( COUNTROWS ( ev ), "0" )',
        '''CONCATENATEX ( parHook, 'Barrières'[hook] & " " & [@n], " · ", [@n], DESC )''',
        icone="interdit", variables=evenements("bloque")))
    m.append(carte(
        "Carte signalements sans arrêt",
        "Carte 3 de la page Barrières : avertissements qui n'arrêtent pas l'action, par hook.",
        '"Signalements sans arrêt"', 'FORMAT ( COUNTROWS ( ev ), "0" )',
        '''CONCATENATEX ( parHook, 'Barrières'[hook] & " " & [@n], " · ", [@n], DESC )''',
        icone="drapeau", variables=evenements("signale")))
    m.append(carte(
        "Carte barrières jamais déclenchées",
        "Carte 4 de la page Barrières : hooks actifs sans aucun événement, avec la durée de leur collecte jusqu'à la date d'arrêt.",
        'IF ( COUNTROWS ( zero ) > 1, "Barrières jamais déclenchées", "Barrière jamais déclenchée" )',
        'FORMAT ( COUNTROWS ( zero ), "0" )',
        f'''IF ( COUNTROWS ( zero ) > 0, CONCATENATEX ( zero, Hooks[Hook], ", ", Hooks[Hook], ASC ) & " · " & ( INT ( MAX ( {R}[Maintenant] ) - MINX ( zero, Hooks[Début de collecte] ) ) + 1 ) & " jours de collecte", "aucune" )''',
        icone="sommeil", variables="""
			VAR zero = FILTER ( ALL ( Hooks ), Hooks[actif] = TRUE () && Hooks[evenements] = 0 )"""))

    # Page Détail (filtrée par extraction sur Projet[Nom affiché] : pas de ALL sur les faits)
    m.append(carte(
        "Carte détail fenêtre active",
        "Carte 1 de la page Détail : consommation du projet sur la fenêtre active et sa part du total.",
        '"Fenêtre active (" & ' + semaine_courte("deb") + ' & " à " & ' + semaine_courte("fin") + ' & ")"',
        f'{fr("conso", 1)} & " M"',
        f'{fr("100 * DIVIDE ( conso, total )")} & " % de la fenêtre"',
        variables=f"""
			VAR deb = MAX ( {R}[Début de la fenêtre] )
			VAR fin = MAX ( {R}[Fin de la fenêtre] )
			VAR conso = SUMX ( FILTER ( 'Coût des sessions', 'Coût des sessions'[jour] >= deb && 'Coût des sessions'[jour] <= fin ), 'Coût des sessions'[cout_total_m] ) + 0
			VAR total = SUMX ( FILTER ( ALL ( 'Coût des sessions' ), 'Coût des sessions'[jour] >= deb && 'Coût des sessions'[jour] <= fin ), 'Coût des sessions'[cout_total_m] )"""))
    m.append(carte(
        "Carte détail cumul",
        "Carte 2 de la page Détail : consommation du projet depuis le début de la mesure, et ses sessions.",
        f'"Cumul depuis le " & FORMAT ( MAX ( {R}[Début de la mesure] ), "d mmmm", "fr-FR" )',
        f'''{fr("SUM ( 'Coût des sessions'[cout_total_m] ) + 0", 1)} & " M"''',
        '''COUNTROWS ( 'Coût des sessions' ) + 0 & " sessions"'''))
    m.append(carte(
        "Carte détail jalons",
        "Carte 3 de la page Détail : jalons du projet passés par l'évaluateur, et ceux validés du premier coup.",
        '"Jalons contrôlés"',
        'FORMAT ( COUNTROWS ( FILTER ( Contrats, Contrats[Issue] <> "" && Contrats[Issue] <> "indéterminée" ) ) + 0, "0" )',
        '"dont " & COUNTROWS ( FILTER ( Contrats, Contrats[Issue] = "du premier coup" ) ) + 0 & " du premier coup"'))
    m.append(carte(
        "Carte détail demandes",
        "Carte 4 de la page Détail : demandes de confirmation des barrières dans les sessions du projet.",
        '"Demandes de confirmation"',
        '''FORMAT ( COUNTROWS ( FILTER ( 'Barrières', 'Barrières'[Décision] = "demande" ) ) + 0, "0" )''',
        '''"sur " & COUNTROWS ( 'Barrières' ) + 0 & " événements de barrière"'''))
    return m


# ── Graphiques SVG des pages ──────────────────────────────────────────────────────────────────
def courbe_consommation() -> tuple[str, str, str]:
    """Consommation hebdomadaire, médiane de référence en tirets (page Consommation)."""
    L, H = COURBE_L, COURBE_H
    med = tuile("Référence", "consommation")
    v, nom_svg = courbe("k_", "consommation", 8, 18, L - 16, H - 70, inclure=med, epaisseur=2.5, rayon=5)
    dax = f"""
			VAR med = {med}
			VAR premiere = MINX ( FILTER ( ALL ( {S} ), {S}[Série] = "consommation" ), {S}[Semaine ISO] ){v}
			VAR ymed = {18 + H - 70} - DIVIDE ( med - k_bas, k_haut - k_bas ) * {H - 70}
			VAR svg =
				"<svg xmlns='http://www.w3.org/2000/svg' width='{L}' height='{H}' viewBox='0 0 {L} {H}'>"
					& IF ( NOT ISBLANK ( med ), "<line x1='0' x2='{L}' y1='" & {xy("ymed")} & "' y2='" & {xy("ymed")} & "' stroke='{GRIS_MOYEN}' stroke-width='1.5' stroke-dasharray='6 5'/>" )
					& {nom_svg}
					& "<line x1='0' x2='{L}' y1='{H - 46}' y2='{H - 46}' stroke='{TRAIT}' stroke-width='1'/>"
					& "<text x='0' y='{H - 22}' font-family='Segoe UI' font-size='14' fill='{GRIS_TEXTE}'>S" & RIGHT ( premiere, 2 ) & "</text>"
					& "<text x='{L}' y='{H - 22}' font-family='Segoe UI' font-size='14' fill='{GRIS_TEXTE}' text-anchor='end'>S" & RIGHT ( MAX ( {R}[Dernière semaine close] ), 2 ) & " · S" & RIGHT ( MAX ( {R}[Semaine de Maintenant] ), 2 ) & " en cours</text>"
					& "</svg>"
			RETURN {uri("svg")}"""
    return ("Courbe de consommation", "Consommation par semaine (semaines partielles en tirets), médiane de référence de la tuile en tirets gris.", dax)


def barres_barrieres() -> tuple[str, str, str]:
    """Déclenchements pour 10 sessions par hook, couleur selon la décision, cible en tirets."""
    L, H = BARRES_L, BARRES_H
    x0, lb, pas = 300, L - 300 - 80, 54
    dax = f"""
			VAR cible = {tuile("Référence", "barrieres")}
			VAR h = ADDCOLUMNS ( ALL ( Hooks ), "@t", Hooks[taux_pour_10_sessions] + 0 )
			VAR echelle = MAX ( MAXX ( h, [@t] ), cible ) * 1.1
			VAR rangs =
				ADDCOLUMNS (
					h,
					"@r",
						VAR t0 = [@t]
						VAR h0 = Hooks[Hook]
						RETURN COUNTROWS ( FILTER ( h, [@t] > t0 || ( [@t] = t0 && Hooks[Hook] < h0 ) ) ) + 1
				)
			VAR lignes =
				CONCATENATEX (
					rangs,
					VAR y = 16 + ( [@r] - 1 ) * {pas}
					VAR w = DIVIDE ( [@t], echelle ) * {lb}
					VAR c = SWITCH ( Hooks[Décisions], "demande", "{CLAY}", "bloque", "{OAT}", "{GRIS_MOYEN}" )
					RETURN
						"<text x='0' y='" & ( y + 22 ) & "' font-family='Segoe UI' font-size='17' fill='{IVORY}'>" & {esc("Hooks[Hook]")}
							& "<tspan font-size='14' fill='{GRIS_TEXTE}'> · " & {esc("Hooks[Décisions]")} & "</tspan></text>"
							& IF ( w > 0, "<rect x='{x0}' y='" & y & "' width='" & {xy("w")} & "' height='30' rx='4' fill='" & c & "'/>" )
							& "<text x='" & {xy(f"{x0} + w + 12")} & "' y='" & ( y + 22 ) & "' font-family='Segoe UI' font-size='17' font-weight='600' fill='{IVORY}'>" & {fr("[@t]", 1)} & "</text>",
					"",
					[@r], ASC
				)
			VAR n = COUNTROWS ( h )
			VAR xc = {x0} + DIVIDE ( cible, echelle ) * {lb}
			VAR bas = 16 + n * {pas}
			VAR svg =
				"<svg xmlns='http://www.w3.org/2000/svg' width='{L}' height='{H}' viewBox='0 0 {L} {H}'>"
					& lignes
					& "<line x1='" & {xy("xc")} & "' x2='" & {xy("xc")} & "' y1='4' y2='" & ( bas - 10 ) & "' stroke='{IVORY}' stroke-width='2' stroke-dasharray='6 5'/>"
					& "<text x='" & {xy("xc + 6")} & "' y='" & ( bas + 6 ) & "' font-family='Segoe UI' font-size='14' fill='{IVORY}'>cible " & {fr("cible")} & "</text>"
					& "<g font-family='Segoe UI' font-size='14' fill='{GRIS_CLAIR}'>"
					& "<rect x='0' y='{H - 26}' width='14' height='14' rx='2' fill='{CLAY}'/><text x='22' y='{H - 14}'>demande une confirmation</text>"
					& "<rect x='240' y='{H - 26}' width='14' height='14' rx='2' fill='{OAT}'/><text x='262' y='{H - 14}'>bloque l’action</text>"
					& "<rect x='420' y='{H - 26}' width='14' height='14' rx='2' fill='{GRIS_MOYEN}'/><text x='442' y='{H - 14}'>signale sans arrêter</text>"
					& "</g></svg>"
			RETURN {uri("svg")}"""
    return ("Barres des barrières", "Déclenchements pour 10 sessions exposées, par hook (dim_hook), couleur selon la décision, cible des demandes (mart) en tirets.", dax)


def colonnes_demandes() -> tuple[str, str, str]:
    """Demandes pour 10 sessions par semaine, semaines partielles en clair, cible en tirets."""
    L, H = COLONNES_L, COLONNES_H
    haut_trace = H - 70
    dax = f"""
			VAR cible = {tuile("Référence", "barrieres")}
			VAR s = FILTER ( ALL ( {S} ), {S}[Série] = "demandes_pour_10_sessions" && NOT ISBLANK ( {S}[valeur] ) )
			VAR n = COUNTROWS ( s )
			VAR echelle = MAX ( MAXX ( s, {S}[valeur] ), cible ) * 1.15
			VAR pas = DIVIDE ( {L}, MAX ( n, 1 ) )
			VAR larg = MIN ( pas * 0.5, 90 )
			VAR cols =
				CONCATENATEX (
					s,
					VAR r = RANKX ( s, {S}[Début de semaine], , ASC )
					VAR hb = DIVIDE ( {S}[valeur], echelle ) * {haut_trace}
					VAR x = ( r - 0.5 ) * pas - larg / 2
					RETURN
						"<rect x='" & {xy("x")} & "' y='" & {xy(f"{18 + haut_trace} - hb")} & "' width='" & {xy("larg")} & "' height='" & {xy("hb")} & "' rx='4' fill='{CLAY}' fill-opacity='" & IF ( {S}[Partielle], "0.55", "1" ) & "'/>"
							& "<text x='" & {xy("x + larg / 2")} & "' y='" & {xy(f"{18 + haut_trace} - hb - 8")} & "' font-family='Segoe UI' font-size='16' font-weight='600' fill='{IVORY}' text-anchor='middle'>" & {fr(f"{S}[valeur]", 1)} & "</text>"
							& "<text x='" & {xy("x + larg / 2")} & "' y='{H - 22}' font-family='Segoe UI' font-size='14' fill='{GRIS_TEXTE}' text-anchor='middle'>" & {S}[Semaine (court)] & IF ( {S}[Partielle], " · partielle" ) & "</text>",
					"",
					{S}[Début de semaine], ASC
				)
			VAR yc = {18 + haut_trace} - DIVIDE ( cible, echelle ) * {haut_trace}
			VAR svg =
				"<svg xmlns='http://www.w3.org/2000/svg' width='{L}' height='{H}' viewBox='0 0 {L} {H}'>"
					& "<line x1='0' x2='{L}' y1='" & {xy("yc")} & "' y2='" & {xy("yc")} & "' stroke='{IVORY}' stroke-width='2' stroke-dasharray='6 5'/>"
					& cols
					& "<line x1='0' x2='{L}' y1='{18 + haut_trace}' y2='{18 + haut_trace}' stroke='{TRAIT}' stroke-width='1'/>"
					& "</svg>"
			RETURN IF ( n > 0, {uri("svg")} )"""
    return ("Colonnes des demandes", "Demandes de confirmation pour 10 sessions, par semaine (semaines partielles en clair), cible des demandes en tirets.", dax)


# ── Textes des pages ──────────────────────────────────────────────────────────────────────────
def legende_rendement() -> tuple[str, str, str]:
    """Légende du graphique de rendement (Vue d'ensemble) : une pastille par série de la vue choisie
    (barre pleine, trait plein ou pointillés), dans les couleurs du graphique, et le rappel de
    l'unité. Une image et non la légende native : celle-ci listerait aussi les séries vides."""
    BARRE, TRAIT_, TIRETS = "barre", "trait", "tirets"
    vues = {
        "Cumul": [(BARRE, CLAY, "Tokens consommés depuis le début (axe de gauche)"),
                  (TRAIT_, SKY, "Jalons livrés depuis le début (axe de droite)")],
        "Croissance": [(TRAIT_, CLAY, "Part des tokens déjà consommée"),
                       (TRAIT_, SKY, "Part des jalons déjà livrée")],
        "Par semaine": [(BARRE, CLAY, "Tokens consommés dans la semaine (axe de gauche)"),
                        (TRAIT_, SKY, "Jalons livrés dans la semaine (axe de droite)")],
        "Coût par jalon": [(TRAIT_, OAT, "Depuis le début"), (TIRETS, GRIS_MOYEN, "Semaine par semaine")],
        "Coût d'une heure": [(TRAIT_, OAT, "Millions de tokens pour une heure de travail de Claude")],
    }
    H, y = LEGENDE_H, LEGENDE_H // 2

    def pastille(genre: str, teinte: str, x: int) -> str:
        if genre == BARRE:
            return f"<rect x='{x}' y='{y - 7}' width='22' height='14' rx='2' fill='{teinte}'/>"
        tirets = " stroke-dasharray='5 4'" if genre == TIRETS else ""
        return f"<line x1='{x}' x2='{x + 22}' y1='{y}' y2='{y}' stroke='{teinte}' stroke-width='3'{tirets}/>"

    branches = []
    for vue, series in vues.items():
        x, morceaux = 0, []
        for genre, teinte, libelle in series:
            morceaux.append(pastille(genre, teinte, x)
                            + f"<text x='{x + 30}' y='{y + 5}' font-family='Segoe UI' font-size='14' fill='{GRIS_CLAIR}'>{libelle}</text>")
            x += 30 + int(len(libelle) * 7.4) + 36
        branches.append(f'"{vue}", "' + "".join(morceaux).replace('"', '""') + '"')
    dax = f"""
			VAR vue = [Vue du rendement choisie]
			VAR series = SWITCH ( vue, {", ".join(branches)} )
			VAR svg =
				"<svg xmlns='http://www.w3.org/2000/svg' width='{LEGENDE_L}' height='{H}' viewBox='0 0 {LEGENDE_L} {H}'>"
					& series
					& "<text x='{LEGENDE_L}' y='{y + 5}' font-family='Segoe UI' font-size='13' fill='{GRIS_TEXTE}' text-anchor='end'>M = millions de tokens</text>"
					& "</svg>"
			RETURN {uri("svg")}"""
    return ("Légende du rendement", "Légende du graphique de rendement de la Vue d'ensemble : séries de la vue choisie, et unité.", dax)


def textes() -> list[tuple[str, str, str]]:
    return [
        ("Titre du détail",
         "Titre de la page Détail : le projet atteint par extraction, sous son nom affiché.",
         """
			VAR p = SELECTEDVALUE ( Projet[Nom affiché] )
			RETURN IF ( ISBLANK ( p ), "Détail d’un projet : clic droit sur un projet d’une page thème, puis Extraire", "Projet " & p )"""),
        ("Titre du cumul",
         "Titre du bloc « pour mémoire » de la page Consommation : cumul depuis le début de la mesure (table Repère).",
         f"""
			"Pour mémoire : cumul depuis le " & FORMAT ( MAX ( {R}[Début de la mesure] ), "d mmmm", "fr-FR" )"""),
        ("Couleur du Pareto",
         "Couleur d'une barre du Pareto : Clay dans les 80 %, Clay foncé au-delà.",
         f"""
			IF ( SELECTEDVALUE ( 'Pareto de la fenêtre'[Dans les 80 %] ) = TRUE (), "{CLAY}", "{CLAY_FONCE}" )"""),
    ]


# ── Écriture TMDL ─────────────────────────────────────────────────────────────────────────────
def bloc_mesure(nom: str, description: str, dax: str, image: bool) -> str:
    nom_tmdl = "'" + nom.replace("'", "''") + "'"
    corps = dax if dax.startswith("\n") else "\n" + dax
    lignes = [f"\t/// {description}", f"\tmeasure {nom_tmdl} ={corps}",
              f"\t\tdisplayFolder: {'Images' if image else 'Textes'}",
              f"\t\tlineageTag: {uuid.uuid5(uuid.NAMESPACE_URL, 'harness-monitoring/indicateurs/' + nom)}"]
    if image:
        lignes.append("\t\tdataCategory: ImageUrl")
    return "\n".join(lignes) + "\n"


def ecrire() -> int:
    images = mesures() + [courbe_consommation(), barres_barrieres(), colonnes_demandes(), legende_rendement()]
    blocs = [bloc_mesure(n, d, x, True) for n, d, x in images]
    blocs += [bloc_mesure(n, d, x, False) for n, d, x in textes()]
    tag = lambda s: uuid.uuid5(uuid.NAMESPACE_URL, "harness-monitoring/indicateurs/" + s)  # noqa: E731
    contenu = (
        "/// Mesures des pages Vue d'ensemble, Consommation, Contrôle, Barrières et Détail : cartes d'indicateurs et graphiques SVG, titres. "
        "Générée par outils/generer_mesures_pages.py : ne pas éditer à la main. Table sans données (une ligne technique).\n"
        "table Indicateurs\n"
        f"\tlineageTag: {tag('table')}\n\n"
        + "\n".join(blocs)
        + "\n\t/// Ligne technique : la table ne porte que des mesures.\n"
        "\tcolumn ligne\n"
        "\t\tdataType: int64\n"
        "\t\tisHidden\n"
        "\t\tformatString: 0\n"
        f"\t\tlineageTag: {tag('ligne')}\n"
        "\t\tsummarizeBy: none\n"
        "\t\tsourceColumn: [ligne]\n\n"
        "\t\tannotation SummarizationSetBy = Automatic\n\n"
        "\tpartition Indicateurs = calculated\n"
        "\t\tmode: import\n"
        "\t\tsource = ROW ( \"ligne\", 1 )\n\n"
        "\tannotation PBI_Id = indicateurs\n"
    )
    FICHIER.write_text(contenu, encoding="utf-8", newline="\n")
    modele = MODELE.read_text(encoding="utf-8")
    if "ref table Indicateurs" not in modele:
        modele = modele.replace("ref table 'Noms réels'", "ref table 'Noms réels'\nref table Indicateurs", 1)
        MODELE.write_text(modele, encoding="utf-8", newline="\n")
    return len(blocs)


if __name__ == "__main__":
    print(f"Indicateurs.tmdl : {ecrire()} mesures")
