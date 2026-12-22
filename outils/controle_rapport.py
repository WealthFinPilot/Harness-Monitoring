"""Contrôle de structure du rapport (jalon 4, critère C3), lu dans le PBIR et le TMDL.

Vérifie le gabarit sans ouvrir Desktop : (a) Synthèse en tête, quatre tuiles complètes ;
(b) pages thème : titre lié à une mesure, au plus 4 cartes et 4 autres visuels de données,
retour vers la Synthèse ; (c) page de détail atteinte par extraction depuis chaque page thème ;
(d) aucun chiffre en dur dans les textes posés à la main ; (e) règles de lecture en info-bulle ;
(f) une icône propre à chaque tuile ; (g) aucune date du jour dans dbt ni dans le TMDL ;
(h) Pareto alimenté par la fenêtre active de la table Maintenant ;
(i) page Vue d'ensemble (jalon 5) : deuxième page, onglets, aucune médiane en DAX, aucune durée de
session. Elle suit aussi (b), (d) et (e) ;
(j) rendement de la Vue d'ensemble (jalon 6) : graphique combiné aux deux axes visibles, segment sur
une table de choix sans relation à quatre vues, légende graphique, une unité dans le format de chaque
mesure des graphiques de la page, titres des blocs Sous-agents et Skills avec leur période.

Fermé par défaut : une page, une tuile ou un fichier introuvable est un échec, jamais un
« rien trouvé ». Sortie en code 1 au moindre échec.

    python outils/controle_rapport.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
RAPPORT = RACINE / "powerbi" / "HarnessMonitoring.Report" / "definition"
MODELE = RACINE / "powerbi" / "HarnessMonitoring.SemanticModel" / "definition"
DBT_MODELES = RACINE / "dbt" / "models"

SYNTHESE, DETAIL, VUE = "Synthèse", "Détail", "Vue d'ensemble"
PAGES_THEME = {"consommation": "Consommation", "controle": "Contrôle", "barrieres": "Barrières"}
TUILES = ["consommation", "controle", "barrieres", "entretien"]

# Éléments d'une tuile : rôle -> mesure de la table Synthèse, filtrée sur la tuile.
ELEMENTS_TUILE = {
    "question": "Question de la tuile",
    "phrase-réponse": "Réponse",
    "feu": "Badge du feu",
    "seuil": "Règle du feu",
    "tendance": "Graphique de la tuile",
    "action": "Action attendue",
    "icône": "En-tête de tuile",
}
# La tuile Entretien n'a pas de page (données absentes de l'export, D25) : sa carte
# « Lien de la tuile » dit pourquoi, à la place du bouton.
LIEN_SANS_PAGE = {"entretien": "Lien de la tuile"}

# Mesures d'image qui habillent la page sans porter de donnée.
HABILLAGE = {"Robot Claude Code", "Trois points de console", "Badge du feu", "Fond de tuile",
             "En-tête de tuile", "Bilan des feux", "Légende du rendement"}
TYPES_HORS_DONNEES = {"textbox", "shape", "image", "actionButton", "cardVisual", "slicer"}

# Dates de règle admises dans un texte posé à la main (critère d).
DATES_REGLE = ["2026-10-17"]
LONGUEUR_PAVE = 160  # au-delà, un texte posé sur la page est un pavé

DATE_DU_JOUR_DBT = re.compile(r"\bcurrent_date\b|\bcurrent_timestamp\b|\bnow\s*\(", re.I)
DATE_DU_JOUR_DAX = re.compile(r"\b(?:UTC)?(?:TODAY|NOW)\s*\(", re.I)

echecs: list[str] = []


def verdict(ok: bool, critere: str, message: str) -> None:
    print(f"  [{'OK' if ok else 'ÉCHEC'}] {message}")
    if not ok:
        echecs.append(f"{critere} : {message}")


def lire(chemin: Path) -> dict:
    return json.loads(chemin.read_text(encoding="utf-8"))


def litteral(objet) -> str | None:
    try:
        valeur = objet["expr"]["Literal"]["Value"]
    except (KeyError, TypeError):
        return None
    return valeur[1:-1].replace("''", "'") if valeur.startswith("'") else valeur


def mesures(visuel: dict) -> list[str]:
    """Mesures liées : projections de la requête et source d'une image."""
    noms = []
    for role in (visuel.get("query", {}).get("queryState") or {}).values():
        for p in role.get("projections", []):
            if "Measure" in p.get("field", {}):
                noms.append(p["field"]["Measure"]["Property"])
    for img in visuel.get("objects", {}).get("image", []):
        champ = img.get("properties", {}).get("sourceField", {}).get("expr", {})
        if "Measure" in champ:
            noms.append(champ["Measure"]["Property"])
    return noms


def colonnes(visuel: dict, role: str) -> list[tuple[str, str]]:
    proj = (visuel.get("query", {}).get("queryState") or {}).get(role, {}).get("projections", [])
    return [(p["field"]["Column"]["Expression"]["SourceRef"]["Entity"], p["field"]["Column"]["Property"])
            for p in proj if "Column" in p.get("field", {})]


def tables_liees(visuel: dict) -> set[str]:
    tables = set()
    for role in (visuel.get("query", {}).get("queryState") or {}).values():
        for p in role.get("projections", []):
            for genre in ("Column", "Measure"):
                if genre in p.get("field", {}):
                    tables.add(p["field"][genre]["Expression"]["SourceRef"]["Entity"])
    return tables


def tuile_filtree(conteneur: dict) -> str | None:
    for f in conteneur.get("filterConfig", {}).get("filters", []):
        champ = f.get("field", {}).get("Column", {})
        if champ.get("Property") == "Tuile":
            for cond in f.get("filter", {}).get("Where", []):
                valeurs = cond.get("Condition", {}).get("In", {}).get("Values", [])
                if len(valeurs) == 1:
                    return valeurs[0][0]["Literal"]["Value"].strip("'")
    return None


def lien(visuel: dict) -> dict:
    props = ((visuel.get("visualContainerObjects") or {}).get("visualLink") or [{}])[0].get("properties", {})
    return {k: litteral(v) for k, v in props.items()}


def textes_poses(visuel: dict) -> list[str]:
    """Textes écrits à la main : zones de texte, libellés et info-bulles de boutons."""
    if visuel["visualType"] == "textbox":
        return ["".join(r.get("value", "") for r in par.get("textRuns", []))
                for g in visuel.get("objects", {}).get("general", [])
                for par in g.get("properties", {}).get("paragraphs", [])]
    if visuel["visualType"] == "actionButton":
        libelles = {litteral(t["properties"]["text"]) for t in visuel.get("objects", {}).get("text", [])
                    if "text" in t.get("properties", {})}
        return [x for x in libelles | {lien(visuel).get("disabledTooltip")} if x]
    return []


def dans(pos: dict, cadre: dict) -> bool:
    return (cadre["x"] <= pos["x"] and pos["x"] + pos["width"] <= cadre["x"] + cadre["width"]
            and cadre["y"] <= pos["y"] and pos["y"] + pos["height"] <= cadre["y"] + cadre["height"])


# --- Chargement du PBIR -------------------------------------------------------------------
meta = lire(RAPPORT / "pages" / "pages.json")
pages: dict[str, dict] = {}
for pid in meta["pageOrder"]:
    page = lire(RAPPORT / "pages" / pid / "page.json")
    conteneurs = [lire(f) for f in sorted((RAPPORT / "pages" / pid / "visuals").glob("*/visual.json"))]
    pages[page["displayName"]] = {"id": pid, "page": page, "visuels": conteneurs}
id_vers_nom = {p["id"]: nom for nom, p in pages.items()}
nb_visuels = sum(len(p["visuels"]) for p in pages.values())
print(f"PBIR lu : {len(pages)} pages, {nb_visuels} visuels ({', '.join(pages)}).")

manquantes = [n for n in [SYNTHESE, VUE, *PAGES_THEME.values(), DETAIL] if n not in pages]
if manquantes:
    print(f"ÉCHEC : pages introuvables : {', '.join(manquantes)}")
    sys.exit(1)

# --- (a) Synthèse --------------------------------------------------------------------------
print("\n(a) Synthèse en tête, quatre tuiles complètes")
syn = pages[SYNTHESE]
verdict(meta["pageOrder"][0] == syn["id"], "a", "la Synthèse est la première page")
verdict(meta.get("activePageName") == syn["id"], "a", "la Synthèse est la page active")
par_tuile: dict[str, list[dict]] = {}
for c in syn["visuels"]:
    cle = tuile_filtree(c)
    if cle:
        par_tuile.setdefault(cle, []).append(c)
verdict(sorted(par_tuile) == sorted(TUILES), "a", f"tuiles trouvées : {', '.join(sorted(par_tuile)) or 'aucune'}")
for cle in TUILES:
    elements = par_tuile.get(cle, [])
    liees = {m for c in elements for m in mesures(c["visual"])}
    absents = [role for role, m in ELEMENTS_TUILE.items() if m not in liees]
    fond = next((c["position"] for c in elements if "Fond de tuile" in mesures(c["visual"])), None)
    if cle in PAGES_THEME:
        cible = pages[PAGES_THEME[cle]]["id"]
        boutons = [c for c in syn["visuels"] if c["visual"]["visualType"] == "actionButton"
                   and fond and dans(c["position"], fond) and lien(c["visual"]).get("navigationSection") == cible]
        if not boutons:
            absents.append("lien")
        quoi = f"lien vers la page {PAGES_THEME[cle]}"
    else:
        if LIEN_SANS_PAGE[cle] not in liees:
            absents.append("lien")
        quoi = f"pas de page : la carte « {LIEN_SANS_PAGE[cle]} » le dit (exception listée)"
    verdict(fond is not None and not absents, "a",
            f"tuile {cle} : {', '.join(ELEMENTS_TUILE)}, {quoi}"
            + (f" — manque : {', '.join(absents)}" if absents else "")
            + ("" if fond else " — fond de tuile introuvable"))

# --- (b) Pages thème -----------------------------------------------------------------------
print("\n(b) Pages thème et Vue d'ensemble : titre lié à une mesure, ≤ 4 cartes, ≤ 4 autres visuels de données, retour")
for nom in [VUE, *PAGES_THEME.values()]:
    p = pages[nom]
    cartes = [c for c in p["visuels"] if any(m.startswith("Carte ") for m in mesures(c["visual"]))]
    haut_cartes = min((c["position"]["y"] for c in cartes), default=0)
    titres = [c for c in p["visuels"] if c["visual"]["visualType"] == "cardVisual" and mesures(c["visual"])
              and c["position"]["y"] < haut_cartes and c["position"]["width"] >= p["page"]["width"] / 2]
    donnees = []
    for c in p["visuels"]:
        v = c["visual"]
        if v["visualType"] not in TYPES_HORS_DONNEES:
            donnees.append(v["visualType"])
        elif v["visualType"] == "image":
            donnees += [m for m in mesures(v) if not m.startswith("Carte ") and m not in HABILLAGE]
    retour = [c for c in p["visuels"] if c["visual"]["visualType"] == "actionButton"
              and lien(c["visual"]).get("navigationSection") == syn["id"]]
    verdict(len(titres) == 1, "b", f"{nom} : titre lié à la mesure "
            + (", ".join(mesures(titres[0]["visual"])) if titres else "— introuvable"))
    verdict(1 <= len(cartes) <= 4, "b", f"{nom} : {len(cartes)} cartes d'indicateurs")
    verdict(1 <= len(donnees) <= 4, "b", f"{nom} : {len(donnees)} autres visuels de données ({', '.join(donnees)})")
    verdict(len(retour) >= 1, "b", f"{nom} : bouton de retour vers la Synthèse")

# --- (c) Extraction ------------------------------------------------------------------------
print("\n(c) Page de détail atteinte par extraction depuis chaque page thème")
det = pages[DETAIL]["page"]
liaison = det.get("pageBinding", {})
champs = [(x["fieldExpr"]["Column"]["Expression"]["SourceRef"]["Entity"], x["fieldExpr"]["Column"]["Property"])
          for x in liaison.get("parameters", []) if "Column" in x.get("fieldExpr", {})]
verdict(liaison.get("type") == "Drillthrough" and len(champs) == 1, "c",
        f"{DETAIL} : page d'extraction sur {'.'.join(champs[0]) if champs else '— aucun champ'}")
for nom in PAGES_THEME.values():
    sources = [c["visual"]["visualType"] for c in pages[nom]["visuels"]
               if c["visual"]["visualType"] not in TYPES_HORS_DONNEES and champs
               and champs[0] in colonnes(c["visual"], "Category")]
    verdict(bool(sources), "c", f"{nom} : clic droit, Extraire, depuis {', '.join(sources) or '— aucun visuel source'}")

# --- (d) Chiffres en dur -------------------------------------------------------------------
print(f"\n(d) Aucun chiffre en dur dans les textes posés à la main (dates admises : {', '.join(DATES_REGLE)})")
nb_textes = 0
for nom, p in pages.items():
    for c in p["visuels"]:
        for t in textes_poses(c["visual"]):
            nb_textes += 1
            nettoye = t
            for d in DATES_REGLE:
                nettoye = nettoye.replace(d, "")
            if re.search(r"\d", nettoye):
                verdict(False, "d", f"{nom} : chiffre en dur dans « {t[:80]} »")
verdict(nb_textes > 0, "d", f"{nb_textes} textes lus (zones de texte, libellés et info-bulles de boutons)")

# --- (e) Règles de lecture -----------------------------------------------------------------
print(f"\n(e) Règles de lecture en info-bulle, aucun pavé de plus de {LONGUEUR_PAVE} caractères")
for nom in [VUE, *PAGES_THEME.values(), DETAIL]:
    infos = [lien(c["visual"]).get("disabledTooltip") for c in pages[nom]["visuels"]
             if c["visual"]["visualType"] == "actionButton" and lien(c["visual"]).get("disabledTooltip")]
    verdict(len(infos) == 1, "e", f"{nom} : {len(infos)} bouton « ⓘ Règles de lecture » avec info-bulle")
regles = [c for c in syn["visuels"] if "Règle du feu" in mesures(c["visual"])]
verdict(len(regles) == 4, "e", f"{SYNTHESE} : {len(regles)} règles d'une ligne, une par tuile")
for nom, p in pages.items():
    for c in p["visuels"]:
        if c["visual"]["visualType"] == "textbox":
            t = " ".join(textes_poses(c["visual"]))
            if len(t) > LONGUEUR_PAVE:
                verdict(False, "e", f"{nom} : pavé de {len(t)} caractères « {t[:60]}… »")

# --- (f) Icônes ----------------------------------------------------------------------------
print("\n(f) Une icône propre au thème de chaque tuile")
tmdl_syn = (MODELE / "tables" / "Synthèse.tmdl").read_text(encoding="utf-8")
bloc = re.search(r"measure 'En-tête de tuile' =(.*?)\n\t(?:measure|column|///)", tmdl_syn, re.S)
icones = dict(re.findall(r'"(\w+)",\s*"(<[^"]+)"', bloc.group(1))) if bloc else {}
for cle in TUILES:
    verdict(cle in icones, "f", f"tuile {cle} : icône définie dans « En-tête de tuile »")
verdict(len(set(icones.values())) == len(TUILES) == len(icones), "f",
        f"{len(set(icones.values()))} icônes distinctes pour {len(TUILES)} tuiles")

# --- (g) Date du jour ----------------------------------------------------------------------
print("\n(g) Aucune date du jour dans dbt ni dans le modèle sémantique")
for dossier, motif, glob, quoi in [(DBT_MODELES, DATE_DU_JOUR_DBT, "*.sql", "current_date, current_timestamp, now()"),
                                   (MODELE, DATE_DU_JOUR_DAX, "*.tmdl", "TODAY(, NOW(, UTCTODAY(, UTCNOW(")]:
    fichiers = sorted(dossier.rglob(glob))
    trouves = [f"{f.relative_to(RACINE).as_posix()}:{i}" for f in fichiers
               for i, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1) if motif.search(ligne)]
    verdict(bool(fichiers) and not trouves, "g",
            f"{len(fichiers)} fichiers {glob} lus sous {dossier.relative_to(RACINE).as_posix()}/, "
            f"cherché : {quoi} ; trouvé : {', '.join(trouves) or 'rien'}")

# --- (h) Pareto ----------------------------------------------------------------------------
print("\n(h) Pareto de la page Consommation filtré sur la fenêtre active de la table Maintenant")
combos = [c for c in pages[PAGES_THEME["consommation"]]["visuels"]
          if c["visual"]["visualType"] == "lineClusteredColumnComboChart"]
verdict(len(combos) == 1, "h", f"{len(combos)} graphique de Pareto sur la page")
if combos:
    tables = tables_liees(combos[0]["visual"])
    verdict(tables == {"Pareto de la fenêtre"}, "h", f"champs du Pareto lus dans : {', '.join(sorted(tables))}")
    verdict(not combos[0].get("filterConfig", {}).get("filters"), "h", "aucun filtre de visuel sur le Pareto")
tmdl_par = (MODELE / "tables" / "Pareto de la fenêtre.tmdl").read_text(encoding="utf-8")
tmdl_rep = (MODELE / "tables" / "Repère.tmdl").read_text(encoding="utf-8")
sql_par = (DBT_MODELES / "marts" / "fait_pareto_fenetre.sql").read_text(encoding="utf-8")
verdict('"fait_pareto_fenetre.parquet"' in tmdl_par, "h", "la table Pareto de la fenêtre lit fait_pareto_fenetre.parquet")
verdict("ref('dim_maintenant')" in sql_par and len(re.findall(r"between f\.fenetre_debut and f\.fenetre_fin", sql_par)) >= 3,
        "h", "fait_pareto_fenetre borne projets, sous-agents et skills sur fenetre_debut et fenetre_fin de dim_maintenant")
verdict('"dim_maintenant.parquet"' in tmdl_rep, "h", "la table Maintenant du modèle (Repère) lit dim_maintenant.parquet")

# --- (i) Vue d'ensemble --------------------------------------------------------------------
print("\n(i) Vue d'ensemble : place, onglets, aucune médiane en DAX, aucune durée de session, aucun feu")
vue = pages[VUE]
verdict(meta["pageOrder"][1:2] == [vue["id"]], "i", "la Vue d'ensemble vient juste après la Synthèse")
for nom in [VUE, *PAGES_THEME.values()]:
    cibles = {lien(c["visual"]).get("navigationSection") for c in pages[nom]["visuels"]
              if c["visual"]["visualType"] == "actionButton"}
    manque = [n for n in [VUE, *PAGES_THEME.values()] if pages[n]["id"] not in cibles]
    verdict(not manque, "i", f"{nom} : quatre onglets" + (f" — manque : {', '.join(manque)}" if manque else ""))
verdict(any(lien(c["visual"]).get("navigationSection") == vue["id"] for c in syn["visuels"]), "i",
        "la Synthèse porte un lien vers la Vue d'ensemble")
fichiers = sorted(MODELE.rglob("*.tmdl"))
medianes = [f.name for f in fichiers if re.search(r"\bMEDIANX?\s*\(", f.read_text(encoding="utf-8"), re.I)]
verdict(bool(fichiers) and not medianes, "i", f"{len(fichiers)} fichiers *.tmdl lus, MEDIAN( ou MEDIANX( : "
        + (", ".join(medianes) or "aucun"))
# Champs liés à la page, et expressions des mesures qu'elle utilise.
tmdl = "\n".join(f.read_text(encoding="utf-8") for f in fichiers)
utilisees = sorted({m for c in vue["visuels"] for m in mesures(c["visual"])})
corps_mesures = {m: re.search(r"\n\tmeasure '?" + re.escape(m.replace("'", "''")) + r"'? =(.*?)(?=\n\t(?:measure|column|partition|///)|\Z)",
                              tmdl, re.S) for m in utilisees}
introuvables = [m for m, c in corps_mesures.items() if c is None]
verdict(bool(utilisees) and not introuvables, "i", f"{len(utilisees)} mesures de la page retrouvées dans le modèle"
        + (f" — introuvables : {', '.join(introuvables)}" if introuvables else ""))
page_brute = json.dumps(vue["visuels"], ensure_ascii=False) + "".join(c.group(1) for c in corps_mesures.values() if c)
verdict("duree_min" not in page_brute, "i", "duree_min absente des visuels et des mesures de la page")
verdict("Badge du feu" not in utilisees, "i", "aucun feu sur la page")

# --- (j) Rendement -------------------------------------------------------------------------
print("\n(j) Vue d'ensemble : graphique de rendement à quatre vues, axes, légende, unités, titres avec leur période")
CHOIX = "Vue du rendement"
VUES_RENDEMENT = ["Cumul", "Croissance", "Coût par jalon", "Coût d'une heure"]
combos = [c["visual"] for c in vue["visuels"] if c["visual"]["visualType"] == "lineClusteredColumnComboChart"]
verdict(len(combos) == 1, "j", f"{len(combos)} graphique combiné sur la page")
if combos:
    verdict(tables_liees(combos[0]) == {"Portrait par semaine"}, "j",
            f"champs du graphique lus dans : {', '.join(sorted(tables_liees(combos[0])))}")
    qs = combos[0]["query"]["queryState"]
    barres, lignes = (len(qs.get(r, {}).get("projections", [])) for r in ("Y", "Y2"))
    verdict(barres >= 1 and lignes == 1, "j", f"{barres} séries en barres, {lignes} en ligne : "
            + ", ".join(mesures(combos[0])))
segments = [c["visual"] for c in vue["visuels"] if c["visual"]["visualType"] == "slicer"]
verdict(len(segments) == 1 and colonnes(segments[0], "Values") == [(CHOIX, "Vue")], "j",
        f"{len(segments)} segment sur la page, lié à "
        + (", ".join(".".join(x) for x in colonnes(segments[0], "Values")) if segments else "— rien"))
fichier_choix = MODELE / "tables" / f"{CHOIX}.tmdl"
verdict(fichier_choix.exists(), "j", f"table {CHOIX} présente dans le modèle")
if fichier_choix.exists():
    tmdl_choix = fichier_choix.read_text(encoding="utf-8")
    valeurs = re.findall(r'\{"([^"]+)", \d+\}', tmdl_choix)
    valeurs = [x.replace('""', '"') for x in valeurs]
    verdict(valeurs == VUES_RENDEMENT, "j", f"valeurs de la table de choix : {', '.join(valeurs) or '— aucune'}")
relations = (MODELE / "relationships.tmdl").read_text(encoding="utf-8")
verdict(CHOIX not in relations, "j", f"aucune relation sur {CHOIX} : le segment ne filtre aucune table")
corps = {m: c.group(1) for m, c in corps_mesures.items() if c}
lisent = [m for m, c in corps.items() if "[Vue du rendement choisie]" in c]
verdict("SELECTEDVALUE ( 'Vue du rendement'[Vue]" in tmdl and len(lisent) >= 4, "j",
        f"{len(lisent)} mesures de la page lisent la vue choisie : {', '.join(lisent)}")
if combos:
    axes = combos[0]["objects"].get("valueAxis", [{}])[0].get("properties", {})
    verdict(litteral(axes.get("show")) == "true" and litteral(axes.get("secShow")) == "true", "j",
            "axes du graphique visibles (principal et secondaire) : sinon les lignes passent sur l'échelle des barres")
    natif = combos[0]["objects"].get("legend", [{}])[0].get("properties", {})
    verdict(litteral(natif.get("show")) == "false" and "Légende du rendement" in utilisees, "j",
            "légende graphique (image Légende du rendement), légende native masquée")
sous_titre = corps.get("Sous-titre du rendement", "")
verdict(bool(sous_titre) and not re.search(r"pointill|trait plein|tirets", sous_titre, re.I), "j",
        "le sous-titre ne décrit pas les séries en toutes lettres (pointillés, trait plein, tirets)")
# Unité : toute mesure d'un graphique de la page a un format avec un littéral (" M", " jalons"…) ou un %.
graphiques = [c["visual"] for c in vue["visuels"] if c["visual"]["visualType"] not in TYPES_HORS_DONNEES]
sans_unite = []
for m in sorted({m for g in graphiques for m in mesures(g)}):
    bloc_m = re.search(r"\n\tmeasure '?" + re.escape(m.replace("'", "''")) + r"'? =.*?(?=\n\t(?:measure|column|partition|///)|\Z)",
                       tmdl, re.S)
    # Format fixe (formatString:) ou dynamique (formatStringDefinition =) : un littéral ou un %.
    fmt = re.search(r"formatString(?:Definition)?(?:: | = )(.*)", bloc_m.group(0)) if bloc_m else None
    if not fmt or not re.search(r'"[^"]*[A-Za-zé/][^"]*"|%', fmt.group(1)):
        sans_unite.append(f"{m} ({fmt.group(1) if fmt else 'aucun format'})")
verdict(bool(graphiques) and not sans_unite, "j", f"{len(graphiques)} graphiques : une unité dans le format de chaque mesure"
        + (f" — sans unité : {', '.join(sans_unite)}" if sans_unite else ""))
# Références Table[Colonne] des mesures de la page : chacune doit exister dans le TMDL de sa table.
# Desktop affiche sinon « Un ou plusieurs champs présentent un problème » ; le contrôle statique
# l'attrape avant l'ouverture (défaut du 2026-12-21 : Portrait[jalons_acceptes] absente).
tables_tmdl = {}
for f in (MODELE / "tables").glob("*.tmdl"):
    t = f.read_text(encoding="utf-8")
    entete = re.search(r"^table (.+)$", t, re.M)
    if entete:
        tables_tmdl[entete.group(1).strip().strip("'").replace("''", "'")] = set(
            x.strip().strip("'").replace("''", "'")
            for x in re.findall(r"^\t(?:column|measure) ('(?:[^']|'')+'|[^ =\n]+)", t, re.M))
references = set()
for m in utilisees:
    bloc_m = re.search(r"\n\tmeasure '?" + re.escape(m.replace("'", "''")) + r"'? =(.*?)(?=\n\t(?:measure|column|partition|///)|\Z)",
                       tmdl, re.S)
    if bloc_m:
        references |= set(re.findall(r"('(?:[^']|'')+'|\b[A-Za-zÀ-ÿ_][\wÀ-ÿ]*)\[([^\]]+)\]", bloc_m.group(1)))
inconnues = sorted(f"{t}[{c}]" for t, c in references
                   if c not in tables_tmdl.get(t.strip("'").replace("''", "'"), set()))
verdict(bool(references) and not inconnues, "j", f"{len(references)} références Table[Colonne] des mesures de la page, "
        "toutes présentes dans le modèle" + (f" — introuvables : {', '.join(inconnues)}" if inconnues else ""))
titres_blocs = [t for c in vue["visuels"] for t in textes_poses(c["visual"]) if t.startswith(("Sous-agents", "Skills"))]
verdict(len(titres_blocs) == 2 and all("depuis le début de la mesure" in t for t in titres_blocs), "j",
        "titres des blocs : " + " | ".join(titres_blocs))

# --- Bilan ---------------------------------------------------------------------------------
print()
if echecs:
    print(f"RÉSULTAT : {len(echecs)} échec(s)")
    for e in echecs:
        print(f"  - {e}")
    sys.exit(1)
print("RÉSULTAT : structure du rapport conforme")
