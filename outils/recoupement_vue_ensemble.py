"""Recoupement du critère C2 (jalons 5 et 6) : chaque nombre de la page « Vue d'ensemble » est
calculé deux fois, y compris les quatre vues du graphique de rendement (jalon 6).

- Côté export : depuis les CSV et export.json de donnees/export/, en Python pur (csv, datetime,
  decimal). Aucune requête du pipeline n'est reprise ; la médiane est écrite ici à la main (valeur
  du milieu, ou moyenne des deux du milieu), sur des décimaux exacts.
- Côté marts : depuis les Parquet de donnees/mart/, ceux que lit Power BI.

Chaque indicateur est imprimé avec ses deux valeurs ; les nombres de la phrase de titre sont
extraits et comparés aux nombres calculés ici. Code 1 au moindre écart (tolérance 1e-6, soit
1 équivalent token).

Usage : .venv/Scripts/python outils/recoupement_vue_ensemble.py [--export DOSSIER] [--mart DOSSIER]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import duckdb

RACINE = Path(__file__).resolve().parents[1]
TOLERANCE = 1e-6
MILLION = Decimal(10**6)


def lire(dossier: Path, table: str) -> list[dict[str, str]]:
    """Lignes d'un CSV, en dictionnaires de chaînes (champ vide = '')."""
    with (dossier / f"{table}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def mediane(valeurs: list[Decimal]) -> Decimal | None:
    """Valeur du milieu ; effectif pair : moyenne des deux du milieu ; aucune valeur : None."""
    v = sorted(valeurs)
    n = len(v)
    if n == 0:
        return None
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def lundi(j: date) -> date:
    return j - timedelta(days=j.weekday())


def classement(totaux: dict[str, Decimal]) -> list[tuple[str, float]]:
    """Éléments par valeur décroissante, puis par nom."""
    return [(k, float(v)) for k, v in sorted(totaux.items(), key=lambda kv: (-kv[1], kv[0]))]


def projets_actuels(contrats: list[dict[str, str]]) -> dict[str, str]:
    """Nom actuel de chaque projet renommé : tous ses contrats « introuvable », et tous leurs
    successeurs dans un même autre projet. Écrit ici à la main, sans reprendre le SQL."""
    projet_de = {c["contrat"]: c["projet"] for c in contrats}
    par_projet: dict[str, list[dict[str, str]]] = defaultdict(list)
    for c in contrats:
        par_projet[c["projet"]].append(c)
    renommes = {}
    for projet, liste in par_projet.items():
        cibles = {projet_de.get(c["successeur"]) for c in liste}
        if all(c["statut"] == "introuvable" for c in liste) and len(cibles) == 1:
            cible = cibles.pop()
            if cible is not None and cible != projet:
                renommes[projet] = cible
    return renommes


def ratio(a: Decimal, b: Decimal) -> float | None:
    return float(a / b) if b else None


def depuis_export(dossier: Path) -> dict[str, object]:
    meta = json.loads((dossier / "export.json").read_text(encoding="utf-8"))
    maintenant, debut = date.fromisoformat(meta["genere_le"]), date.fromisoformat(meta["periode"][0])

    def semaine(j: str) -> date:
        """Lundi du jour ; un jour UTC postérieur à la date d'arrêt locale compte à cette date."""
        return lundi(min(date.fromisoformat(j), maintenant))

    sessions = lire(dossier, "sessions")
    couts = {s["session"]: (Decimal(s["cout_principal"]) + Decimal(s["cout_sous_agents"])) / MILLION for s in sessions}
    semaine_de = {s["session"]: semaine(s["jour"]) for s in sessions}
    total = sum(couts.values(), Decimal(0))

    par_semaine: dict[date, Decimal] = defaultdict(Decimal)
    for s, c in couts.items():
        par_semaine[semaine_de[s]] += c
    grille = [lundi(debut) + timedelta(days=7 * i) for i in range((lundi(maintenant) - lundi(debut)).days // 7 + 1)]
    closes = [w for w in grille if w >= debut and w + timedelta(days=6) < maintenant]

    agents: dict[str, Decimal] = defaultdict(Decimal)
    consultations: dict[date, int] = defaultdict(int)
    for a in lire(dossier, "sous_agents"):
        agents[a["type"]] += Decimal(a["cout"]) / MILLION
        if a["type"] == "bibliothecaire":
            consultations[semaine_de[a["session"]]] += int(a["lancements"])
    skills: dict[str, Decimal] = defaultdict(Decimal)
    for k in lire(dossier, "skills"):
        skills[k["skill"]] += int(k["appels"])
    pages: dict[date, int] = defaultdict(int)
    if meta["notes"] is not None:
        for c in lire(dossier, "connaissances"):
            pages[semaine(c["jour"])] += int(c["notes"])

    # Rendement (jalon 6) : jalons acceptés à la semaine de clos, consommation des projets attribués,
    # heures actives des sessions dont actif_min est connu.
    contrats = lire(dossier, "contrats")
    actuel = projets_actuels(contrats)
    nom = lambda p: actuel.get(p, p)  # noqa: E731
    acceptes = [c for c in contrats if c["statut"] == "accepté" and c["clos"]]
    livreurs = {nom(c["projet"]) for c in acceptes}
    jalons: dict[date, int] = defaultdict(int)
    for c in acceptes:
        jalons[lundi(min(max(date.fromisoformat(c["clos"]), debut), maintenant))] += 1
    attribue: dict[date, Decimal] = defaultdict(Decimal)
    avec_actif: dict[date, Decimal] = defaultdict(Decimal)
    minutes: dict[date, int] = defaultdict(int)
    for s in sessions:
        w = semaine_de[s["session"]]
        if nom(s["projet"]) in livreurs:
            attribue[w] += couts[s["session"]]
        if s["actif_min"]:
            avec_actif[w] += couts[s["session"]]
            minutes[w] += int(s["actif_min"])
    en_cours = lundi(maintenant)
    # Croissance par palier : total de la semaine / total de la précédente - 1, si les deux bases
    # atteignent une semaine typique (médiane des semaines closes, consommation et jalons).
    conso_typique = mediane([par_semaine[w] for w in closes])
    jalons_typique = mediane([Decimal(jalons[w]) for w in closes])
    rendement, cj, ca, cc = {}, 0, Decimal(0), Decimal(0)
    for w in grille:
        cj_avant, cc_avant = cj, cc
        cj, ca, cc = cj + jalons[w], ca + attribue[w], cc + par_semaine[w]
        base_ok = (w != en_cours and conso_typique is not None and cc_avant > 0 and cj_avant > 0
                   and cc_avant >= conso_typique and cj_avant >= jalons_typique)
        fermee = w != en_cours
        heures = Decimal(minutes[w]) / 60
        rendement[w.isoformat()] = (
            jalons[w], cj, float(attribue[w]),
            ratio(attribue[w], Decimal(jalons[w])) if fermee else None,
            ratio(ca, Decimal(cj)) if fermee else None,
            ratio(avec_actif[w], heures) if fermee else None,
            float(cc / cc_avant - 1) if base_ok else None,
            float(Decimal(cj) / cj_avant - 1) if base_ok else None)
    non_attribue = total - sum(attribue.values(), Decimal(0))

    cumul, serie = Decimal(0), {}
    for w in grille:
        cumul += par_semaine[w]
        serie[w.isoformat()] = (float(par_semaine[w]), float(cumul), w not in closes,
                                pages.get(w, 0) if pages and w >= min(pages) else None,
                                consultations.get(w, 0) if consultations and w >= min(consultations) else None)
    med_s, med_w = mediane(list(couts.values())), mediane([par_semaine[w] for w in closes])
    fr = lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    sous_agents = sum(agents.values(), Decimal(0))
    biblio = agents.get("bibliothecaire", Decimal(0))
    return {
        "Période": (debut.isoformat(), maintenant.isoformat()),
        "Consommation cumulée (M)": float(total),
        "Sessions": len(sessions),
        "Médiane par session (M)": None if med_s is None else float(med_s),
        "Moyenne par session (M)": float(total / len(sessions)) if sessions else None,
        "Semaines closes": len(closes),
        "Médiane par semaine close (M)": None if med_w is None else float(med_w),
        "Consommation des sous-agents (M)": float(sous_agents),
        "Consultations de la base": sum(consultations.values()),
        "Part du bibliothécaire dans les sous-agents": float(biblio / sous_agents) if sous_agents else None,
        "Pages créées": meta["notes"],
        "Classement des sous-agents (M)": classement(agents),
        "Classement des skills (appels)": classement(skills),
        "Semaines (conso, cumul, partielle, pages, consultations)": serie,
        "Jalons acceptés": len(acceptes),
        "Part non attribuée": float(non_attribue / total) if total else None,
        "Semaines (jalons, cumul jalons, attribué M, M/jalon, M/jalon cumulé, M/h active, croissance tokens, croissance jalons)": rendement,
        "Nombres de la phrase": [fr(float(total)), str(len(sessions)), fr(float(med_s or 0))]
                                + ([fr(float(med_w))] if med_w is not None else []),
    }


def depuis_marts(mart: Path) -> dict[str, object]:
    with duckdb.connect(":memory:") as con:
        def q(sql: str, nom: str) -> list[tuple]:
            return con.execute(sql.format(t="read_parquet(?)"), [(mart / f"{nom}.parquet").as_posix()]).fetchall()
        [(debut, fin, total, n, med_s, moy, closes, med_w, sa, cons, part, pages, phrase, jalons, non_attr)] = q(
            "SELECT periode_debut, maintenant, conso_cumulee_m, sessions, mediane_session_m, moyenne_session_m, "
            "semaines_closes, mediane_semaine_m, conso_sous_agents_m, consultations, part_bibliothecaire, "
            "pages_creees, phrase, jalons_acceptes, part_non_attribuee FROM {t}", "fait_vue_ensemble")
        elements = q("SELECT axe, element, valeur FROM {t} ORDER BY axe, rang", "fait_vue_elements")
        semaines = q("SELECT debut_semaine, conso_m, cumul_m, partielle, pages_creees, consultations FROM {t}",
                     "fait_vue_semaine")
        rendement = q("SELECT debut_semaine, jalons_acceptes, jalons_cumul, conso_attribuee_m, cout_par_jalon_m, "
                      "cout_par_jalon_cumul_m, intensite_m_par_h, croissance_tokens, croissance_jalons FROM {t}", "fait_vue_semaine")
    return {
        "Période": (str(debut), str(fin)), "Consommation cumulée (M)": total, "Sessions": n,
        "Médiane par session (M)": med_s, "Moyenne par session (M)": moy, "Semaines closes": closes,
        "Médiane par semaine close (M)": med_w, "Consommation des sous-agents (M)": sa,
        "Consultations de la base": cons, "Part du bibliothécaire dans les sous-agents": part, "Pages créées": pages,
        "Classement des sous-agents (M)": [(e, float(v)) for a, e, v in elements if a == "Sous-agents"],
        "Classement des skills (appels)": [(e, float(v)) for a, e, v in elements if a == "Skills"],
        "Semaines (conso, cumul, partielle, pages, consultations)": {str(s[0]): s[1:] for s in semaines},
        "Jalons acceptés": jalons, "Part non attribuée": non_attr,
        "Semaines (jalons, cumul jalons, attribué M, M/jalon, M/jalon cumulé, M/h active, croissance tokens, croissance jalons)":
            {str(s[0]): s[1:] for s in rendement},
        "Nombres de la phrase": re.findall(r"\d+(?:,\d+)?", phrase),
    }


def egal(a: object, b: object) -> bool:
    """Égalité, à la tolérance près pour les nombres, terme à terme pour les listes."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(egal(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(egal(x, y) for x, y in zip(a, b))
    nombre = lambda x: isinstance(x, (int, float, Decimal)) and not isinstance(x, bool)  # noqa: E731
    if nombre(a) and nombre(b):
        return abs(float(a) - float(b)) <= TOLERANCE  # type: ignore[arg-type]
    return a == b


def main(argv: list[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):  # console Windows en cp1252 : accents illisibles sinon
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Recoupement de la page Vue d'ensemble, export contre marts.")
    p.add_argument("--export", type=Path, default=RACINE / "donnees" / "export")
    p.add_argument("--mart", type=Path, default=RACINE / "donnees" / "mart")
    args = p.parse_args(argv)
    export, marts = depuis_export(args.export), depuis_marts(args.mart)
    ecarts = 0
    for nom in dict.fromkeys([*export, *marts]):
        a, b = export.get(nom, "ABSENT"), marts.get(nom, "ABSENT")
        ok = egal(a, b)
        ecarts += not ok
        print(f"\n{'ÉGAL ' if ok else 'ÉCART'}  {nom}\n   export : {a}\n   marts  : {b}")
    print(f"\nRÉSULTAT : {'aucun écart' if not ecarts else f'{ecarts} écart(s)'} sur {len(export)} indicateurs")
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
