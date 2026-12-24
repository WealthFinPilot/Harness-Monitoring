"""Recoupement du rapport : les marts Parquet disent-ils la même chose que l'export ?

Python pur, depuis les définitions du contrat : ce script ne reprend ni le SQL des marts ni le
calcul du harness. DuckDB ne sert qu'à lire les Parquet.

  1. les onze mesures mensuelles et leurs effectifs égalent revues.csv, la page du harness ;
  2. contrats + sessions sans jalon = total des sessions ;
  3. recalculés depuis les CSV : les trois postes par semaine, les quatre indicateurs sur les deux
     fenêtres, les trois vues, le Pareto sur trois axes, la validation des livrables
     (comptes, bornes, feu) et les quatre cartes de la Synthèse.

Usage : .venv/Scripts/python outils/recoupement_revue.py [--export DOSSIER] [--mart DOSSIER]
        [--pages N]
Code 0 si tout concorde, 1 au premier écart ou refus.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import median

import duckdb

RACINE = Path(__file__).resolve().parents[1]
MESURES = ["total", "indice", "indice_avant", "defauts_echappes", "interventions", "prefixe", "contexte",
           "cout_appel", "effort_fort", "hors_jalon", "outillage"]
OUTILLAGE = ("harness", "wiki")
DEBUT_VUES = date(2026, 10, 26)  # lundi de S44 : définition du contrat
TOLERANCE = 0.000002             # relative ; absolue sous 1


class Recoupement:
    """Compte les comparaisons et garde les écarts, par rubrique."""

    def __init__(self) -> None:
        self.comparaisons: Counter = Counter()
        self.ecarts: list[str] = []

    def egal(self, rubrique: str, quoi: str, attendu, obtenu) -> None:
        """Deux nombres à la tolérance près ; un vide reste un vide ; le reste à l'identique."""
        self.comparaisons[rubrique] += 1
        nombres = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (attendu, obtenu))
        if nombres:
            juste = abs(attendu - obtenu) <= TOLERANCE * max(1.0, abs(attendu))
        else:
            juste = attendu == obtenu
        if not juste:
            self.ecarts.append(f"{rubrique} · {quoi} : attendu {attendu!r}, mart {obtenu!r}")


def nombre(texte: str) -> float | None:
    return float(texte) if texte != "" else None


def lundi(jour: date) -> date:
    return jour - timedelta(days=jour.weekday())


def semaine_iso(jour: date) -> str:
    annee, numero, _ = jour.isocalendar()
    return f"{annee}-W{numero:02d}"


def queues(x: int, n: int, p: float) -> tuple[float, float]:
    """(P(X ≤ x), P(X ≥ x)) d'une binomiale(n, p)."""
    loi = [math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(n + 1)]
    return math.fsum(loi[: x + 1]), math.fsum(loi[x:])


class Export:
    """Les CSV de l'export et ce qui s'en déduit, selon les définitions du contrat."""

    def __init__(self, dossier: Path) -> None:
        self.meta = json.loads((dossier / "export.json").read_text(encoding="utf-8"))
        if self.meta.get("version_schema") != 5 or self.meta.get("variante") != "public":
            raise SystemExit(f"REFUS : export version {self.meta.get('version_schema')}, variante "
                             f"{self.meta.get('variante')} ; attendu version 5, variante public.")

        def lire(nom: str) -> list[dict]:
            with (dossier / f"{nom}.csv").open(encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))

        self.lire = lire
        self.seuils = self.meta["seuils"]
        self.genere_le = date.fromisoformat(self.meta["genere_le"])
        self.debut = date.fromisoformat(self.meta["periode"][0])
        self.sessions = {s["session"]: s for s in lire("sessions")}
        self.usd = {k: math.fsum(float(s[c]) for c in ("usd_principal", "usd_sous_agents", "usd_interne"))
                    for k, s in self.sessions.items()}
        self.jour = {k: date.fromisoformat(s["jour"]) for k, s in self.sessions.items()}
        self.contrats = {c["contrat"]: c for c in lire("contrats")}
        self.liens: dict[str, list[tuple[str, float]]] = defaultdict(list)
        for l in lire("sessions_contrats"):
            self.liens[l["session"]].append((l["contrat"], float(l["part"])))
        self.revues = {(l["mois"], l["mesure"]): l for l in lire("revues")}

        # Projet renommé : tous ses contrats repris, tous dans un même autre projet hors outillage.
        cibles: dict[str, set] = defaultdict(set)
        for c in self.contrats.values():
            successeur = self.contrats.get(c["successeur"])
            cible = successeur["projet"] if successeur is not None else None
            repris = c["statut"] == "introuvable" and cible != c["projet"]
            cibles[c["projet"]].add(cible if repris else None)
        self.actuel = {p: next(iter(v)) for p, v in cibles.items()
                       if len(v) == 1 and None not in v and not v & set(OUTILLAGE)}

        # Passages par contrat actuel : ancien nom d'abord, puis jour, puis rang.
        passages: dict[str, list] = defaultdict(list)
        for e in lire("evaluations"):
            if e["contrat"] and e["verdict"]:
                repris = self.contrats[e["contrat"]]["successeur"]
                passages[repris or e["contrat"]].append(
                    (not repris, e["jour"], int(e["passage"] or 10**6), e["verdict"]))
        evalues = {e["contrat"] for e in lire("evaluations") if e["contrat"]}
        evalues |= {self.contrats[c]["successeur"] for c in evalues if self.contrats[c]["successeur"]}
        self.verdicts = {k: [v for *_, v in sorted(l)] for k, l in passages.items()}

        self.cout_jalon: dict[str, float] = defaultdict(float)
        for session, liens in self.liens.items():
            for contrat, part in liens:
                self.cout_jalon[contrat] += part * self.usd[session]
        self.pages = {k for k, c in self.contrats.items()
                      if c["statut"] == "accepté" and c["criteres"] == "" and c["modifications"] == ""
                      and c["defauts_echappes"] == "" and k not in evalues}

    def nom_actuel(self, projet: str) -> str:
        return self.actuel.get(projet, projet)

    def jalons_de_projet(self) -> list[tuple[str, date, float]]:
        """(contrat, clôture, coût) des jalons de projet terminés au coût entièrement mesuré."""
        sortie = []
        for k, c in self.contrats.items():
            if (c["statut"] == "accepté" and c["clos"] and k in self.cout_jalon
                    and self.nom_actuel(c["projet"]) not in OUTILLAGE
                    and (k in self.pages or date.fromisoformat(c["ouvert"]) >= self.debut)):
                sortie.append((k, date.fromisoformat(c["clos"]), self.cout_jalon[k]))
        return sortie

    def semaines(self) -> list[date]:
        """Lundis des semaines closes, de la première mesurée à la dernière."""
        dernier_dimanche = self.genere_le - timedelta(days=self.genere_le.isoweekday())
        debut, fin = lundi(self.debut), dernier_dimanche - timedelta(days=6)
        return [debut + timedelta(weeks=i) for i in range((fin - debut).days // 7 + 1)]

    def postes(self) -> dict[date, defaultdict]:
        """Dépense de chaque semaine close par poste ; `pages` : part des jalons venant des pages."""
        sortie = {l: defaultdict(float) for l in self.semaines()}
        for k, s in self.sessions.items():
            c = sortie.get(lundi(self.jour[k]))
            if c is None:
                continue
            if s["projet"] in OUTILLAGE:
                c["outillage"] += self.usd[k]
            elif not self.liens.get(k):
                c["sans"] += self.usd[k]
            else:
                for contrat, part in self.liens[k]:
                    c["jalons"] += part * self.usd[k]
                    if contrat in self.pages:
                        c["pages"] += part * self.usd[k]
        return sortie


class Marts:
    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier

    def lignes(self, nom: str) -> list[dict]:
        fichier = self.dossier / f"{nom}.parquet"
        if not fichier.is_file():
            raise SystemExit(f"REFUS : mart absent : {nom}.parquet (lancer d'abord python -m pipeline).")
        with duckdb.connect(":memory:") as con:
            curseur = con.execute("SELECT * FROM read_parquet(?)", [fichier.as_posix()])
            noms = [d[0] for d in curseur.description]
            return [dict(zip(noms, l)) for l in curseur.fetchall()]


def mesures_mensuelles(r: Recoupement, e: Export, m: Marts) -> None:
    mart = {(l["mois"], l["mesure"]): l for l in m.lignes("fait_mois")}
    attendus = {k for k in e.revues if k[1] in MESURES}
    r.egal("mois", "mois et mesures présents", sorted(attendus), sorted(k for k in mart if k[1] in MESURES))
    for cle in sorted(attendus & set(mart)):
        ref, ligne = e.revues[cle], mart[cle]
        r.egal("mois", f"{cle[0]} {cle[1]}", nombre(ref["valeur"]), ligne["valeur"])
        r.egal("mois", f"{cle[0]} {cle[1]} (effectif)", nombre(ref["effectif"]), ligne["effectif"])


def totaux(r: Recoupement, e: Export, m: Marts) -> None:
    total = math.fsum(e.usd.values())
    contrats = math.fsum(l["usd_reparti"] or 0 for l in m.lignes("fait_contrats"))
    hors = math.fsum(l["usd_total"] for l in m.lignes("fait_sessions") if l["hors_jalon"])
    r.comparaisons["total"] += 1
    if abs(contrats + hors - total) > 0.01:
        r.ecarts.append(f"total · contrats {contrats:.6f} $ + hors jalon {hors:.6f} $ ≠ sessions {total:.6f} $")


def vue_d_ensemble(r: Recoupement, e: Export, m: Marts) -> None:
    postes, semaines = e.postes(), e.semaines()
    mart = {(l["debut_semaine"], l["poste"]): l for l in m.lignes("fait_semaine_poste")}
    r.egal("postes", "semaines et postes",
           sorted((s, p) for s in semaines for p in ("jalons", "outillage", "sans")), sorted(mart))
    cumul: defaultdict[str, float] = defaultdict(float)
    for s in semaines:
        for poste in ("jalons", "outillage", "sans"):
            cumul[poste] += postes[s][poste]
            ligne = mart.get((s, poste))
            if ligne:
                r.egal("postes", f"{semaine_iso(s)} {poste}", float(postes[s][poste]), ligne["usd"])
                r.egal("vue 1 (cumul)", f"{semaine_iso(s)} {poste}", float(cumul[poste]), ligne["usd_cumule"])

    jalons = e.jalons_de_projet()
    fenetre = 4
    minimum = e.seuils["jalons_indice_minimum"]

    def mesurer(lundis: list[date]) -> tuple[float | None, int]:
        couts = [usd for k, clos, usd in jalons if k not in e.pages and lundi(clos) in lundis]
        return (median(couts) if len(couts) >= minimum else None), len(couts)

    kpi = {l["fenetre"]: l for l in m.lignes("fait_kpi")}
    dernier = semaines[-1]
    for nom, recul in (("apres", 0), ("avant", fenetre)):
        lundis = [dernier - timedelta(weeks=recul + i) for i in range(fenetre - 1, -1, -1)]
        couverte = lundis[0] >= e.debut
        t: defaultdict[str, float] = defaultdict(float)
        for s in lundis:
            for poste, usd in postes.get(s, {}).items():
                t[poste] += usd
        total = math.fsum(t[p] for p in ("jalons", "outillage", "sans"))

        def part(x: float) -> float | None:
            return x / total if couverte and total else None

        mediane, n = mesurer(lundis)
        attendu = {"usd_semaine": total / fenetre if couverte else None,
                   "part_jalons": part(t["jalons"]),
                   "part_jalons_sans_pages": part(t["jalons"] - t["pages"]),
                   "part_outillage": part(t["outillage"]),
                   "part_sans_contrat": part(t["sans"]),
                   "mediane_jalon": mediane if couverte else None,
                   "jalons": n if couverte else None}
        for colonne, valeur in attendu.items():
            r.egal("quatre indicateurs", f"{nom} {colonne}", valeur, kpi[nom][colonne])

    vues = [s for s in semaines if s >= DEBUT_VUES]
    traj = {l["debut_semaine"]: l for l in m.lignes("fait_trajectoire")}
    r.egal("vue 2 (trajectoire)", "semaines", vues, sorted(traj))
    nb, usd = 0, 0.0
    for s in vues:
        clos = [(k, c) for k, quand, c in jalons if lundi(quand) == s]
        nb, usd = nb + len(clos), usd + math.fsum(c for _, c in clos)
        if s in traj:
            r.egal("vue 2 (trajectoire)", f"{semaine_iso(s)} jalons cumulés", nb, traj[s]["jalons_cumules"])
            r.egal("vue 2 (trajectoire)", f"{semaine_iso(s)} coût cumulé", usd, traj[s]["usd_cumule"])
            r.egal("vue 2 (trajectoire)", f"{semaine_iso(s)} pages", sum(k in e.pages for k, _ in clos),
                   traj[s]["pages"])

    glissant = {l["debut_semaine"]: l for l in m.lignes("fait_cout_jalon")}
    r.egal("vue 3 (coût par jalon)", "semaines", vues[fenetre - 1:], sorted(glissant))
    for i in range(fenetre - 1, len(vues)):
        mediane, n = mesurer(vues[i - fenetre + 1: i + 1])
        if vues[i] in glissant:
            r.egal("vue 3 (coût par jalon)", f"{semaine_iso(vues[i])} jalons", n, glissant[vues[i]]["jalons"])
            r.egal("vue 3 (coût par jalon)", f"{semaine_iso(vues[i])} médiane", mediane, glissant[vues[i]]["mediane"])


def pareto(r: Recoupement, e: Export, m: Marts) -> None:
    dernier_dimanche = e.semaines()[-1] + timedelta(days=6)
    actives = {k for k, j in e.jour.items() if dernier_dimanche - timedelta(days=27) <= j <= dernier_dimanche}
    axes: dict[str, defaultdict] = {nom: defaultdict(float) for nom in ("Projets", "Sous-agents", "Skills")}
    for k in actives:
        axes["Projets"][e.nom_actuel(e.sessions[k]["projet"])] += e.usd[k]
    for a in e.lire("sous_agents"):
        if a["session"] in actives:
            axes["Sous-agents"][a["type"]] += float(a["usd"])
    for k in e.lire("skills"):
        if k["session"] in actives:
            axes["Skills"][k["skill"]] += float(k["appels"])

    mart = m.lignes("fait_pareto")
    for axe, valeurs in axes.items():
        tri = sorted(valeurs.items(), key=lambda x: (-round(x[1], 6), x[0]))
        total = math.fsum(valeurs.values())
        if len(tri) > 11:
            tri = tri[:10] + [(f"Autres ({len(tri) - 10})", math.fsum(v for _, v in tri[10:]))]
        lignes = sorted((l for l in mart if l["axe"] == axe), key=lambda l: l["rang"])
        r.egal(f"Pareto {axe}", "éléments dans l'ordre", [n for n, _ in tri], [l["element"] for l in lignes])
        cumul = 0.0
        for (nom, v), ligne in zip(tri, lignes):
            dans_80 = cumul < 0.8 - 1e-9
            cumul += v / total
            r.egal(f"Pareto {axe}", nom, float(v), ligne["valeur"])
            r.egal(f"Pareto {axe}", f"{nom} (cumul)", cumul, ligne["part_cumulee"])
            r.egal(f"Pareto {axe}", f"{nom} (dans les 80 %)", dans_80, ligne["dans_80"])


def validation(r: Recoupement, e: Export, m: Marts) -> None:
    """Issue de chaque livrable accepté, par mois de clôture ; bornes et feu contre l'objectif."""
    with (RACINE / "dbt" / "seeds" / "reglage_feux.csv").open(encoding="utf-8", newline="") as f:
        reglage = {l["cle"]: float(l["valeur"]) for l in csv.DictReader(f)}
    orange, rouge = reglage["alerte_orange"], reglage["alerte_rouge"]
    cible = reglage["controle_cible_sans_arbitrage"]

    issues: dict[str, Counter] = defaultdict(Counter)
    termines: Counter = Counter()
    exigences: dict[str, list[int]] = defaultdict(list)
    for k, c in e.contrats.items():
        if c["statut"] != "accepté" or not c["clos"]:
            continue
        mois = c["clos"][:7]
        termines[mois] += 1
        if c["criteres"]:
            exigences[mois].append(int(c["criteres"]))
        if k in e.pages:
            continue
        v = e.verdicts.get(k)
        issues[mois]["sans_verification" if not v else "premier_coup" if v[0] == "ACCEPTÉ"
                     else "apres_correction" if v[-1] == "ACCEPTÉ" else "tranche"] += 1

    mart = {l["mois"]: l for l in m.lignes("fait_validation")}
    r.egal("validation", "mois", sorted(issues), sorted(mart))
    taux: dict[str, float | None] = {}
    for mois in sorted(set(issues) & set(mart)):
        i, ligne = issues[mois], mart[mois]
        for issue in ("premier_coup", "apres_correction", "tranche", "sans_verification"):
            r.egal("validation", f"{mois} {issue}", i[issue], ligne[issue])
        k, n = i["premier_coup"] + i["apres_correction"], i["premier_coup"] + i["apres_correction"] + i["tranche"]
        taux[mois] = k / n if n else None
        r.egal("validation", f"{mois} taux", taux[mois], ligne["taux"])
        if n:
            attendus = [x for x in range(n + 1) if min(queues(x, n, cible)) >= orange]
            bas, haut = queues(k, n, cible)
            r.egal("validation", f"{mois} min", min(attendus), ligne["mini"])
            r.egal("validation", f"{mois} max", max(attendus), ligne["maxi"])
            r.egal("validation", f"{mois} feu", "rouge" if bas < rouge else "orange" if min(bas, haut) < orange else "vert", ligne["feu"])

    courant = e.genere_le.strftime("%Y-%m")
    avant = max((x for x in termines if x < courant), default="")
    cartes = {l["rang"]: l for l in m.lignes("fait_cartes") if l["page"] == "synthese"}

    def entier(x: float) -> str:
        return f"{x:.1f}".replace(".", ",").removesuffix(",0")

    def pourcent(x: float | None) -> str:
        return "—" if x is None else f"{100 * x:.0f}\xa0%"

    def signe(ecart: float, unite: str) -> str:
        if round(ecart) == 0:
            return "stable"
        s = "s" if unite == "point" and round(abs(ecart)) > 1 else ""
        return f"{'+' if ecart > 0 else '−'}{abs(ecart):.0f}\xa0{unite}{s}"

    outillage = {x: float(e.revues[x, "outillage"]["valeur"]) for x in (courant, avant)}
    med = {x: median(exigences[x]) for x in (courant, avant)}
    attendus = {1: (str(termines[courant]), signe(100 * (termines[courant] / termines[avant] - 1), "%")),
                2: (entier(med[courant]), signe(100 * (med[courant] / med[avant] - 1), "%")),
                3: (pourcent(taux[courant]), signe(100 * (taux[courant] - taux[avant]), "point")),
                4: (pourcent(outillage[courant]), signe(100 * (outillage[courant] - outillage[avant]), "point"))}
    for rang, (valeur, evolution) in attendus.items():
        c = cartes[rang]
        ecrit = c["detail_2"] if rang == 3 else c["badge"]
        r.egal("cartes de la Synthèse", f"carte {rang}", (valeur, evolution), (c["valeur"], ecrit.split(" par rapport")[0]))


def main(argv: list[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):  # console Windows en cp1252
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Recoupe les marts avec l'export.")
    p.add_argument("--export", type=Path, default=RACINE / "donnees" / "export")
    p.add_argument("--mart", type=Path, default=RACINE / "donnees" / "mart")
    p.add_argument("--pages", type=int, default=11, help="nombre de pages V3 attendues")
    args = p.parse_args(argv)

    arguments = " ".join(argv if argv is not None else sys.argv[1:])
    print(f"Commande : python outils/recoupement_revue.py {arguments}".rstrip())
    e, m, r = Export(args.export), Marts(args.mart), Recoupement()
    print(f"Export du {e.meta['genere_le']} : {len(e.sessions)} sessions, {len(e.contrats)} contrats, "
          f"{len(e.pages)} page(s) V3, {math.fsum(e.usd.values()):.2f} $")
    r.egal("pages", "nombre de pages V3", args.pages, len(e.pages))
    r.egal("pages", "pages marquées dans le mart", sorted(e.pages),
           sorted(l["contrat"] for l in m.lignes("fait_contrats") if l["est_page"]))
    for controle in (mesures_mensuelles, totaux, vue_d_ensemble, pareto, validation):
        controle(r, e, m)

    for rubrique, n in r.comparaisons.items():
        faux = sum(x.startswith(f"{rubrique} ·") for x in r.ecarts)
        print(f"   {rubrique:28} {n:5} comparaison(s)   {'conforme' if not faux else f'{faux} ÉCART(S)'}")
    for ecart in r.ecarts[:40]:
        print("ÉCART", ecart)
    print(f"Résultat : {'conforme' if not r.ecarts else f'{len(r.ecarts)} écart(s)'}")
    return 1 if r.ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
