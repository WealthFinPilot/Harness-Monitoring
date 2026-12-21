"""Recoupement du critère C2 (jalon 4) : la synthèse, la table Maintenant, les séries
hebdomadaires et les classements de la fenêtre active sont calculés deux fois.

- Côté export : à partir des CSV et d'export.json de donnees/export/, en Python pur (csv,
  datetime, fractions, statistics). Aucune requête du pipeline n'est reprise. Les lois exactes y
  sont calculées autrement qu'en SQL : la binomiale en fractions exactes (math.comb, cible
  rationnelle), la loi de Poisson par récurrence des termes (t_k = t_(k−1) × μ / k), là où dbt
  passe par lgamma. Seuls les poids sont lus au même endroit que dbt (dbt/seeds/reglage_feux.csv) :
  ce sont des réglages, pas du calcul.
- Côté marts : à partir des Parquet de donnees/mart/, ceux que lit Power BI.

Chaque indicateur est imprimé avec ses deux valeurs. Les nombres des phrases-réponses sont
extraits de la phrase du mart et comparés aux nombres calculés ici. Code de sortie 1 au moindre
écart. Tolérances : 1e−6 sur les valeurs, 1e−9 sur les probabilités.

Usage : .venv/Scripts/python outils/recoupement_synthese.py [--export DOSSIER] [--mart DOSSIER]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import duckdb

RACINE = Path(__file__).resolve().parents[1]
SEED = RACINE / "dbt" / "seeds" / "reglage_feux.csv"
TOL_VALEUR = 1e-6
TOL_PROBA = 1e-9
NOMBRE = re.compile(r"(?<![\w,])\d+(?:,\d+)?")  # « 23,8 », « 69 » ; pas le « 07 » de « P07 »


# ── Lecture ──────────────────────────────────────────────────────────────────────────────────
def lire(dossier: Path, table: str) -> list[dict]:
    """Lignes d'un CSV, en dictionnaires de chaînes (champ vide = '')."""
    with (dossier / f"{table}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def reglage() -> dict[str, Fraction]:
    """Poids et constantes du seed, en fractions exactes (« 0.75 » → 3/4)."""
    return {l["cle"]: Fraction(l["valeur"]) for l in lire(SEED.parent, SEED.stem)}


def jour(texte: str) -> date:
    return date.fromisoformat(texte)


# ── Lois exactes, par une autre méthode que le SQL ──────────────────────────────────────────
def binom_terme(k: int, n: int, p: Fraction) -> Fraction:
    return math.comb(n, k) * p**k * (1 - p) ** (n - k)


def binom_inf(x: int, n: int, p: Fraction) -> float:
    """P(X ≤ x), somme exacte en fractions."""
    if x < 0:
        return 0.0
    return float(sum((binom_terme(k, n, p) for k in range(0, min(x, n) + 1)), Fraction(0)))


def binom_sup(x: int, n: int, p: Fraction) -> float:
    """P(X ≥ x), somme exacte en fractions."""
    if x <= 0:
        return 1.0
    return float(sum((binom_terme(k, n, p) for k in range(x, n + 1)), Fraction(0)))


def poisson_sup(x: int, mu: float) -> float:
    """P(X ≥ x) = 1 − Σ_{k<x} t_k, termes par récurrence t_k = t_(k−1) × μ / k."""
    if x <= 0:
        return 1.0
    terme, somme = math.exp(-mu), 0.0
    for k in range(x):
        if k:
            terme *= mu / k
        somme += terme
    return max(0.0, 1.0 - somme)


def feu_proba(p: float, r: dict[str, Fraction]) -> str:
    if p < r["alerte_rouge"]:
        return "rouge"
    return "orange" if p < r["alerte_orange"] else "vert"


GRAVITE = {"gris": 0, "vert": 1, "orange": 2, "rouge": 3}


def fr(v: float, dec: int = 0) -> str:
    """Nombre à la française, arrondi comme printf (demi-pair sur la représentation binaire)."""
    return f"{v:.{dec}f}".replace(".", ",")


# ── Côté export ──────────────────────────────────────────────────────────────────────────────
def noms_actuels(dossier: Path) -> dict[str, str]:
    """Ancien pseudonyme → nom actuel : projets dont tous les contrats sont introuvables et dont les
    successeurs appartiennent tous à un même autre projet. Recalcul indépendant de la règle dbt."""
    contrats = lire(dossier, "contrats")
    projet_de = {c["contrat"]: c["projet"] for c in contrats}
    actuels = {}
    for p in {c["projet"] for c in contrats}:
        siens = [c for c in contrats if c["projet"] == p]
        cibles = {projet_de.get(c["successeur"]) if c["statut"] == "introuvable" else None for c in siens}
        if len(cibles) == 1 and not cibles & {None, p}:
            actuels[p] = cibles.pop()
    return actuels


def depuis_export(dossier: Path) -> dict[str, object]:
    r = reglage()
    meta = json.loads((dossier / "export.json").read_text(encoding="utf-8"))
    maintenant = jour(meta["genere_le"])
    debut_mesure = jour(meta["periode"][0])
    barrieres_depuis = jour(meta["barrieres_depuis"])
    n_fen = int(r["fenetre_semaines"])
    actuels = noms_actuels(dossier)
    close_fin = maintenant - timedelta(days=maintenant.isoweekday())
    fen_debut = close_fin - timedelta(days=7 * n_fen - 1)
    out: dict[str, object] = {
        "Maintenant": maintenant, "Dernière semaine close (fin)": close_fin,
        "Fenêtre active": (fen_debut, close_fin),
    }

    sessions = lire(dossier, "sessions")
    for s in sessions:
        s["j"] = jour(s["jour"])
        s["c"] = (float(s["cout_principal"] or 0) + float(s["cout_sous_agents"] or 0)) / 1e6
        s["csa"] = float(s["cout_sous_agents"] or 0) / 1e6
    jour_de = {s["session"]: s["j"] for s in sessions}

    # Tuile 1 : semaines closes et couvertes (lundi ≥ premier jour mesuré).
    lundi = debut_mesure - timedelta(days=debut_mesure.isoweekday() - 1)
    couvertes = []
    while lundi + timedelta(days=6) <= close_fin:
        if lundi >= debut_mesure:
            couvertes.append(lundi)
        lundi += timedelta(days=7)
    conso = {l: sum(s["c"] for s in sessions if l <= s["j"] <= l + timedelta(days=6)) for l in couvertes}

    def pareto(valeurs: dict[str, float]) -> list[tuple]:
        ordre = sorted(valeurs.items(), key=lambda kv: (-kv[1], kv[0]))
        total, cumul, lignes = sum(valeurs.values()), 0.0, []
        for rang, (e, v) in enumerate(ordre, 1):
            avant = cumul / total
            cumul += v
            lignes.append((e, v, rang, cumul / total, avant < 0.8))
        return lignes

    dans_fen = lambda j: fen_debut <= j <= close_fin  # noqa: E731
    par_projet: dict[str, float] = defaultdict(float)
    for s in sessions:
        if dans_fen(s["j"]):
            par_projet[actuels.get(s["projet"], s["projet"])] += s["c"]
    par_type: dict[str, float] = defaultdict(float)
    for a in lire(dossier, "sous_agents"):
        if a["session"] in jour_de and dans_fen(jour_de[a["session"]]):
            par_type[a["type"]] += float(a["cout"] or 0) / 1e6
    par_skill: dict[str, float] = defaultdict(float)
    for k in lire(dossier, "skills"):
        if k["session"] in jour_de and dans_fen(jour_de[k["session"]]):
            par_skill[k["skill"]] += int(k["appels"])
    out["Pareto Projets"] = pareto(par_projet)
    out["Pareto Types de sous-agents"] = pareto(par_type)
    out["Pareto Skills"] = pareto(par_skill)

    t = r["consommation_tolerance"]
    if len(couvertes) < n_fen + 1:
        out["Consommation : feu"] = "gris"
    else:
        derniere = couvertes[-1]
        med = statistics.median(conso[l] for l in couvertes[-(n_fen + 1):-1])
        c = conso[derniere]
        ratio = c / med
        out["Consommation : semaine, valeur, médiane"] = (derniere.isocalendar()[1], c, med)
        out["Consommation : feu"] = ("vert" if c <= med * (1 + float(t)) else
                                     "orange" if c <= med * (1 + 2 * float(t)) else "rouge")
        tete = out["Pareto Projets"][0]
        part = par_projet[tete[0]] / sum(par_projet.values())
        out["Consommation : nombres de la phrase"] = [
            str(derniere.isocalendar()[1]), fr(c, 1), fr(100 * ratio), str(n_fen), str(n_fen), fr(100 * part)]
        out["Consommation : chiffre clé"] = [fr(100 * ratio), fr(med, 1)]
        semaine: dict[str, float] = defaultdict(float)
        for s in sessions:
            if close_fin - timedelta(days=6) <= s["j"] <= close_fin:
                semaine[actuels.get(s["projet"], s["projet"])] += s["c"]
        out["Consommation : projet en tête de la dernière semaine close"] = (
            sorted(semaine.items(), key=lambda kv: (-kv[1], kv[0]))[0] if semaine else (None, None))

    # Tuile 2 : issue de chaque contrat évalué et non ouvert.
    passages: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for e in lire(dossier, "evaluations"):
        if e["contrat"] and e["passage"]:
            passages[e["contrat"]].append((int(e["passage"]), e["verdict"]))
    issues: Counter = Counter()
    for c in lire(dossier, "contrats"):
        if c["contrat"] not in passages or c["statut"] == "ouvert":
            continue
        rangs = dict(passages[c["contrat"]])
        premier, dernier = rangs.get(1), rangs[max(rangs)]
        if premier == "ACCEPTÉ":
            issues["premier_coup"] += 1
        elif premier is not None and dernier == "ACCEPTÉ":
            issues["apres_correction"] += 1
        elif dernier != "ACCEPTÉ" and c["statut"] in ("accepté", "refusé", "abandonné"):
            issues["tranche"] += 1
        else:
            issues["indeterminee"] += 1
    pc, ac, tr = issues["premier_coup"], issues["apres_correction"], issues["tranche"]
    n = pc + ac + tr
    p0 = r["controle_cible_premier_coup"]
    out["Contrôle : issues (premier coup, après correction, tranché, indéterminé)"] = (
        pc, ac, tr, issues["indeterminee"])
    if n == 0:
        out["Contrôle : feu, motif"] = ("gris", None)
    else:
        p_bas, p_haut = binom_inf(pc, n, p0), binom_sup(pc, n, p0)
        p_refus = binom_inf(ac, ac + tr, Fraction(1, 2)) if ac + tr else 1.0
        f1, f2 = feu_proba(min(p_bas, p_haut), r), feu_proba(p_refus, r)
        if GRAVITE[f2] > GRAVITE[f1]:
            feu, motif, proba = f2, "refus_non_corriges", p_refus
        else:
            feu, proba = f1, min(p_bas, p_haut)
            motif = None if f1 == "vert" else ("premier_coup_bas" if p_bas < p_haut else "premier_coup_haut")
        out["Contrôle : feu, motif"] = (feu, motif)
        out["Contrôle : probabilité"] = proba
        out["Contrôle : chiffre clé"] = [fr(100 * pc / n), fr(100 * float(p0)), str(tr), str(ac)]
        out["Contrôle : nombres de la phrase"] = (
            [str(n)] if feu == "vert" else
            [str(ac + tr), str(tr), str(ac)] if motif == "refus_non_corriges" else
            [fr(100 * pc / n), str(n), fr(100 * float(p0))] if motif == "premier_coup_bas" else
            [fr(100 * pc / n), str(n)])

    # Tuile 3 : demandes de confirmation depuis le début de la collecte.
    exposees = sum(1 for s in sessions if barrieres_depuis <= s["j"] <= maintenant)
    demandes = [b for b in lire(dossier, "barrieres")
                if b["decision"] == "demande" and barrieres_depuis <= jour(b["jour"]) <= maintenant]
    lam = r["barrieres_cible_pour_10_sessions"]
    mu = float(lam) / 10 * exposees
    out["Barrières : demandes, sessions, attendues"] = (len(demandes), exposees, mu)
    if exposees == 0:
        out["Barrières : feu"] = "gris"
    else:
        proba = poisson_sup(len(demandes), mu)
        feu = feu_proba(proba, r)
        out["Barrières : feu"] = feu
        out["Barrières : probabilité"] = proba
        taux = 10 * len(demandes) / exposees
        out["Barrières : chiffre clé"] = [str(len(demandes)), str(exposees), fr(mu)]
        nombres = [fr(taux, 1), "10", fr(float(lam))]
        if feu != "vert":
            _, nb = sorted(Counter(b["hook"] for b in demandes).items(), key=lambda kv: (-kv[1], kv[0]))[0]
            nombres.append(fr(100 * nb / len(demandes)))
        out["Barrières : nombres de la phrase"] = nombres

    out["Entretien : feu"] = "gris"
    out["Entretien : chiffre clé"] = [fr(100 * float(r["entretien_plafond"]))]

    # Séries hebdomadaires, de la semaine du premier jour mesuré à celle de Maintenant.
    series: dict[tuple[str, str], tuple] = {}
    lundi = debut_mesure - timedelta(days=debut_mesure.isoweekday() - 1)
    while lundi <= maintenant:
        dim = lundi + timedelta(days=6)
        a, b = max(lundi, debut_mesure), min(dim, maintenant)
        sem = f"{lundi.isocalendar()[0]}-W{lundi.isocalendar()[1]:02d}"
        part = lundi < debut_mesure or dim >= maintenant
        ss = [s for s in sessions if a <= s["j"] <= b]
        c = sum(s["c"] for s in ss)
        series[("consommation", sem)] = (c, part)
        series[("sessions", sem)] = (len(ss), part)
        series[("part_sous_agents", sem)] = (sum(s["csa"] for s in ss) / c if c > 0 else None, part)
        pp: dict[str, float] = defaultdict(float)
        for s in ss:
            pp[actuels.get(s["projet"], s["projet"])] += s["c"]
        series[("projets_80", sem)] = (sum(1 for l in pareto(pp) if l[4]) if pp else 0, part)
        if dim >= barrieres_depuis:
            ab = max(lundi, barrieres_depuis)
            ex = sum(1 for s in sessions if ab <= s["j"] <= b)
            de = sum(1 for d in demandes if ab <= jour(d["jour"]) <= b)
            series[("demandes_pour_10_sessions", sem)] = (
                10 * de / ex if ex else None, lundi < barrieres_depuis or dim >= maintenant)
        lundi += timedelta(days=7)
    out["Séries hebdomadaires"] = series
    return out


# ── Côté marts ───────────────────────────────────────────────────────────────────────────────
def depuis_marts(dossier: Path) -> dict[str, object]:
    con = duckdb.connect(":memory:")
    lit = lambda nom: f"read_parquet('{(dossier / f'{nom}.parquet').as_posix()}')"  # noqa: E731
    m = con.execute(f"SELECT maintenant, derniere_close_fin, fenetre_debut, fenetre_fin FROM {lit('dim_maintenant')}").fetchone()
    assert m is not None, "dim_maintenant vide"
    out: dict[str, object] = {"Maintenant": m[0], "Dernière semaine close (fin)": m[1], "Fenêtre active": (m[2], m[3])}
    for axe in ("Projets", "Types de sous-agents", "Skills"):
        out[f"Pareto {axe}"] = [
            (e, v, rang, pc, d) for e, v, rang, pc, d in con.execute(
                f"SELECT element, valeur, rang, part_cumulee, dans_80 FROM {lit('fait_pareto_fenetre')} "
                "WHERE axe = ? ORDER BY rang", [axe]).fetchall()]
    t = {r[0]: r for r in con.execute(
        f"SELECT tuile, feu, motif, valeur, reference, probabilite, phrase, semaine, conso_m, "
        f"premier_coup, apres_correction, tranche, indeterminee, demandes, effectif, attendues, "
        f"chiffre || ' ' || chiffre_detail, tete_semaine, tete_semaine_m "
        f"FROM {lit('fait_synthese')}").fetchall()}
    nombres = lambda phrase: NOMBRE.findall(phrase)  # noqa: E731
    c = t["consommation"]
    out["Consommation : feu"] = c[1]
    if c[1] != "gris":
        out["Consommation : semaine, valeur, médiane"] = (int(c[7][1:]), c[8], c[4])
        out["Consommation : nombres de la phrase"] = nombres(c[6])
        out["Consommation : chiffre clé"] = nombres(c[16])
        out["Consommation : projet en tête de la dernière semaine close"] = (c[17], c[18])
    k = t["controle"]
    out["Contrôle : issues (premier coup, après correction, tranché, indéterminé)"] = tuple(k[9:13])
    out["Contrôle : feu, motif"] = (k[1], k[2])
    if k[1] != "gris":
        out["Contrôle : probabilité"] = k[5]
        out["Contrôle : nombres de la phrase"] = nombres(k[6])
        out["Contrôle : chiffre clé"] = nombres(k[16])
    b = t["barrieres"]
    out["Barrières : demandes, sessions, attendues"] = (b[13], b[14], b[15])
    out["Barrières : feu"] = b[1]
    if b[1] != "gris":
        out["Barrières : probabilité"] = b[5]
        out["Barrières : nombres de la phrase"] = nombres(b[6])
        out["Barrières : chiffre clé"] = nombres(b[16])
    out["Entretien : feu"] = t["entretien"][1]
    out["Entretien : chiffre clé"] = nombres(t["entretien"][16])
    out["Séries hebdomadaires"] = {
        (serie, sem): (int(v) if v is not None and serie in ("sessions", "projets_80") else v, p)
        for serie, sem, v, p in con.execute(
            f"SELECT serie, semaine_iso, valeur, partielle FROM {lit('fait_synthese_semaine')}").fetchall()}
    return out


# ── Comparaison ──────────────────────────────────────────────────────────────────────────────
def egal(nom: str, a: object, b: object) -> bool:
    """Égalité à la tolérance près : 1e−9 pour une probabilité, 1e−6 pour une valeur."""
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= (TOL_PROBA if "probabilité" in nom else TOL_VALEUR)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(egal(nom, x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(egal(nom, a[k], b[k]) for k in a)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= TOL_VALEUR
    return a == b


def main(argv: list[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    p.add_argument("--export", type=Path, default=RACINE / "donnees" / "export")
    p.add_argument("--mart", type=Path, default=RACINE / "donnees" / "mart")
    args = p.parse_args(argv)
    print(f"Commande : python outils/recoupement_synthese.py {' '.join(argv if argv is not None else sys.argv[1:])}".rstrip())
    export, marts = depuis_export(args.export), depuis_marts(args.mart)
    noms = list(dict.fromkeys([*export, *marts]))
    ecarts = 0
    for nom in noms:
        a, b = export.get(nom, "ABSENT"), marts.get(nom, "ABSENT")
        ok = egal(nom, a, b)
        ecarts += not ok
        if nom == "Séries hebdomadaires" and isinstance(a, dict) and isinstance(b, dict):
            print(f"\n{'ÉGAL ' if ok else 'ÉCART'}  {nom} ({len(a)} points côté export, {len(b)} côté marts)")
            for cle in sorted(set(a) | set(b)):
                if not egal(nom, a.get(cle), b.get(cle)):
                    print(f"   {cle}: export {a.get(cle)} · marts {b.get(cle)}")
            continue
        print(f"\n{'ÉGAL ' if ok else 'ÉCART'}  {nom}\n   export : {a}\n   marts  : {b}")
    print(f"\nRÉSULTAT : {'aucun écart' if not ecarts else f'{ecarts} écart(s)'} sur {len(noms)} indicateurs")
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
