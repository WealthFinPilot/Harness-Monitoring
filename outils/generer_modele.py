"""Écrit le modèle sémantique (TMDL) depuis le schéma des Parquet de donnees/mart/ (jalon 7).

Ce que fait le script, dans l'ordre :
1. il lit les noms et les types des colonnes dans les Parquet : le TMDL ne peut donc pas déclarer
   une colonne que dbt ne livre pas (l'erreur sort ici, pas au rafraîchissement dans Desktop) ;
2. il écrit un fichier .tmdl par table : mesures, colonnes, puis une partition Power Query (langage M) qui
   lit le Parquet par le paramètre « Dossier des marts » ;
3. il réécrit relationships.tmdl et la liste des tables de model.tmdl, et supprime les tables que
   TABLES ne nomme plus.
Restent écrits à la main et jamais touchés : database.tmdl, expressions.tmdl (paramètres, filtrés au
commit) et la table « Noms réels ».

Convention : une colonne montrée au lecteur porte un nom français ; une colonne technique garde le
nom du mart et reste masquée. Une mesure ne porte jamais le nom d'une colonne de sa table, casse
ignorée : Desktop refuserait d'ouvrir le PBIP.

Les cartes, les titres et les tableaux à badge sont des images : une mesure rend du HTML enveloppé
dans un SVG (balise foreignObject). Elle ne fait que disposer des textes composés en dbt
(fait_titres, fait_cartes…) : aucun chiffre, aucun seuil, aucune règle ici. Pour changer une
phrase, modifier le mart ; pour changer une taille, modifier outils/charte_console.py, que lisent
aussi les générateurs de pages.

Usage : .venv/Scripts/python outils/generer_modele.py
"""
from __future__ import annotations

import re
import sys
import uuid
from pathlib import Path

import duckdb

from charte_console import (ARGILE, CARTE, CIEL, DISCRET, ENCRE, IMAGES, NEUTRE, POLICE, POLICE_CONSOLE, SECONDAIRE,
                            TEXTE, TRAIT, VIOLET)

RACINE = Path(__file__).resolve().parents[1]
MARTS = RACINE / "donnees" / "mart"
DEFINITION = RACINE / "powerbi" / "HarnessMonitoring.SemanticModel" / "definition"
ESPACE = uuid.UUID("c55b8409-f7f1-44ea-a9bd-94708cd9fd16")  # lineageTag stables d'une génération à l'autre
A_LA_MAIN = {"Noms réels"}

# type DuckDB -> (dataType TMDL, type Power Query)
TYPES = {"VARCHAR": ("string", "type text"), "BIGINT": ("int64", "Int64.Type"), "INTEGER": ("int64", "Int64.Type"),
         "DOUBLE": ("double", "type number"), "BOOLEAN": ("boolean", "type logical"), "DATE": ("dateTime", "type date")}
DOLLAR_0, DOLLAR_1, DOLLAR_2 = '#,0" $"', '#,0.0" $"', '#,0.00" $"'
BADGES = {"vert": "#3FC45C", "orange": "#E0A63A", "rouge": "#E5604D", "gris": DISCRET}


# ── Briques DAX ───────────────────────────────────────────────────────────────────────────────
def esc(expr: str) -> str:
    """Échappement XML d'un texte venu des données : un « & » nu rendrait l'image illisible."""
    return f'SUBSTITUTE ( SUBSTITUTE ( SUBSTITUTE ( {expr}, "&", "&amp;" ), "<", "&lt;" ), ">", "&gt;" )'


def xy(expr: str) -> str:
    """Coordonnée SVG : point décimal, quelle que soit la langue du rapport."""
    return f'FORMAT ( {expr}, "0.0", "en-US" )'


def image(largeur: str | int, hauteur: str | int, corps: str, variables: str = "") -> str:
    """Mesure image : le HTML « corps » dans un SVG de la taille du visuel.

    % et # sont encodés en dernier : nus dans une URI de données, ils la coupent."""
    l, h = (f'" & {x} & "' if isinstance(x, str) else str(x) for x in (largeur, hauteur))
    return (f"{variables}\nVAR corps = {corps}\nVAR svg =\n"
            f"\t\"<svg xmlns='http://www.w3.org/2000/svg' width='{l}' height='{h}' viewBox='0 0 {l} {h}'>\"\n"
            f"\t\t& \"<foreignObject width='{l}' height='{h}'><div xmlns='http://www.w3.org/1999/xhtml' style='width:{l}px;"
            f"height:{h}px;font-family:{POLICE};color:{TEXTE};font-size:20px;line-height:28px'>\"\n"
            "\t\t& corps & \"</div></foreignObject></svg>\"\n"
            'RETURN "data:image/svg+xml;utf8," & SUBSTITUTE ( SUBSTITUTE ( svg, "%", "%25" ), "#", "%23" )').strip()


STYLE_CARTE = f"background:{CARTE};box-sizing:border-box;padding:20px 24px"
STYLE_TITRE = "font-size:21px;font-weight:600;line-height:28px"
STYLE_BADGE = "display:inline-block;box-sizing:border-box;height:30px;line-height:28px;padding:0 12px;font-size:17px;font-weight:600"


def badge(texte: str, couleur: str) -> str:
    """Étiquette encadrée ; texte et couleur sont des expressions DAX."""
    return (f"\"<span style='{STYLE_BADGE};color:\" & {couleur} & \";border:1px solid \" & {couleur} & \"'>\" & "
            f"{esc(texte)} & \"</span>\"")


def couleur_badge(expr: str) -> str:
    choix = ", ".join(f'"{nom}", "{hexa}"' for nom, hexa in BADGES.items() if nom != "gris")
    return f'SWITCH ( {expr}, {choix}, "{BADGES["gris"]}" )'


def cellule(contenu: str, droite: bool = False, entete: bool = False, largeur: str = "") -> str:
    """Cellule de tableau HTML ; contenu = expression DAX déjà échappée."""
    style = f"padding:0 10px;border-bottom:1px solid {TRAIT};text-align:{'right' if droite else 'left'}"
    style += f";color:{DISCRET};font-size:17px;font-weight:400;height:36px" if entete else ";height:{H}px"
    return f"\"<td style='{style}{';width:' + largeur if largeur else ''}'>\" & {contenu} & \"</td>\""


def tableau(titre: str, entetes: list[tuple[str, bool, str]], cellules: list[str], source: str, tri: str,
            hauteur: int, note: str | None = None) -> str:
    """Carte contenant un titre et un tableau HTML, une ligne par ligne de « source »."""
    tete = " & ".join(cellule(t, d, True, w) for t, d, w in entetes)
    ligne = " & ".join(c.replace("{H}", str(hauteur)) for c in cellules)
    corps = (f"\"<div style='{STYLE_CARTE};height:100%'><div style='{STYLE_TITRE}'>{titre}</div>"
             "<table style='width:100%;border-collapse:collapse;margin-top:6px'><tr>\"\n"
             f"\t& {tete} & \"</tr>\"\n\t& CONCATENATEX ( {source}, \"<tr>\" & {ligne} & \"</tr>\", \"\", {tri} )\n"
             "\t& \"</table>\"")
    if note:
        corps += f"\n\t& \"<div style='margin-top:12px;color:{DISCRET};font-size:17px;line-height:24px'>\" & {esc(note)} & \"</div>\""
    return corps + "\n\t& \"</div>\""


def titre_de(cle: str, colonne: str) -> str:
    """Texte de fait_titres pour une clé, hors de tout filtre de visuel."""
    return f'LOOKUPVALUE ( Titres[{colonne}], Titres[cle], "{cle}" )'


# ── Mesures ───────────────────────────────────────────────────────────────────────────────────
class Mesure:
    def __init__(self, nom: str, description: str, dax: str, format_: str | None = None, img: bool = False):
        self.nom, self.description, self.dax, self.format, self.img = nom, description, dax.strip(), format_, img


def dim(nom: str) -> tuple[int, int]:
    return IMAGES[nom]


def bloc_titre(titre: str, sous_titre: str) -> str:
    return (f"\"<div style='font-family:{POLICE_CONSOLE};font-size:34px;font-weight:700;line-height:44px;white-space:nowrap'>\" & "
            f"{esc(titre)} & \"</div><div style='color:{SECONDAIRE};margin-top:6px;white-space:nowrap'>\" & {esc(sous_titre)} & \"</div>\"")


def une_ligne(expr: str, style: str) -> str:
    return f"\"<div style='white-space:nowrap;{style}'>\" & {esc(expr)} & \"</div>\""


M_TITRES = [
    Mesure("Image du titre", "Titre et sous-titre d'une page (filtrer sur cle).",
           image(*dim("titre"), bloc_titre("SELECTEDVALUE ( Titres[titre] )", "SELECTEDVALUE ( Titres[sous_titre] )")), img=True),
    Mesure("Image du pied", "Note de bas de page : unité, limites de lecture (filtrer sur cle).",
           image(*dim("pied"), une_ligne("SELECTEDVALUE ( Titres[pied] )", f"color:{DISCRET};font-size:18px")), img=True),
    Mesure("Image du titre de bloc", "Titre d'un bloc de page (filtrer sur cle).",
           image(*dim("titre_bloc"), une_ligne("SELECTEDVALUE ( Titres[titre] )", STYLE_TITRE)), img=True),
    Mesure("Image du sous-titre", "Phrase de lecture d'un graphique (filtrer sur cle).",
           image(*dim("sous_titre"), une_ligne("SELECTEDVALUE ( Titres[sous_titre] )", f"color:{SECONDAIRE}")), img=True),
    Mesure("Image du sous-titre étroit", "Phrase de lecture d'un graphique en demi-largeur, sur deux lignes (filtrer sur cle).",
           image(*dim("sous_titre_etroit"), f"\"<div style='color:{SECONDAIRE};font-size:18px;line-height:25px'>\" & {esc('SELECTEDVALUE ( Titres[sous_titre] )')} & \"</div>\""), img=True),
    Mesure("Texte du bloc", "Texte de remplacement des images de texte : ce qu'elles écrivent, pour un lecteur d'écran.",
           'CONCATENATEX ( { SELECTEDVALUE ( Titres[titre] ), SELECTEDVALUE ( Titres[sous_titre] ), SELECTEDVALUE ( Titres[pied] ) }, [Value], " " )'),
]

M_REPERE = [
    Mesure("Image de la mention", "Date d'arrêt des données, en haut à droite de chaque page.",
           image(*dim("mention"), une_ligne("SELECTEDVALUE ( 'Repère'[arret_texte] )",
                                            f"font-family:{POLICE_CONSOLE};font-size:17px;color:{DISCRET};text-align:right")), img=True),
    Mesure("Texte de la mention", "Texte de remplacement de la mention.",
           "SELECTEDVALUE ( 'Repère'[arret_texte] )"),
]

_l, _h, _col = ({p: IMAGES[f"cartes_{p}"][i] for p in ("synthese", "vue")} for i in (0, 1, 2))
par_page = lambda d: "SWITCH ( page, " + ", ".join(f'"{p}", "{v}"' for p, v in d.items()) + " )"
M_CARTES = [
    Mesure("Image des cartes", "Toutes les cartes d'une page (filtrer sur page) : titre, valeur, détail et état, composés en dbt.",
           image("largeur", "hauteur",
                 "\"<div style='display:grid;gap:18px;height:100%;grid-auto-rows:1fr;grid-template-columns:repeat(\" & colonnes & \",1fr)'>\"\n"
                 "\t& CONCATENATEX ( Cartes,\n"
                 "\t\tVAR ton = " + couleur_badge("Cartes[couleur]") + "\n"
                 "\t\tRETURN\n"
                 f"\t\t\t\"<div style='{STYLE_CARTE};padding:16px 24px;font-size:18px;line-height:25px'><div style='{STYLE_TITRE};white-space:nowrap'>\" & {esc('Cartes[titre]')}\n"
                 "\t\t\t\t& \"</div><div style='font-size:40px;font-weight:600;line-height:48px;margin-top:6px'>\" & " + esc("Cartes[valeur]") + "\n"
                 f"\t\t\t\t& \"</div><div style='color:{SECONDAIRE}'>\" & " + esc("Cartes[detail]") + "\n"
                 "\t\t\t\t& IF ( NOT ISBLANK ( Cartes[detail_2] ), \"<br/>\" & "
                 + esc("Cartes[detail_2]") + " )\n"
                 "\t\t\t\t& \"</div>\" & IF ( NOT ISBLANK ( Cartes[badge] ), \"<div style='margin-top:10px'>\" & " + badge("Cartes[badge]", "ton") + " & \"</div>\" ) & \"</div>\",\n"
                 "\t\t\"\", Cartes[rang], ASC )\n\t& \"</div>\"",
                 "VAR page = SELECTEDVALUE ( Cartes[page] )\n"
                 f"VAR largeur = {par_page(_l)}\nVAR hauteur = {par_page(_h)}\nVAR colonnes = {par_page(_col)}"), img=True),
    Mesure("Texte des cartes", "Texte de remplacement des cartes.",
           'CONCATENATEX ( Cartes, Cartes[titre] & " : " & Cartes[valeur] & ", " & Cartes[detail] & " " & Cartes[detail_2] & IF ( NOT ISBLANK ( Cartes[badge] ), " (" & Cartes[badge] & ")" ), ". ", Cartes[rang], ASC )'),
]

M_RECOMMANDATIONS = [
    Mesure("Image des recommandations", "Recommandations de l'auteur, chacune avec le chiffre qui la situe.",
           image(*dim("recommandations"),
                 f"\"<div style='{STYLE_CARTE};height:100%'><div style='{STYLE_TITRE}'>Recommandations</div>"
                 "<div style='display:grid;gap:32px;grid-template-columns:repeat(4,1fr);margin-top:12px;font-size:19px;line-height:26px'>\"\n"
                 f"\t& CONCATENATEX ( Recommandations, \"<div style='border-left:2px solid {ARGILE};padding-left:14px'><div>\" & {esc('Recommandations[texte]')}\n"
                 f"\t\t& \"</div><div style='color:{DISCRET};font-size:17px;line-height:23px;margin-top:4px'>\" & {esc('Recommandations[repere]')} & \"</div></div>\", \"\", Recommandations[rang], ASC )\n"
                 "\t& \"</div></div>\""), img=True),
    Mesure("Texte des recommandations", "Texte de remplacement des recommandations.",
           'CONCATENATEX ( Recommandations, Recommandations[texte] & " " & Recommandations[repere], ". ", Recommandations[rang], ASC )'),
]

_usd = lambda expr, motif="0.00": f'FORMAT ( {expr}, "{motif}", "fr-FR" ) & UNICHAR ( 160 ) & "$"'
_X = lambda v: xy(f"110 + DIVIDE ( {v}, fin ) * 415")
M_MOIS = [
    Mesure("Image du coût par exigence", "Médiane (point) et intervalle (trait) du coût par exigence validée, six derniers mois mesurés. "
           "Bornes lues dans l'export, axe calé sur la plus haute.",
           image(*dim("cout_exigence"),
                 f"\"<div style='{STYLE_CARTE};height:100%'><div style='{STYLE_TITRE}'>\" & {esc(titre_de('synthese_indice', 'titre'))}\n"
                 "\t& \"</div><svg xmlns='http://www.w3.org/2000/svg' width='550' height='262' viewBox='0 0 550 262' style='display:block;margin-top:8px'>\"\n"
                 "\t& CONCATENATEX ( GENERATESERIES ( 0, fin, pas ),\n"
                 f"\t\t\"<line x1='\" & {_X('[Value]')} & \"' x2='\" & {_X('[Value]')} & \"' y1='5' y2='230' stroke='{TRAIT}'/><text x='\" & {_X('[Value]')}\n"
                 f"\t\t\t& \"' y='254' fill='{DISCRET}' font-size='17' text-anchor='middle'>\" & {_usd('[Value]', '0')} & \"</text>\", \"\" )\n"
                 "\t& CONCATENATEX ( lignes,\n"
                 "\t\tVAR y = 5 + ( RANKX ( lignes, Mois[mois], , ASC ) - 0.4 ) * haut_ligne\n"
                 "\t\tRETURN\n"
                 f"\t\t\t\"<text x='0' y='\" & {xy('y + 6')} & \"' fill='{TEXTE}' font-size='19'>\" & {esc('Mois[mois_libelle]')} & \"</text>\"\n"
                 "\t\t\t\t& IF ( NOT ISBLANK ( Mois[bas] ) && NOT ISBLANK ( Mois[haut] ),\n"
                 f"\t\t\t\t\t\"<line x1='\" & {_X('Mois[bas]')} & \"' x2='\" & {_X('Mois[haut]')} & \"' y1='\" & {xy('y')} & \"' y2='\" & {xy('y')} & \"' stroke='{CIEL}' stroke-width='2'/>\" )\n"
                 f"\t\t\t\t& \"<circle cx='\" & {_X('Mois[valeur]')} & \"' cy='\" & {xy('y')} & \"' r='8' fill='{CIEL}' stroke='{CARTE}' stroke-width='2'/>\"\n"
                 f"\t\t\t\t& \"<text x='\" & {_X('Mois[valeur]')} & \"' y='\" & {xy('y - 13')} & \"' fill='{TEXTE}' font-size='18' text-anchor='middle'>\" & {_usd('Mois[valeur]')} & \"</text>\",\n"
                 "\t\t\"\" )\n"
                 f"\t& \"</svg><div style='color:{DISCRET};font-size:17px;line-height:23px;margin-top:4px'>\" & {esc(titre_de('synthese_indice', 'sous_titre'))} & \"</div></div>\"",
                 "VAR lignes = TOPN ( 6, FILTER ( Mois, Mois[mesure] = \"indice\" && NOT ISBLANK ( Mois[valeur] ) ), Mois[mois], DESC )\n"
                 "VAR sommet = MAXX ( lignes, MAX ( Mois[haut], Mois[valeur] ) )\n"
                 "VAR pas = MAX ( 1, ROUNDUP ( sommet / 6, 0 ) )\n"
                 "VAR fin = MAX ( pas, CEILING ( sommet, pas ) )\n"
                 "VAR haut_ligne = DIVIDE ( 224, COUNTROWS ( lignes ) )"), img=True),
    Mesure("Texte du coût par exigence", "Texte de remplacement du graphique du coût par exigence.",
           titre_de("synthese_indice", "titre") + " & \". \" & CONCATENATEX ( FILTER ( Mois, Mois[mesure] = \"indice\" ), Mois[mois_libelle] & \" : \" & "
           + _usd("Mois[valeur]") + " & \", de \" & " + _usd("Mois[bas]") + " & \" à \" & " + _usd("Mois[haut]") + ", \" ; \", Mois[mois], ASC )"),
]

# Une barre par mois, ramenée à 100 % des livrables vérifiés : la limite entre les deux premières
# couleurs et la troisième est le taux suivi. Les deux traits pleins sont les bornes du mois.
_V = lambda c: f"'Validation par mois'[{c}]"
_XV = lambda v: f"( 110 + ( {v} ) * 350 )"


def _segment(debut: str, part: str, teinte: str) -> str:
    """Morceau de barre et son effectif, omis s'il est nul."""
    return (f"IF ( {_V(part)}, \"<rect x='\" & {xy(_XV(f'DIVIDE ( {debut}, {_V("n")} )'))} & \"' y='\" & {xy('y')} & \"' width='\" & {xy(f'DIVIDE ( {_V(part)}, {_V("n")} ) * 350 - 2')}"
            f" & \"' height='26' fill='{teinte}'/><text x='\" & {xy(_XV(f'DIVIDE ( {debut}, {_V("n")} )') + ' + 8')} & \"' y='\" & {xy('y + 19')}"
            f" & \"' fill='{ENCRE}' font-size='16' font-weight='600'>\" & {_V(part)} & \"</text>\" )")


def _borne(taux: str, mot: str, ancre: str) -> str:
    """Repère d'une borne sous la barre, son étiquette à l'extérieur. Un min à zéro s'écrit vers la
    droite, sinon il couvrirait le mois."""
    x = xy(_XV(_V(taux)))
    sens = lambda gauche, droite: f'IF ( {_V(taux)}, {gauche}, {droite} )' if ancre == "end" else droite
    return (f"\"<line x1='\" & {x} & \"' x2='\" & {x} & \"' y1='\" & {xy('y + 28')} & \"' y2='\" & {xy('y + 45')} & \"' stroke='{TEXTE}' stroke-width='2'/>"
            f"<text x='\" & {xy(_XV(_V(taux)) + ' + ' + sens('-6', '6'))} & \"' y='\" & {xy('y + 44')} & \"' fill='{SECONDAIRE}' font-size='15' text-anchor='\" & {sens('"end"', '"start"')} & \"'>{mot} \" & {_pct(_V(taux))} & \"</text>\"")


_pct = lambda expr: f'FORMAT ( 100 * {expr}, "0" ) & UNICHAR ( 160 ) & "%"'
_legende = "".join(f"<rect x='{x}' y='4' width='13' height='13' fill='{teinte}'/><text x='{x + 20}' y='16' fill='{SECONDAIRE}' font-size='16'>{mot}</text>"
                   for x, teinte, mot in ((0, CIEL, "Du premier coup"), (165, ARGILE, "Après correction"), (335, VIOLET, "Tranché par moi")))
M_VALIDATION = [
    Mesure("Image de la validation", "Répartition des livrables vérifiés, trois derniers mois, face à l'objectif et à ses bornes. Taux et bornes calculés en dbt.",
           image(*dim("validation"),
                 f"\"<div style='{STYLE_CARTE};height:100%'><div style='{STYLE_TITRE}'>\" & {esc(titre_de('synthese_validation', 'titre'))}\n"
                 f"\t& \"</div><svg xmlns='http://www.w3.org/2000/svg' width='550' height='246' viewBox='0 0 550 246' style='display:block;margin-top:8px'>{_legende}\"\n"
                 "\t& CONCATENATEX ( lignes,\n"
                 f"\t\tVAR y = 52 + ( RANKX ( lignes, {_V('mois_iso')}, , ASC ) - 1 ) * 66\n"
                 "\t\tRETURN\n"
                 f"\t\t\t\"<text x='0' y='\" & {xy('y + 12')} & \"' fill='{TEXTE}' font-size='19'>\" & {esc(_V('mois_libelle'))} & \"</text><text x='0' y='\" & {xy('y + 36')} & \"' fill='{TEXTE}' font-size='19' font-weight='600'>\" & {_pct(_V('taux'))} & \"</text>\"\n"
                 f"\t\t\t& {_segment('0', 'premier_coup', CIEL)}\n"
                 f"\t\t\t& {_segment(_V('premier_coup'), 'apres_correction', ARGILE)}\n"
                 f"\t\t\t& {_segment(_V('premier_coup') + ' + ' + _V('apres_correction'), 'tranche', VIOLET)}\n"
                 f"\t\t\t& {_borne('taux_mini', 'min', 'end')}\n"
                 f"\t\t\t& {_borne('taux_maxi', 'max', 'start')},\n"
                 "\t\t\"\" )\n"
                 f"\t& \"<line x1='\" & {xy(_XV('cible'))} & \"' x2='\" & {xy(_XV('cible'))} & \"' y1='43' y2='246' stroke='{TEXTE}' stroke-width='1.5' stroke-dasharray='5 4'/><text x='\" & {xy(_XV('cible'))} & \"' y='38' fill='{TEXTE}' font-size='16' text-anchor='middle'>\" & {esc(titre_de('synthese_validation', 'pied'))}\n"
                 f"\t& \"</text></svg><div style='color:{DISCRET};font-size:16px;line-height:21px;margin-top:4px'>\" & {esc(titre_de('synthese_validation', 'sous_titre'))} & \"</div></div>\"",
                 f"VAR lignes = TOPN ( 3, FILTER ( 'Validation par mois', {_V('n')} ), {_V('mois_iso')}, DESC )\n"
                 f"VAR cible = MAXX ( lignes, {_V('cible')} )"), img=True),
    Mesure("Texte de la validation", "Texte de remplacement du graphique de validation.",
           titre_de("synthese_validation", "titre") + f" & \", \" & " + titre_de("synthese_validation", "pied") + f" & \". \" & CONCATENATEX ( 'Validation par mois', {_V('mois_libelle')} & \" : \" & {_V('premier_coup')} & \" du premier coup, \" & {_V('apres_correction')} & \" après correction, \" & {_V('tranche')} & \" tranchés par moi, min \" & {_pct(_V('taux_mini'))} & \", max \" & {_pct(_V('taux_maxi'))}, \" ; \", {_V('mois_iso')}, ASC )"),
]

M_CONDUITE = [
    Mesure("Image de la conduite", "Poids des échanges avec l'IA, dernier mois clos et mois en cours ; « nette » vient de l'export seul.",
           image(*dim("conduite"),
                 tableau(f"\" & {esc(titre_de('conduite', 'titre'))} & \"",
                         [('""', False, "50%"), ("entete_1", True, "16%"), ("entete_2", True, "16%"), ("entete_3", False, "")],
                         [cellule(esc("Conduite[libelle]") + f" & \"<span style='color:{DISCRET};font-size:17px'> · \" & " + esc("Conduite[explication]") + " & \"</span>\""),
                          cellule(esc("CALCULATE ( SELECTEDVALUE ( Conduite[texte] ), ALL ( Conduite ), Conduite[mesure] = m, Conduite[ordre_colonne] = 1 )"), True),
                          cellule(esc("CALCULATE ( SELECTEDVALUE ( Conduite[texte] ), ALL ( Conduite ), Conduite[mesure] = m, Conduite[ordre_colonne] = 2 )"), True),
                          cellule("IF ( Conduite[changement], " + badge("Conduite[texte]", f'IF ( CONTAINSSTRING ( Conduite[texte], "baisse" ), "{BADGES["vert"]}", "{BADGES["orange"]}" )')
                                  + f", \"<span style='color:{DISCRET}'>\" & " + esc("Conduite[texte]") + " & \"</span>\" )")],
                         "FILTER ( Conduite, Conduite[ordre_colonne] = 3 )", "Conduite[ordre], ASC", 33, titre_de("conduite", "sous_titre"))
                 .replace(', "<tr>" & ', ', VAR m = Conduite[mesure] RETURN "<tr>" & '),
                 "\n".join(f"VAR entete_{i} = CALCULATE ( SELECTEDVALUE ( Conduite[colonne] ), ALL ( Conduite ), Conduite[ordre_colonne] = {i} )"
                           for i in (1, 2, 3))), img=True),
    Mesure("Texte de la conduite", "Texte de remplacement du tableau de conduite.",
           'CONCATENATEX ( Conduite, Conduite[libelle] & ", " & Conduite[colonne] & " : " & Conduite[texte], " ; ", Conduite[ordre], ASC, Conduite[ordre_colonne], ASC )'),
]

_B = "'Garde-fous'"
_nb = lambda c: f'FORMAT ( {_B}[{c}], "0" )'
# Libellé clair, puis le nom technique du hook en petit : le lecteur lit le premier, l'auteur retrouve le second.
NOM_GARDE_FOU = esc(f"{_B}[libelle]") + f" & \"<span style='color:{DISCRET};font-size:17px'> · \" & " + esc(f"{_B}[hook]") + " & \"</span>\""
M_BARRIERES = [
    Mesure("Image des demandes", "Garde-fous qui demandent un accord : réponses, et proposition écrite par le script.",
           image(*dim("demandes"),
                 tableau("Quand l'IA doit demander mon accord",
                         [('"Avant de…"', False, "30%"), ('"Demandes"', True, "9%"), ('"Réponses connues"', True, "12%"), ('"Accords"', True, "9%"),
                          ('"Refus"', True, "8%"), ('"Sans réponse connue"', True, "14%"), ('"Proposé en " & nom_mois', False, "")],
                         [cellule(NOM_GARDE_FOU)] + [cellule(_nb(c), True) for c in ("demandes", "connues", "acceptees", "refusees", "inconnues")]
                         + [cellule(f"IF ( {_B}[proposition] = \"—\", \"—\", " + badge(f"{_B}[proposition]", f'"{BADGES["orange"]}"') + " )")],
                         f"FILTER ( {_B}, {_B}[demande] )", f"{_B}[hook], ASC", 48, titre_de("barrieres_note", "sous_titre")),
                 "VAR nom_mois = LOWER ( MAXX ( TOPN ( 1, ALL ( Mois ), Mois[mois], DESC ), Mois[mois_libelle] ) )"), img=True),
    Mesure("Image des blocages", "Garde-fous qui arrêtent ou avertissent sans demander.",
           image(*dim("blocages"),
                 tableau("Quand l'IA est arrêtée ou avertie sans me demander",
                         [('"Ce qui est protégé"', False, "39%"), ('"Effet"', False, "18%"), ('"Déclenchements"', True, "14%"), ('"Suivi depuis"', False, "")],
                         [cellule(NOM_GARDE_FOU), cellule(esc(f"{_B}[effet]")), cellule(esc(f"{_B}[declenchements_texte]"), True),
                          cellule(f'FORMAT ( {_B}[journalise_depuis], "yyyy-mm-dd" )')],
                         f"FILTER ( {_B}, NOT {_B}[demande] )", f"{_B}[hook], ASC", 45)), img=True),
    Mesure("Texte des garde-fous", "Texte de remplacement des deux tableaux de garde-fous.",
           f'CONCATENATEX ( {_B}, {_B}[libelle] & " (" & {_B}[effet] & ") : " & {_B}[declenchements_texte] & IF ( {_B}[demande], ", " & {_nb("connues")} '
           f'& " réponses connues, " & {_nb("refusees")} & " refus, proposition : " & {_B}[proposition] ), " ; ", {_B}[hook], ASC )'),
]

_P = "'Projet par mois'"
_choisi = "HASONEVALUE ( Projet[Nom affiché] )"
M_PROJET = [
    Mesure("Image du titre de détail", "Titre de la page Détail : le projet extrait, ou l'invitation à en choisir un.",
           image(*dim("titre"), bloc_titre(
               f"IF ( {_choisi}, {titre_de('detail', 'titre')} & \" \" & SELECTEDVALUE ( Projet[Nom affiché] ), \"Aucun projet choisi\" )",
               titre_de("detail", "sous_titre"))), img=True),
    Mesure("Texte du titre de détail", "Texte de remplacement du titre de la page Détail.",
           f"IF ( {_choisi}, {titre_de('detail', 'titre')} & \" \" & SELECTEDVALUE ( Projet[Nom affiché] ), \"Aucun projet choisi\" )"),
]
M_PROJET_MOIS = [
    Mesure("Image des mois du projet", "Coût du projet extrait sur les trois derniers mois mesurés, et sa part du mois.",
           image(*dim("mois_projet"),
                 "\"<div style='display:grid;gap:18px;height:100%;grid-template-columns:repeat(3,1fr)'>\"\n"
                 f"\t& IF ( {_choisi}, CONCATENATEX ( TOPN ( 3, {_P}, {_P}[mois], DESC ),\n"
                 f"\t\t\"<div style='{STYLE_CARTE}'><div style='{STYLE_TITRE}'>\" & {esc(_P + '[mois_libelle]')}\n"
                 f"\t\t\t& \"</div><div style='font-size:44px;font-weight:600;line-height:54px;margin-top:12px'>\" & {_P}[usd_texte]\n"
                 f"\t\t\t& \"</div><div style='color:{SECONDAIRE}'>\" & {_P}[detail_texte] & \"</div></div>\", \"\", {_P}[mois], ASC ) )\n\t& \"</div>\""), img=True),
    Mesure("Texte des mois du projet", "Texte de remplacement des cartes de la page Détail.",
           f"IF ( {_choisi}, CONCATENATEX ( {_P}, {_P}[mois_libelle] & \" : \" & {_P}[usd_texte] & \", \" & {_P}[detail_texte], \" ; \", {_P}[mois], ASC ), \"Aucun projet choisi\" )"),
]

_D = "'Dépense par semaine'"
M_DEPENSE = [
    Mesure("Dépense", "Dépense de la semaine, au tarif de l'API.", f"SUM ( {_D}[usd] )", DOLLAR_0),
    Mesure("Dépense cumulée", "Dépense cumulée depuis le début de la mesure, semaines closes.", f"SUM ( {_D}[usd_cumule] )", DOLLAR_0),
    Mesure("Image de la légende du cumul", "Légende des aires : cumul de chaque poste à la dernière semaine close, et leur total.",
           image(*dim("legende_cumul"),
                 f"\"<div style='background:{CARTE};height:100%;font-size:18px'>\" & CONCATENATEX ( derniere, \"<div style='line-height:31px;white-space:nowrap'><span style='display:inline-block;width:13px;height:13px;margin-right:9px;background:\"\n"
                 f"\t\t& SWITCH ( {_D}[poste_code], \"jalons\", \"{CIEL}\", \"outillage\", \"{ARGILE}\", \"{NEUTRE}\" ) & \"'></span>\" & {_usd(_D + '[usd_cumule]', '#,0')} & \" · \" & {esc(_D + '[Poste]')} & \"</div>\", \"\", {_D}[ordre_poste], DESC )\n"
                 f"\t& \"<div style='color:{SECONDAIRE};margin-top:4px'>Total\u00a0: \" & {_usd('SUMX ( derniere, ' + _D + '[usd_cumule] )', '#,0')} & \"</div></div>\"",
                 f"VAR fin = MAX ( {_D}[debut_semaine] )\nVAR derniere = FILTER ( {_D}, {_D}[debut_semaine] = fin )"), img=True),
    Mesure("Texte de la légende du cumul", "Texte de remplacement de la légende des aires.",
           f"VAR fin = MAX ( {_D}[debut_semaine] )\nRETURN CONCATENATEX ( FILTER ( {_D}, {_D}[debut_semaine] = fin ), {_D}[Poste] & \" : \" & {_usd(_D + '[usd_cumule]', '#,0')}, \" ; \", {_D}[ordre_poste], ASC )"),
]
M_TRAJ = [
    Mesure("Livrables cumulés", "Livrables de projet terminés depuis la première semaine comparée, pages du site comprises.", "SUM ( Trajectoire[jalons_cumules] )", "0"),
    Mesure("Étiquette du point", "Semaine et nombre de livrables terminés, à côté du point.",
           'SELECTEDVALUE ( Trajectoire[Semaine] ) & " : " & FORMAT ( [Livrables cumulés], "0" )'),
    Mesure("Haut de l'axe des livrables", "Borne haute de l'axe : de la place pour l'étiquette du dernier point.",
           "ROUNDUP ( 1.2 * MAXX ( ALL ( Trajectoire ), Trajectoire[jalons_cumules] ), -1 )", "0"),
]
M_COUTJ = [Mesure("Coût médian", "Coût médian d'un livrable de projet, fenêtre glissante calculée en dbt.",
                  "SUM ( 'Coût par livrable'[mediane] )", DOLLAR_2),
           Mesure("Haut de l'axe du coût", "Borne haute de l'axe : de la place pour l'étiquette du plus haut point.",
                  "ROUNDUP ( 1.2 * MAXX ( ALL ( 'Coût par livrable' ), 'Coût par livrable'[mediane] ), -1 )", DOLLAR_0)]
M_PARETO = [
    Mesure("Part", "Part de l'élément dans son axe.", "SUM ( Pareto[part_element] )", "0 %;-0 %;0 %"),
    Mesure("Cumul", "Part cumulée, du plus lourd au plus léger.", "SUM ( Pareto[part_cumulee] )", "0 %"),
    Mesure("Seuil du Pareto", "Repère horizontal du Pareto, lu dans le mart.", "MAX ( Pareto[repere] )", "0 %"),
    Mesure("Couleur de barre", "Argile pour l'outillage, ciel sinon ; teinte estompée au-delà du seuil.",
           f'VAR outil = SELECTEDVALUE ( Pareto[est_outillage] )\nRETURN IF ( SELECTEDVALUE ( Pareto[dans_80] ), IF ( outil, "{ARGILE}", "{CIEL}" ), IF ( outil, "#6D4638", "#3B5466" ) )'),
]


# ── Tables ────────────────────────────────────────────────────────────────────────────────────
class Table:
    """visibles : {colonne du mart: (nom affiché, description, format, colonne de tri)}."""

    def __init__(self, mart, description, mesures=(), visibles=None, techniques=(), calculees=(), renommees=None):
        self.mart, self.description, self.mesures = mart, description, list(mesures)
        self.visibles, self.techniques, self.calculees = visibles or {}, list(techniques), list(calculees)
        self.renommees = renommees or {}  # colonnes techniques dont le nom heurterait une mesure


SEMAINE = {"semaine_courte": ("Semaine", "Semaine ISO, forme courte.", None, "debut_semaine")}
NOM_PROJET = ("VAR n = MAXX ( FILTER ( 'Noms réels', 'Noms réels'[pseudonyme] = Projet[Projet actuel] ), 'Noms réels'[nom] )\n"
              'RETURN IF ( ISBLANK ( n ) || TRIM ( n ) = "", IF ( Projet[Projet actuel] = "?", "projet non identifié", Projet[Projet actuel] ), n )')
# Deux niveaux sous l'axe du Pareto : le nom, puis montant et part. Le suffixe d'espaces sans largeur
# rend chaque étiquette unique, condition d'un tri par le rang.
SANS_LARGEUR = " & REPT ( UNICHAR ( 8203 ), Pareto[rang] )"
ELEMENT = ("VAR nom = IF ( ISBLANK ( Pareto[projet] ), Pareto[libelle], RELATED ( Projet[Nom affiché] ) )\n"
           'RETURN IF ( LEN ( nom ) > 17, LEFT ( nom, 16 ) & "…", nom )' + SANS_LARGEUR)
MONTANT = 'Pareto[valeur_texte] & " · " & FORMAT ( Pareto[part_element], "0 %" )' + SANS_LARGEUR

TABLES: dict[str, Table] = {
    "Repère": Table("dim_maintenant", "Date d'arrêt des données et bornes de temps qui en découlent : une seule ligne. Le rapport s'y réfère, jamais à la date du jour.",
                    M_REPERE, techniques=["maintenant", "arret_texte"]),
    "Projet": Table("dim_projet", "Un projet pseudonymisé par ligne (harness, wiki, P01…). Les pseudonymes viennent de l'exporteur du harness ; aucune table de correspondance n'est publiée.",
                    M_PROJET, {"projet": ("Projet", "Pseudonyme du projet.", None, None)}, ["projet_actuel", "est_outillage"],
                    [("Nom affiché", "Nom réel du projet actuel s'il figure dans le fichier privé (table Noms réels), pseudonyme sinon.", NOM_PROJET, None)],
                    {"projet_actuel": "Projet actuel"}),
    "Titres": Table("fait_titres", "Titres, sous-titres et pieds de page composés en dbt : une phrase affichée se change là, jamais dans le rapport.",
                    M_TITRES, techniques=["cle", "titre", "sous_titre", "pied"]),
    "Cartes": Table("fait_cartes", "Cartes d'indicateur, une ligne par carte : titre, valeur, détails, état et couleur, composés en dbt.",
                    M_CARTES, techniques=["page", "rang", "titre", "valeur", "detail", "detail_2", "badge", "couleur"]),
    "Mois": Table("fait_mois", "Revue mensuelle de l'export, une ligne par mois et par mesure : valeur, intervalle, changement annoncé par le script.",
                  M_MOIS, techniques=["mois", "mois_libelle", "mesure", "valeur", "effectif", "bas", "haut", "changement"]),
    "Recommandations": Table("fait_recommandations", "Recommandations de l'auteur et le chiffre qui situe chacune.",
                             M_RECOMMANDATIONS, techniques=["rang", "texte", "repere"]),
    "Conduite": Table("fait_conduite", "Poids des échanges avec l'IA, une ligne par mesure et par colonne du tableau.",
                      M_CONDUITE, techniques=["mesure", "libelle", "explication", "ordre", "ordre_colonne", "colonne", "texte", "changement"]),
    "Pareto": Table("fait_pareto", "Pareto des quatre dernières semaines closes : projets, sous-agents (dollars) et skills (utilisations), rang et cumul calculés en dbt.",
                    M_PARETO, {"axe": ("Axe", "Projets, Sous-agents ou Skills.", None, None),
                               "valeur_texte": ("valeur_texte", "Montant ou nombre d'utilisations, avec son unité.", None, None)},
                    ["rang", "libelle", "projet", "part", "part_cumulee", "dans_80", "est_outillage", "repere"],
                    [("Élément", "Nom écrit sous la barre.", ELEMENT, "rang"),
                     ("Montant et part", "Seconde ligne sous la barre : montant et part de l'axe.", MONTANT, "rang")], {"part": "part_element"}),
    "Dépense par semaine": Table("fait_semaine_poste", "Dépense par semaine ISO close et par poste ; dans_vues écarte les semaines hors comparaison.",
                                 M_DEPENSE, {**SEMAINE, "poste_libelle": ("Poste", "Poste de dépense.", None, "ordre_poste")},
                                 ["debut_semaine", "poste", "ordre_poste", "usd", "usd_cumule", "dans_vues"], renommees={"poste": "poste_code"}),
    "Trajectoire": Table("fait_trajectoire", "Livrables de projet terminés et coût cumulé, par semaine close.",
                         M_TRAJ, {**SEMAINE, "usd_cumule": ("Coût cumulé", "Coût cumulé des livrables terminés.", DOLLAR_0, None)}, ["debut_semaine", "jalons_cumules"]),
    "Coût par livrable": Table("fait_cout_jalon", "Coût médian d'un livrable de projet, quatre semaines glissantes.",
                            M_COUTJ, SEMAINE, ["debut_semaine", "jalons", "mediane"],
                            [("Semaine et effectif", "Semaine et nombre de livrables de la fenêtre.",
                              "'Coût par livrable'[Semaine] & UNICHAR ( 160 ) & \"(\" & 'Coût par livrable'[jalons] & \")\"", "debut_semaine")]),
    "Validation par mois": Table("fait_validation", "Livrables vérifiés par mois de clôture : du premier coup, après correction, tranchés ; taux sans arbitrage et bornes.",
                                 M_VALIDATION, techniques=["mois", "mois_libelle", "premier_coup", "apres_correction", "tranche", "n", "taux", "cible", "taux_mini", "taux_maxi"],
                                 renommees={"mois": "mois_iso"}),
    "Garde-fous": Table("fait_barrieres_hooks", "Garde-fous de l'IA, une ligne par hook : demandes, réponses, déclenchements, proposition du script.",
                       M_BARRIERES, techniques=["hook", "libelle", "demande", "effet", "demandes", "connues", "acceptees", "refusees", "inconnues", "declenchements_texte",
                                                "journalise_depuis", "proposition"]),
    "Projet par mois": Table("fait_projet_mois", "Coût d'un projet par mois et sa part du mois.",
                             M_PROJET_MOIS, techniques=["projet_actuel", "mois", "mois_libelle", "usd_texte", "detail_texte"]),
    "Livrables": Table("fait_contrats", "Un livrable par ligne ; coût réparti en dbt entre les livrables d'une même session.",
                      visibles={"contrat": ("Livrable", "Identifiant pseudonymisé du livrable.", None, None),
                                "clos": ("Clos le", "Date de clôture ; vide si le livrable est en cours.", "yyyy-mm-dd", None),
                                "statut_libelle": ("Statut", "Validé, en cours ou abandonné.", None, None),
                                "criteres": ("Exigences", "Nombre d'exigences à prouver.", "0", None),
                                "usd_reparti": ("Coût", "Coût du livrable, réparti au prorata.", DOLLAR_1, None),
                                "usd_par_critere": ("Coût par exigence", "Coût divisé par le nombre d'exigences.", DOLLAR_2, None)},
                      techniques=["projet_actuel", "successeur"]),
}
# (table, colonne, filtrage dans les deux sens) -> Projet[Projet]. Le Pareto filtre aussi Projet :
# c'est ce qui permet d'extraire la page Détail depuis une barre, étiquetée par sa propre colonne.
RELATIONS = [("Livrables", "projet_actuel", False), ("Projet par mois", "projet_actuel", False), ("Pareto", "projet", True)]


# ── Écriture TMDL ─────────────────────────────────────────────────────────────────────────────
def q(nom: str) -> str:
    """Nom TMDL, entre apostrophes s'il contient autre chose que des lettres ou des chiffres."""
    return nom if re.fullmatch(r"\w+", nom) else "'" + nom.replace("'", "''") + "'"


def tag(*cles: str) -> str:
    return str(uuid.uuid5(ESPACE, "/".join(cles)))


def bloc(dax: str) -> str:
    return "\n" + "\n".join("\t\t\t" + l for l in dax.splitlines())


def schema(mart: str) -> dict[str, str]:
    chemin = (MARTS / f"{mart}.parquet").as_posix()
    return {n: t for n, t, *_ in duckdb.sql(f"describe select * from '{chemin}'").fetchall()}


def ecrire_table(nom: str, t: Table) -> None:
    types = schema(t.mart)
    colonnes = list(dict.fromkeys([*t.visibles, *t.techniques]))
    if inconnues := [c for c in colonnes if c not in types]:
        raise SystemExit(f"{t.mart}.parquet ne porte pas : {', '.join(inconnues)}")
    affiche = {c: t.renommees.get(c, t.visibles[c][0] if c in t.visibles else c) for c in colonnes}
    noms = [x.casefold() for x in [*affiche.values(), *(c[0] for c in t.calculees), *(m.nom for m in t.mesures)]]
    if doublons := {n for n in noms if noms.count(n) > 1}:
        raise SystemExit(f"{nom} : nom porté deux fois (mesure ou colonne) : {', '.join(doublons)}")
    o = [f"/// {t.description}", f"table {q(nom)}", f"\tlineageTag: {tag(nom)}", ""]
    if nom == "Repère":
        o += [images_fixes(), ""]
    for m in t.mesures:
        o += [f"\t/// {m.description}", f"\tmeasure {q(m.nom)} ={bloc(m.dax)}"]
        if m.format:
            o.append(f"\t\tformatString: {m.format}")
        o += [f"\t\tdisplayFolder: {'Images' if m.img else 'Textes' if m.nom.startswith(('Texte', 'Étiquette')) else 'Mesures'}",
              f"\t\tlineageTag: {tag(nom, m.nom)}"]
        if m.img:
            o.append("\t\tdataCategory: ImageUrl")
        o.append("")
    for c in colonnes:
        dt = TYPES[types[c]][0]
        _, desc, fmt, tri = t.visibles.get(c, (None, None, None, None))
        if desc:
            o.append(f"\t/// {desc}")
        o += [f"\tcolumn {q(affiche[c])}", f"\t\tdataType: {dt}"]
        if c not in t.visibles:
            o.append("\t\tisHidden")
        if fmt or dt == "dateTime":
            o.append(f"\t\tformatString: {fmt or 'yyyy-mm-dd'}")
        o += [f"\t\tlineageTag: {tag(nom, 'colonne', c)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {c}"]
        if tri:
            o.append(f"\t\tsortByColumn: {q(affiche[tri])}")
        o.append("")
        if dt == "dateTime":
            o += ["\t\tannotation UnderlyingDateTimeDataType = Date", ""]
    for n, desc, dax, tri in t.calculees:
        o += [f"\t/// {desc}", f"\tcolumn {q(n)} ={bloc(dax)}", "\t\tdataType: string", f"\t\tlineageTag: {tag(nom, 'colonne', n)}",
              "\t\tsummarizeBy: none"]
        if tri:
            o.append(f"\t\tsortByColumn: {q(affiche[tri])}")
        o.append("")
    liste = ", ".join(f'"{c}"' for c in colonnes)
    conversions = ", ".join(f'{{"{c}", {TYPES[types[c]][1]}}}' for c in colonnes)
    o += [f"\tpartition {t.mart} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
          f'\t\t\t\t    Source = Parquet.Document(File.Contents(#"Dossier des marts" & "{t.mart}.parquet")),',
          f"\t\t\t\t    Colonnes = Table.SelectColumns(Source, {{{liste}}}),",
          f"\t\t\t\t    Types = Table.TransformColumnTypes(Colonnes, {{{conversions}}})",
          "\t\t\t\tin", "\t\t\t\t    Types", ""]
    (DEFINITION / "tables" / f"{nom}.tmdl").write_text("\n".join(o), encoding="utf-8", newline="\n")


def images_fixes() -> str:
    """Les points de la barre de console et le robot de Claude Code, sans donnée."""
    points = "".join(f"<circle cx='{x}' cy='10' r='6.5' fill='{c}'/>" for x, c in ((6.5, "%23FF5F57"), (27.5, "%23FEBC2E"), (48.5, "%2328C840")))
    return ("\t/// Les trois points de la barre de fenêtre de console.\n\tmeasure 'Trois points de console' = "
            f"\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='64' height='20' viewBox='0 0 64 20'>{points}</svg>\"\n"
            f"\t\tdisplayFolder: Images\n\t\tlineageTag: {tag('Repère', 'Trois points de console')}\n\t\tdataCategory: ImageUrl\n\n"
            "\t/// Le robot de Claude Code, devant les onglets.\n\tmeasure 'Robot de Claude Code' = "
            "\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='34' height='28' viewBox='0 0 44 36'>"
            f"<path fill='%23{ARGILE[1:]}' fill-rule='evenodd' d='M4 0H40V9H44V18H40V36H36V27H32V36H28V27H16V36H12V27H8V36H4V18H0V9H4ZM8 9V13.5H12V9ZM32 9V13.5H36V9Z'/></svg>\"\n"
            f"\t\tdisplayFolder: Images\n\t\tlineageTag: {tag('Repère', 'Robot de Claude Code')}\n\t\tdataCategory: ImageUrl")


def ecrire_modele() -> None:
    noms = [*TABLES, *sorted(A_LA_MAIN)]
    chemin = DEFINITION / "model.tmdl"
    modele = chemin.read_text(encoding="utf-8")
    ordre = "[" + ",".join(f'"{n}"' for n in [*noms, "Dossier des marts", "Fichier des noms réels"]) + "]"
    modele, n = re.subn(r"^annotation PBI_QueryOrder = .*$", lambda _: f"annotation PBI_QueryOrder = {ordre}", modele, flags=re.M)
    if n != 1:
        raise SystemExit("annotation PBI_QueryOrder introuvable dans model.tmdl")
    modele = re.sub(r"^ref table .*\n?", "", modele, flags=re.M).rstrip() + "\n\n"
    chemin.write_text(modele + "".join(f"ref table {q(n)}\n" for n in noms), encoding="utf-8", newline="\n")
    o = []
    for table, colonne, deux_sens in RELATIONS:
        o += [f"relationship {tag('relation', table, colonne)}"]
        if deux_sens:
            o.append("\tcrossFilteringBehavior: bothDirections")
        o += [f"\tfromColumn: {q(table)}.{q(colonne)}", "\ttoColumn: Projet.Projet", ""]
    (DEFINITION / "relationships.tmdl").write_text("\n".join(o), encoding="utf-8", newline="\n")


def main() -> int:
    for nom, table in TABLES.items():
        ecrire_table(nom, table)
    for fichier in (DEFINITION / "tables").glob("*.tmdl"):
        if fichier.stem not in TABLES and fichier.stem not in A_LA_MAIN:
            fichier.unlink()
    ecrire_modele()
    print(f"{len(TABLES)} tables générées, {sum(len(t.mesures) for t in TABLES.values()) + 1} mesures, {len(RELATIONS)} relations.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
