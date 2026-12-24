"""Contrôle du rapport (jalon 7, critère C4), sans ouvrir Desktop.

Il croise quatre sources : le PBIR (pages, visuels, signets), le TMDL (mesures, colonnes), le SQL de
dbt et les données livrées (Parquet de donnees/mart/ face aux CSV de donnees/export/).

(a) exactement les six pages de la maquette, dans l'ordre, onglets et extraction compris ;
(b) boutons de vue : chaque signet montre sa vue et masque les autres ;
(c) tout champ nommé par le rapport ou par une mesure existe dans le modèle, casse comprise ;
(d) mention « équivalent au tarif de l'API, pas une facture » sur chaque page qui porte un montant ;
(e) « partiel » écrit pour les mois que l'export déclare partiels, et pour eux seuls ;
(f) « changement » et « proposée » : ce que disent revues.csv et decisions.csv, rien d'autre ;
(g) date d'arrêt des données sur la Synthèse ;
(h) part sans les pages du site (V3) à côté de la part des livrables de projet ;
(i) feu du premier passage : objectif de l'auteur nommé, alerte du script dite distincte ;
(j) aucun chiffre ni seuil en dur dans les textes posés, le DAX et le SQL ; aucune date du jour ;
(k) aucune formule d'intervalle, de test ou de règle, hors les deux feux de lois_exactes.sql ;
(l) une seule nomenclature : aucun texte lisible ne reprend le vocabulaire interne (jalon, critère…).

Fermé par défaut : ce qui est introuvable est un échec. Sortie en code 1 au moindre échec.

    .venv/Scripts/python outils/controle_rapport.py [--racine DOSSIER]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import duckdb

analyse = argparse.ArgumentParser(description=__doc__.splitlines()[0])
analyse.add_argument("--racine", type=Path, default=Path(__file__).resolve().parents[1],
                     help="autre copie du projet, pour éprouver le contrôle sur un défaut planté")
RACINE = analyse.parse_args().racine.resolve()
RAPPORT = RACINE / "powerbi" / "HarnessMonitoring.Report" / "definition"
MODELE = RACINE / "powerbi" / "HarnessMonitoring.SemanticModel" / "definition"
MARTS, EXPORT, DBT = RACINE / "donnees" / "mart", RACINE / "donnees" / "export", RACINE / "dbt"

PAGES = ["Synthèse", "Vue d'ensemble", "Consommation", "Contrôle", "Garde-fous", "Détail"]
VUES = {"Vue d'ensemble": ["Consommation cumulée", "Trajectoire des livrables", "Coût par livrable"],
        "Consommation": ["Projets", "Sous-agents", "Skills"]}
MENTION = "équivalent au tarif de l'API, pas une facture"
MESURES_CONDUITE = {"prefixe": "texte lu au démarrage", "contexte": "texte relu à chaque requête", "cout_appel": "coût d'une requête", "effort_fort": "part de réflexion poussée"}

echecs: list[str] = []


def verdict(ok: bool, critere: str, message: str) -> None:
    print(f"  [{'OK' if ok else 'ÉCHEC'}] {message}")
    if not ok:
        echecs.append(f"({critere}) {message}")


def titre(lettre: str, texte: str) -> None:
    print(f"\n({lettre}) {texte}")


def lire(chemin: Path) -> dict:
    return json.loads(chemin.read_text(encoding="utf-8"))


def ou_rien(liste) -> str:
    return ", ".join(map(str, liste)) or "aucun"


def norme(t: str | None) -> str:
    """Espaces insécables ramenées à l'espace simple, pour comparer des textes."""
    return re.sub(r"[\u00a0\u202f]", " ", t or "")


# ── Chargement ────────────────────────────────────────────────────────────────────────────────
meta = lire(RAPPORT / "pages" / "pages.json")
pages = {}
for pid in meta["pageOrder"]:
    page = lire(RAPPORT / "pages" / pid / "page.json")
    pages[page["displayName"]] = {"id": pid, "page": page, "visuels": [
        lire(f) for f in sorted((RAPPORT / "pages" / pid / "visuals").glob("*/visual.json"))]}
dossiers = {d.name for d in (RAPPORT / "pages").iterdir() if d.is_dir()}

NOM = r"'(?:[^']|'')+'|[^\s=\[\]'(),]+"
nu = lambda n: n.strip().strip("'").replace("''", "'")
tables: dict[str, dict] = {}
for f in sorted((MODELE / "tables").glob("*.tmdl")):
    t = f.read_text(encoding="utf-8")
    nom = nu(re.search(r"^table (.+)$", t, re.M).group(1))
    parquet = re.search(r'"(\w+)\.parquet"', t)
    objets = {}
    # Un objet va de sa ligne « measure » ou « column » au prochain objet de même retrait.
    for m in re.finditer(rf"^\t(measure|column) ({NOM})( =)?(.*?)(?=^\t(?:measure|column|partition|annotation|///|hierarchy)|\Z)", t, re.M | re.S):
        genre, objet, _, corps = m.groups()
        dax = re.split(r"^\t\t(?:formatString|lineageTag|dataCategory|displayFolder|dataType|isHidden|summarizeBy)\b", corps, maxsplit=1, flags=re.M)[0]
        source = re.search(r"^\t\tsourceColumn: (.+)$", corps, re.M)
        fmt = re.search(r"^\t\tformatString: (.+)$", corps, re.M)
        objets[nu(objet)] = {"genre": genre, "dax": dax if m.group(3) else "", "source": nu(source.group(1)) if source else None,
                             "format": fmt.group(1) if fmt else ""}
    tables[nom] = {"mart": parquet.group(1) if parquet else None, "objets": objets}
formules = {(t, n): o["dax"] for t, x in tables.items() for n, o in x["objets"].items() if o["dax"].strip()}

con = duckdb.connect()


def mart(nom: str) -> list[dict]:
    r = con.execute(f"select * from read_parquet('{(MARTS / (nom + '.parquet')).as_posix()}')")
    cols = [d[0] for d in r.description]
    return [dict(zip(cols, ligne)) for ligne in r.fetchall()]


def export(nom: str) -> list[dict]:
    with open(EXPORT / nom, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


manifeste = lire(EXPORT / "export.json")
revues, decisions = export("revues.csv"), export("decisions.csv")
titres = {x["cle"]: {k: norme(v) for k, v in x.items()} for x in mart("fait_titres")}
cartes = {(x["page"], x["rang"]): {k: norme(str(v)) if v is not None else "" for k, v in x.items()} for x in mart("fait_cartes")}
repere = mart("dim_maintenant")[0]
partiels = {r["mois"]: r["partiel"] == "oui" for r in revues}
clos, courant = repere["mois_clos"], repere["mois_courant"]

# SQL sans commentaires, et ses chaînes littérales.
sql = {f.relative_to(DBT).as_posix(): re.sub(r"\{#.*?#\}|--[^\n]*", "", f.read_text(encoding="utf-8"), flags=re.S)
       for d in ("models", "macros") for f in sorted((DBT / d).rglob("*.sql"))}
chaines_sql = {f: re.findall(r"'((?:[^']|'')*)'", t) for f, t in sql.items()}
hors_chaines = {f: re.sub(r"'(?:[^']|'')*'", "''", t) for f, t in sql.items()}


# ── Lecture d'un visuel ───────────────────────────────────────────────────────────────────────
def litteral(objet) -> str | None:
    try:
        v = objet["expr"]["Literal"]["Value"]
    except (KeyError, TypeError):
        return None
    return v[1:-1].replace("''", "'") if v.startswith("'") else v


def champs(noeud, alias: dict[str, str] | None = None) -> set[tuple[str, str, str]]:
    """Tous les champs (genre, table, nom) cités n'importe où dans un JSON du rapport. Un filtre
    désigne sa table par un alias déclaré dans son « From » : on le résout en descendant."""
    trouves = set()
    alias = dict(alias or {})
    if isinstance(noeud, dict):
        for f in noeud.get("From", []):
            alias[f["Name"]] = f["Entity"]
        for genre in ("Column", "Measure"):
            c = noeud.get(genre)
            if isinstance(c, dict) and "Property" in c:
                ref = c["Expression"]["SourceRef"]
                trouves.add((genre, ref.get("Entity") or alias.get(ref.get("Source"), "?"), c["Property"]))
        for v in noeud.values():
            trouves |= champs(v, alias)
    elif isinstance(noeud, list):
        for v in noeud:
            trouves |= champs(v, alias)
    return trouves


def egalites(conteneur: dict) -> dict[str, str]:
    """Filtres de visuel « colonne = valeur » : {colonne: valeur}."""
    sortie = {}
    for f in conteneur.get("filterConfig", {}).get("filters", []):
        for w in f.get("filter", {}).get("Where", []):
            dans = w.get("Condition", {}).get("In")
            if dans and len(dans["Values"]) == 1:
                sortie[dans["Expressions"][0]["Column"]["Property"]] = dans["Values"][0][0]["Literal"]["Value"].strip("'")
    return sortie


def lien(visuel: dict) -> dict:
    props = ((visuel.get("visualContainerObjects") or {}).get("visualLink") or [{}])[0].get("properties", {})
    return {k: litteral(v) for k, v in props.items()}


def textes_poses(visuel: dict) -> list[str]:
    """Textes écrits dans le rapport : zones de texte, boutons, titres d'axe, textes de remplacement."""
    textes = [r.get("value", "") for g in visuel.get("objects", {}).get("general", [])
              for par in g.get("properties", {}).get("paragraphs", []) for r in par.get("textRuns", [])]
    for objets in (visuel.get("objects", {}), visuel.get("visualContainerObjects") or {}):
        for entrees in objets.values():
            for e in entrees:
                textes += [litteral(v) for k, v in e.get("properties", {}).items()
                           if k in ("text", "titleText", "altText", "disabledTooltip", "enabledTooltip", "title") and litteral(v)]
    textes += [p["displayName"] for r in (visuel.get("query", {}).get("queryState") or {}).values()
               for p in r.get("projections", []) if "displayName" in p]
    return textes


REFERENCE = re.compile(r"('(?:[^']|'')+'|[A-Za-zÀ-ÿ_][\wÀ-ÿ]*)\[([^\]]+)\]")
RECHERCHE = re.compile(r'LOOKUPVALUE \( Titres\[(\w+)\], Titres\[cle\], "(\w+)" \)')
SANS_CHAINE = lambda dax: re.sub(r'"(?:[^"]|"")*"', '""', dax)


def textes_montres(table: str, nom: str, filtre: dict[str, str]) -> list[str]:
    """Textes des marts qu'une mesure ou une colonne peut écrire, compte tenu du filtre du visuel."""
    objet = tables[table]["objets"][nom]
    if not objet["dax"].strip():
        if not tables[table]["mart"]:
            return []  # « Noms réels » : table privée, hors dépôt, des noms de projet et aucun montant
        lignes = [x for x in mart(tables[table]["mart"]) if all(norme(str(x.get(k))) == v for k, v in filtre.items() if k in x)]
        return [norme(str(x[objet["source"]])) for x in lignes if objet["source"] and x[objet["source"]] is not None]
    textes = [titres[cle][col] for col, cle in RECHERCHE.findall(objet["dax"])] + re.findall(r'"([^"]*)"', objet["dax"])
    for t, c in set(REFERENCE.findall(SANS_CHAINE(RECHERCHE.sub("", objet["dax"])))):
        if (nu(t), c) != (table, nom):
            textes += textes_montres(nu(t), c, filtre)
    return textes


# ── (a) Pages ─────────────────────────────────────────────────────────────────────────────────
nb = sum(len(p["visuels"]) for p in pages.values())
print(f"Lu : {len(pages)} pages, {nb} visuels, {len(tables)} tables, {sum(o['genre'] == 'measure' for t in tables.values() for o in t['objets'].values())} mesures, "
      f"{len(sql)} fichiers SQL, export du {manifeste['genere_le']}.")
titre("a", "Six pages de la maquette, onglets, extraction")
verdict(list(pages) == PAGES, "a", f"pages, dans l'ordre : {ou_rien(pages)}")
verdict(dossiers == set(meta["pageOrder"]), "a", f"{len(dossiers)} dossiers de page, tous déclarés")
if list(pages) != PAGES:
    print("\nRÉSULTAT : pages différentes de la maquette, contrôle arrêté")
    sys.exit(1)
verdict(meta.get("activePageName") == pages["Synthèse"]["id"], "a", "le rapport s'ouvre sur la Synthèse")
for nom, p in pages.items():
    liens = [lien(v["visual"]) for v in p["visuels"] if v["visual"]["visualType"] == "actionButton"]
    cibles = {x for li in liens for k, x in li.items() if k in ("navigationSection", "drillthroughSection") and x}
    manque = [n for n in PAGES if n != nom and pages[n]["id"] not in cibles]
    verdict(not manque and len(p["visuels"]) > 0, "a", f"{nom} : {len(p['visuels'])} visuels, onglets vers les cinq autres pages"
            + (f" ; manque : {ou_rien(manque)}" if manque else ""))
liaison = pages["Détail"]["page"].get("pageBinding", {})
extraits = {(t, c) for _, t, c in champs(liaison)}
verdict(liaison.get("type") == "Drillthrough" and bool(extraits), "a", "Détail est une page d'extraction sur " + ou_rien(sorted(f"{t}[{c}]" for t, c in extraits)))
for nom in ("Consommation", "Contrôle"):
    sources = {(t, c) for v in pages[nom]["visuels"] for _, t, c in champs(v["visual"].get("query", {}))} & extraits
    verdict(bool(sources), "a", f"{nom} : clic droit, Extraire, depuis " + ou_rien(sorted(f"{t}[{c}]" for t, c in sources)))

# ── (b) Signets ───────────────────────────────────────────────────────────────────────────────
titre("b", "Boutons de vue : un signet par vue, une seule vue visible à la fois")
signets = {s["name"]: s for s in (lire(f) for f in sorted((RAPPORT / "bookmarks").glob("*.bookmark.json")))}
verdict(len(signets) == sum(map(len, VUES.values())), "b", f"{len(signets)} signets")
for nom, vues in VUES.items():
    p = pages[nom]
    graphes = {v["name"] for v in p["visuels"] if v["visual"]["visualType"].endswith("Chart")}
    ouverts = {v["name"] for v in p["visuels"] if not v.get("isHidden")}
    montres_par_vue = {}
    for vue in vues:
        cible = [lien(v["visual"]).get("bookmark") for v in p["visuels"]
                 if v["visual"]["visualType"] == "actionButton" and lien(v["visual"]).get("bookmark") and vue in textes_poses(v["visual"])]
        s = signets.get(cible[0]) if len(cible) == 1 else None
        if not s or s["displayName"] != vue:
            verdict(False, "b", f"{nom} : bouton « {vue} » sans signet à son nom")
            continue
        etats = s["explorationState"]["sections"][p["id"]]["visualContainers"]
        montres_par_vue[vue] = {k for k, e in etats.items() if e["singleVisual"].get("display", {}).get("mode") != "hidden"}
        connus = set(etats) <= {v["name"] for v in p["visuels"]}
        verdict(connus and len(montres_par_vue[vue] & graphes) == 1, "b",
                f"{nom} : « {vue} » montre {len(montres_par_vue[vue])} visuels dont un graphique, en masque {len(etats) - len(montres_par_vue[vue])}")
    groupe = set().union(*montres_par_vue.values()) if montres_par_vue else set()
    defaut = [v for v, m in montres_par_vue.items() if ouverts & groupe == m]
    verdict(len(defaut) == 1, "b", f"{nom} : vue ouverte par défaut : {ou_rien(defaut)}")

# ── (c) Champs ────────────────────────────────────────────────────────────────────────────────
titre("c", "Tout champ nommé existe dans le modèle, casse comprise")
cites = {c for p in pages.values() for c in champs([p["page"], p["visuels"]])}
genres = {"Column": "column", "Measure": "measure"}
absents = sorted(f"{t}[{n}]" for g, t, n in cites if tables.get(t, {"objets": {}})["objets"].get(n, {}).get("genre") != genres[g])
verdict(bool(cites) and not absents, "c", f"{len(cites)} champs cités par le rapport ; introuvables : {ou_rien(absents)}")
references = {(nu(t), c) for dax in formules.values() for t, c in REFERENCE.findall(SANS_CHAINE(dax))}
absents = sorted(f"{t}[{c}]" for t, c in references if c not in tables.get(t, {"objets": {}})["objets"])
verdict(bool(references) and not absents, "c", f"{len(references)} références Table[Colonne] dans {len(formules)} formules DAX ; introuvables : {ou_rien(absents)}")
perdues = []
for t, x in tables.items():
    if x["mart"]:
        presentes = {d[0] for d in con.execute(f"select * from read_parquet('{(MARTS / (x['mart'] + '.parquet')).as_posix()}') limit 0").description}
        perdues += [f"{t}[{n}]" for n, o in x["objets"].items() if o["source"] and o["source"] not in presentes]
verdict(not perdues, "c", f"colonnes du modèle absentes de leur Parquet : {ou_rien(perdues)}")

# ── (d) Mention des dollars ───────────────────────────────────────────────────────────────────
titre("d", f"« {MENTION} » sur chaque page à montants")
avec_montant = []
for nom, p in pages.items():
    montants, mention = set(), False
    for v in p["visuels"]:
        filtre = egalites(v)
        for _, t, n in champs([v["visual"].get("query", {}), v["visual"].get("objects", {})]):
            if n not in tables.get(t, {"objets": {}})["objets"]:
                continue  # déjà en échec au point (c)
            textes = textes_montres(t, n, filtre)
            if "$" in tables[t]["objets"][n]["format"] or any("$" in x for x in textes):
                montants.add(f"{t}[{n}]")
            mention |= n == "Image du pied" and not v.get("isHidden") and any(MENTION in x for x in textes)
    if montants:
        avec_montant.append(nom)
        verdict(mention, "d", f"{nom} : mention au pied ; montants lus par {len(montants)} champs, dont {sorted(montants)[0]}")
    else:
        verdict(True, "d", f"{nom} : aucun montant")
verdict(len(avec_montant) >= 4, "d", f"{len(avec_montant)} pages à montants")

# ── (e) Partiel ───────────────────────────────────────────────────────────────────────────────
titre("e", "« partiel » lié au drapeau de l'export")
ecrits = 0
for nom in ("fait_mois", "fait_issues", "fait_projet_mois"):
    ecarts = [x["mois"] for x in mart(nom) if ("(partiel)" in x["mois_libelle"]) != partiels.get(x["mois"], True)]
    ecrits += sum("(partiel)" in x["mois_libelle"] for x in mart(nom))
    verdict(not ecarts, "e", f"{nom} : libellés conformes à revues.csv ({ou_rien(m for m, x in partiels.items() if x)}) ; écarts : {ou_rien(ecarts)}")
colonnes_conduite = {x["ordre_colonne"]: x["colonne"] for x in mart("fait_conduite")}
verdict(("(partiel)" in colonnes_conduite[1], "(partiel)" in colonnes_conduite[2]) == (partiels[clos], partiels[courant]), "e",
        f"tableau de conduite : colonnes « {colonnes_conduite[1]} » et « {colonnes_conduite[2]} »")
en_cours = [cartes["synthese", r]["titre"] for r in (1, 2, 3)]
verdict(all(("(partiel)" in t) == partiels[courant] for t in en_cours), "e", f"cartes de la Synthèse : {ou_rien(en_cours)}")
if partiels[courant]:
    muettes = []
    for page in ("synthese", "vue", "consommation", "controle", "barrieres"):
        ecrit = " ".join([titres[page]["titre"], titres[page]["sous_titre"]] + [" ".join((x["titre"], x["detail"], x["detail_2"])) for (p_, _), x in cartes.items() if p_ == page])
        if re.search(rf"\b{repere['mois_courant_nom']}\b", ecrit, re.I) and not re.search(r"partiel|en cours", ecrit):
            muettes.append(page)
    verdict(not muettes, "e", f"pages qui citent {repere['mois_courant_nom']} sans dire qu'il est partiel : {ou_rien(muettes)}")
MOTS = re.compile(r"partiel|changement|propos[ée]e|a changé", re.I)
en_dur = [f"{t}[{n}]" for (t, n), dax in formules.items() if any(MOTS.search(x) for x in re.findall(r'"((?:[^"]|"")*)"', dax))]
poses = [t for p in pages.values() for v in p["visuels"] for t in textes_poses(v["visual"]) if MOTS.search(t)]
verdict(not en_dur and not poses, "e", f"mots « partiel », « changement », « proposée » tapés dans le DAX ou le rapport : {ou_rien(en_dur + poses)}")

# ── (f) Changement et proposée ────────────────────────────────────────────────────────────────
titre("f", "« changement » et « proposée » : l'export seul")
publies = {(r["mois"], r["mesure"]): {"oui": True, "non": False}.get(r["changement"]) for r in revues}
ecarts = [f"{x['mois']}/{x['mesure']}" for x in mart("fait_mois") if x["changement"] != publies.get((x["mois"], x["mesure"]))]
verdict(bool(publies) and not ecarts, "f", f"{len(publies)} drapeaux « changement » égaux à revues.csv ; écarts : {ou_rien(ecarts)}")
annonces = {m for m in MESURES_CONDUITE if publies.get((courant, m))}
badges = {x["mesure"] for x in mart("fait_conduite") if x["ordre_colonne"] == 3 and x["texte"] == "changement" and x["changement"]}
verdict(badges == annonces, "f", f"badges « changement » du tableau de conduite : {ou_rien(sorted(badges))}")
phrase = titres["consommation"]["titre"].lower()
verdict(all((libelle in phrase) == (m in annonces) for m, libelle in MESURES_CONDUITE.items()), "f", f"titre de Consommation : « {titres['consommation']['titre']} »")
indice = [m for m in (clos, courant) if publies.get((m, "indice"))]
verdict(("aucun changement annoncé" in titres["synthese_indice"]["sous_titre"]) == (not indice), "f",
        f"indice de la Synthèse : {len(indice)} changement publié, phrase « …{titres['synthese_indice']['sous_titre'].split(' · ')[-1]} »")
affichees = [x for x in mart("fait_decisions") if x["affichee"]]
mois_affiche = clos if any(d["mois"] == clos for d in decisions) else courant
attendues = {(d["regle"], d["action"], d["preuve"], d["effet"], d["controle"]) for d in decisions if d["mois"] == mois_affiche}
rendues = {(x["regle"], x["action"], x["preuve"], x["effet"], x["entete"][-10:]) for x in affichees}
verdict(rendues == attendues and all("proposée" in x["entete"] for x in affichees), "f",
        f"{len(affichees)} décision affichée « proposée », identique à decisions.csv ({mois_affiche})")
# Le vocabulaire du rapport remplace des mots, jamais un nombre : ceux affichés sont ceux de l'export.
nombres = lambda t: re.findall(r"\d+(?:[.,]\d+)?", t or "")
ecarts = [f"{x['mois']}/{x['rang']}" for x in mart("fait_decisions")
          if nombres(x["titre"])[1:] != nombres(x["action"]) or nombres(x["texte_preuve"]) != nombres(x["preuve"]) or nombres(x["texte_effet"]) != nombres(x["effet"])]
verdict(not ecarts, "f", f"nombres des décisions identiques à l'export après mise en vocabulaire ; écarts : {ou_rien(ecarts)}")
journaliser = {d["action"].split(" : ")[0] for d in decisions if d["mois"] == courant and d["regle"] == "R5"}
verdict({x["hook"] for x in mart("fait_barrieres_hooks") if x["proposition"] != "—"} == journaliser, "f", f"garde-fous à proposition : {ou_rien(sorted(journaliser))}")
porteurs = sorted(f for f, c in chaines_sql.items() if any("proposée" in x for x in c))
verdict(porteurs == ["models/marts/fait_decisions.sql"], "f", f"« proposée » écrit dans : {ou_rien(porteurs)}")

# ── (g) Date d'arrêt ──────────────────────────────────────────────────────────────────────────
titre("g", "Date d'arrêt des données")
verdict(repere["arret_texte"] == f"données arrêtées au {manifeste['genere_le']}", "g", f"texte : « {repere['arret_texte']} », date de export.json")
for nom, p in pages.items():
    verdict(any(n == "Image de la mention" and not v.get("isHidden") for v in p["visuels"] for _, _, n in champs(v["visual"])), "g", f"{nom} : date d'arrêt affichée")
verdict("'Repère'[arret_texte]" in formules["Repère", "Image de la mention"], "g", "l'image lit arret_texte")

# ── (h) Pages V3 ──────────────────────────────────────────────────────────────────────────────
titre("h", "Part sans les pages du site (V3) à côté de la part des livrables de projet")
kpi = next(x for x in mart("fait_kpi") if x["fenetre"] == "apres")
pct = lambda v, d: f"{100 * v:.{d}f}".replace(".", ",") + " %"
carte = cartes["vue", 2]
verdict(carte["valeur"] == pct(kpi["part_jalons"], 1) and carte["detail_2"] == f"sans les pages du site : {pct(kpi['part_jalons_sans_pages'], 1)}", "h",
        f"carte « {carte['titre']} » : {carte['valeur']}, {carte['detail_2']}")
verdict(f"Sans les pages du site, livrées sans vérification, cette part serait de {pct(kpi['part_jalons_sans_pages'], 0)}" in titres["vue"]["sous_titre"], "h",
        f"sous-titre sous « {titres['vue']['titre']} »")
verdict(all(c in formules["Cartes", "Image des cartes"] for c in ("Cartes[valeur]", "Cartes[detail_2]")), "h", "l'image des cartes dessine les deux parts dans la même carte")
exposees = sorted(k for k, x in cartes.items() if pct(kpi["part_jalons"], 1) in x["valeur"] + x["detail"] and "sans les pages" not in x["detail_2"])
verdict(not exposees, "h", f"cartes qui donnent la part sans son complément : {ou_rien(exposees)}")

# ── (i) Feu du premier passage ────────────────────────────────────────────────────────────────
titre("i", "Feu du premier passage : objectif de l'auteur, alerte du script distincte")
regles = mart("dim_regles")[0]
cible = pct(regles["cible_premier_coup"], 0)
for cle in (("synthese", 1), ("controle", 1)):
    c = cartes[cle]
    verdict("bjectif de l'auteur" in c["detail"] and cible in c["detail"] and c["detail_2"] == f"Seuil d'alerte, distinct : sous {regles['reussites_minimum']}", "i",
            f"carte {cle[0]} : « {c['detail']} » ; « {c['detail_2']} »")
x = titres["controle"]
verdict(cible not in x["titre"] or ("Le feu juge l'objectif de l'auteur" in x["sous_titre"] and "le seuil d'alerte, distinct" in x["sous_titre"]), "i",
        f"titre de Contrôle, sous-titre : « {x['sous_titre']} »")
isoles = [f"{k}" for k, c in cartes.items() if cible in c["detail"] + c["valeur"] + c["badge"] and "de l'auteur" not in c["detail"]]
verdict(not isoles, "i", f"cartes citant {cible} sans nommer l'auteur : {ou_rien(isoles)}")

# ── (j) Chiffres et seuils en dur ─────────────────────────────────────────────────────────────
titre("j", "Aucun chiffre ni seuil en dur, aucune date du jour")
tous = [(nom, t) for nom, p in pages.items() for v in p["visuels"] for t in textes_poses(v["visual"])]
trouves = [f"{n} « {t[:50]} »" for n, t in tous if re.search(r"\d", t)]
verdict(bool(tous) and not trouves, "j", f"{len(tous)} textes posés dans le rapport ; avec un chiffre : {ou_rien(trouves)}")
reperes = [e for p in pages.values() for v in p["visuels"] for o, es in v["visual"].get("objects", {}).items() if "ReferenceLine" in o for e in es]
verdict(len(reperes) == 3 and all("Measure" in json.dumps(e["properties"].get("value", {})) for e in reperes), "j", f"{len(reperes)} lignes de repère, toutes liées à une mesure")
visibles = []
for (t, n), dax in formules.items():
    # Dimensions de l'image et motifs de FORMAT mis de côté, puis balises : reste le texte lu à l'écran.
    d = re.sub(r"VAR (?:largeur|hauteur|colonnes) = SWITCH \([^)]*\)", "", dax)
    d = re.sub(r', "(?:[#0,.\s%]+|yyyy-mm-dd)"(?:, "\w\w-\w\w")?', "", d)
    texte = re.sub(r"<[^>]*>", " ", "\x00".join(re.findall(r'"((?:[^"]|"")*)"', d)))
    texte = re.sub(r"data:image/svg\+xml;utf8,|%2[35]|#[0-9A-Fa-f]{6}", "", texte)
    if re.search(r"\d", texte):
        visibles.append(f"{t}[{n}] : {re.search(r'.{0,25}[0-9].{0,25}', texte).group(0)!r}")
verdict(not visibles, "j", f"{len(formules)} formules DAX ; texte affiché avec un chiffre : {ou_rien(visibles)}")
COMPARE = re.compile(r"(\S+(?: \))?)\s*(?:<=|>=|<>|=|<|>)\s*(-?\d+(?:\.\d+)?)")
# Mise en page, pas jugement : rang d'une colonne du tableau, longueur d'une étiquette. Le « = » d'une
# déclaration VAR n'est pas une comparaison.
seuils = [f"{t}[{n}] : {m.group(0)}" for (t, n), dax in formules.items() for m in COMPARE.finditer(re.sub(r"VAR \w+ =", "VAR", SANS_CHAINE(dax)))
          if not re.search(r"\[ordre_colonne\]$", m.group(1)) and not m.string[:m.end()].rstrip("0123456789 <=>").endswith("LEN ( nom )")]
verdict(not seuils, "j", f"comparaisons du DAX à un nombre : {ou_rien(seuils)}")
modeles = {f: re.sub(r"length\(split_part\([^()]*\)\) <= \d+", "", t) for f, t in hors_chaines.items() if f.startswith(("models/marts", "models/intermediate"))}
seuils = [f"{f} : {m.group(0)}" for f, t in modeles.items() for m in COMPARE.finditer(t) if m.group(2) not in ("0", "1")]
decimaux = [f"{f} : {x}" for f, t in modeles.items() for x in re.findall(r"(?<![\w.])\d*\.\d+", t)]
verdict(bool(modeles) and not seuils and not decimaux, "j", f"{len(modeles)} modèles SQL ; comparaisons à un nombre autre que 0 ou 1 : {ou_rien(seuils)} ; décimaux : {ou_rien(decimaux)}")
chiffres = [f"{f} : {c[:50]!r}" for f, cs in chaines_sql.items() if f in modeles for c in cs if re.search(r"\d\s*(?:%|\$|sur\b)|\b(?!1\b)\d{1,3}\b\s+[a-zé]{3}", c)]
verdict(not chiffres, "j", f"valeurs tapées dans une phrase SQL : {ou_rien(chiffres)}")
JOUR_SQL, JOUR_DAX = re.compile(r"\bcurrent_(?:date|timestamp)\b|\b(?:now|today)\s*\(", re.I), re.compile(r"\b(?:UTC)?(?:TODAY|NOW)\s*\(", re.I)
jour = [f for f, t in sql.items() if JOUR_SQL.search(t)] + [f"{t}[{n}]" for (t, n), d in formules.items() if JOUR_DAX.search(d)]
verdict(not jour, "j", f"date du jour lue dans : {ou_rien(jour)}")

# ── (k) Statistique et règles ─────────────────────────────────────────────────────────────────
titre("k", "Aucune formule d'intervalle, de test ou de règle hors des deux feux")
LOIS = "macros/lois_exactes.sql"
STAT_SQL = re.compile(r"\b(quantile\w*|percentile\w*|approx_quantile|stddev\w*|var_\w+|variance|covar\w*|corr|regr_\w+|random|setseed|lgamma|gamma|factorial|exp|ln|log\w*|erf\w*|sqrt)\s*\(", re.I)
STAT_DAX = re.compile(r"\b(MEDIANX?|PERCENTILEX?\.\w+|STDEVX?\.\w+|VARX?\.[PS]|CONFIDENCE\.\w+|(?:NORM|T|F|CHISQ|BETA|BINOM|EXPON|POISS[O]N)\.\w+(?:\.\w+)*|RAND\w*|LINESTX?|EXP|LN|LOG10|LOG|SQRT|COMBIN\w*|FACT)\s*\(", re.I)
trouves = [f"{f} : {m.group(1)}" for f, t in hors_chaines.items() if f != LOIS for m in STAT_SQL.finditer(t)]
verdict(LOIS in sql and bool(STAT_SQL.search(sql[LOIS])) and not trouves, "k", f"fonctions statistiques en SQL hors {LOIS} : {ou_rien(trouves)}")
trouves = [f"{t}[{n}] : {m.group(1)}" for (t, n), d in formules.items() for m in STAT_DAX.finditer(SANS_CHAINE(d))]
verdict(not trouves, "k", f"fonctions statistiques en DAX : {ou_rien(trouves)}")
appels = sorted({(f, m) for f, t in sql.items() if f != LOIS for m in re.findall(r"\b(binomiale_\w+|feu_\w+)\s*\(", t)})
permis = {"models/intermediate/int_premier_passage.sql", "models/marts/fait_cartes.sql", "models/verif/verif_cas_feux.sql"}
verdict(bool(appels) and {f for f, _ in appels} <= permis, "k", "feux appelés par : " + ou_rien(sorted({f.split("/")[-1] for f, _ in appels})))
bornes = [f"{x['mois']}/{x['mesure']}" for x in mart("fait_mois") for r in revues if (r["mois"], r["mesure"]) == (x["mois"], x["mesure"])
          and any((float(r[b]) if r[b] else None) != x[b] for b in ("bas", "haut"))]
verdict(not bornes, "k", f"intervalles recopiés de revues.csv ; écarts : {ou_rien(bornes)}")
citent = sorted(f for f, c in chaines_sql.items() if any(re.fullmatch(r"R\d", x) for x in c))
citent_dax = [f"{t}[{n}]" for (t, n), d in formules.items() if re.search(r'"R\d"', d)]
verdict(citent == ["models/marts/fait_barrieres_hooks.sql"] and "ref('stg_decisions')" in sql[citent[0]] and not citent_dax, "k",
        f"règle nommée dans : {ou_rien(citent + citent_dax)}, pour lire les propositions de decisions.csv")

# ── (l) Nomenclature ─────────────────────────────────────────────────────────────────────────
titre("l", "Une seule nomenclature, celle du lecteur")
INTERNE = re.compile(r"\bjalons?\b|\bcritères?\b|\bpréfixe|\bappels?\b|\bbarrières?\b|échappé|évaluateur|premiers? passages?|\bV3\b|\bcontrats?\b|\bhooks?\b|\bcontextes?\b|au-dessus de high", re.I)
lisibles = [(f"titre {k}", v) for k, x in titres.items() for c, v in x.items() if c != "cle"]
lisibles += [(f"carte {k[0]} {k[1]}", x[c]) for k, x in cartes.items() for c in ("titre", "valeur", "detail", "detail_2", "badge")]
lisibles += [("décision", x[c]) for x in affichees for c in ("entete", "titre", "en_clair", "texte_preuve", "texte_effet")]
lisibles += [("conduite", x[c]) for x in mart("fait_conduite") for c in ("libelle", "explication", "colonne", "texte")]
lisibles += [("garde-fou", x[c]) for x in mart("fait_barrieres_hooks") for c in ("libelle", "effet", "declenchements_texte", "proposition")]
lisibles += [("poste", x["poste_libelle"]) for x in mart("fait_semaine_poste")] + [("issue", x["issue_libelle"]) for x in mart("fait_issues")]
lisibles += [("projet", x["detail_texte"]) for x in mart("fait_projet_mois")] + [("statut", x["statut_libelle"]) for x in mart("fait_contrats")]
lisibles += [(f"page {n}", t) for n, t in tous] + [(f"champ {t}", n) for _, t, n in cites if (t, n) and n[:1].isupper()]
lisibles += [(f"{t}[{n}]", re.sub(r"<[^>]*>", " ", x)) for (t, n), dax in formules.items() for x in re.findall(r'"((?:[^"]|"")*)"', RECHERCHE.sub("", dax)) if " " in x]
trouves = sorted({f"{ou} « {t[:60]} »" for ou, t in lisibles if INTERNE.search(t or "")})
verdict(len(lisibles) > 200 and not trouves, "l", f"{len(lisibles)} textes lisibles ; vocabulaire interne : {ou_rien(trouves)}")

print()
if echecs:
    print(f"RÉSULTAT : {len(echecs)} échec(s)")
    for e in echecs:
        print(f"  - {e}")
    sys.exit(1)
print("RÉSULTAT : rapport conforme")
