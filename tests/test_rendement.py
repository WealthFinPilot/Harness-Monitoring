"""Critère C1 du jalon 6 : le graphique de rendement de la Vue d'ensemble est juste sur cas connus.

Deux passages du pipeline sur la v2 synthétique (Maintenant = 2026-11-21, semaine S47 en cours) :
- `base` : telle quelle. P04 a un contrat « introuvable » et un contrat « autre » : il n'est pas
  renommé, n'a aucun jalon accepté, et sa session du 2026-11-13 (0,38 M, S46) est non attribuée ;
- `renomme` : contrat P04-C02 retiré. Tous les contrats de P04 sont alors « introuvable », avec
  un successeur dans P05 : P04 est l'ancien nom de P05, qui a un jalon accepté, et sa session
  devient attribuée.
Les valeurs attendues sont écrites en dur, calculées à la main depuis donnees/synthetique/v2.

Jalons acceptés (semaine de `clos`) : harness-C01 (10-24) et P01-C02 (10-25) en S43, P01-C01
(11-05) en S45, P02-C01 (11-10) en S46, P05-C01, harness-C02 (11-17) et P03-C01 (11-21) en S47 ;
7 sur 9 contrats, l'« introuvable » et l'« autre » ne comptent pas."""
from __future__ import annotations

import csv
import shutil
from pathlib import Path

import duckdb
import pytest

from outils.recoupement_vue_ensemble import main as recouper
from tests.test_vue_ensemble import V2, lancer, ligne

SEMAINES = ["2026-W42", "2026-W43", "2026-W44", "2026-W45", "2026-W46", "2026-W47"]


def rendement(mart: Path) -> dict[str, dict]:
    with duckdb.connect(":memory:") as con:
        curseur = con.execute("SELECT * FROM read_parquet(?) ORDER BY debut_semaine",
                              [(mart / "fait_vue_semaine.parquet").as_posix()])
        noms = [d[0] for d in curseur.description]
        return {r[0]: dict(zip(noms, r)) for r in curseur.fetchall()}


def colonne(mart: Path, nom: str) -> list:
    return [v[nom] for v in rendement(mart).values()]


@pytest.fixture(scope="module")
def base(tmp_path_factory) -> Path:
    return lancer(V2, tmp_path_factory.mktemp("base"))


@pytest.fixture(scope="module")
def renomme(tmp_path_factory) -> tuple[Path, Path]:
    dossier = tmp_path_factory.mktemp("renomme")
    export = dossier / "export"
    shutil.copytree(V2, export)
    fichier = export / "contrats.csv"
    with fichier.open(encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        colonnes, lignes = list(lecteur.fieldnames or []), [l for l in lecteur if l["contrat"] != "P04-C02"]
    with fichier.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colonnes, lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)
    texte = (export / "export.json").read_text(encoding="utf-8").replace('"contrats": 9', '"contrats": 8')
    (export / "export.json").write_text(texte, encoding="utf-8")
    return export, lancer(export, dossier)


def test_jalons_a_la_semaine_de_clos_statut_accepte_seul(base):
    assert list(rendement(base)) == SEMAINES
    assert colonne(base, "jalons_acceptes") == [0, 2, 0, 1, 1, 3]
    assert colonne(base, "jalons_cumul") == [0, 2, 2, 3, 4, 7]
    assert ligne(base)["jalons_acceptes"] == 7


def test_projet_sans_jalon_non_attribue(base):
    """S46 : 3,6 M consommés, dont 0,38 M de P04 hors attribution ; part de la période : 0,38 / 36,60186825."""
    assert colonne(base, "conso_m")[4] == pytest.approx(3.6, abs=1e-9)
    assert colonne(base, "conso_attribuee_m")[4] == pytest.approx(3.22, abs=1e-9)
    v = ligne(base)
    assert v["conso_non_attribuee_m"] == pytest.approx(0.38, abs=1e-9)
    assert v["part_non_attribuee"] == pytest.approx(0.38 / 36.60186825, abs=1e-9)


def test_projet_renomme_regroupe_sous_son_nom_actuel(renomme):
    """P04 → P05 : sa session est attribuée, plus rien n'est hors attribution."""
    mart = renomme[1]
    assert colonne(mart, "conso_attribuee_m")[4] == pytest.approx(3.6, abs=1e-9)
    assert colonne(mart, "cout_par_jalon_m")[4] == pytest.approx(3.6, abs=1e-9)
    assert ligne(mart)["part_non_attribuee"] == pytest.approx(0, abs=1e-12)
    assert colonne(mart, "jalons_cumul")[-1] == 7


def test_cout_par_jalon_absent_sans_jalon(base):
    """Hebdomadaire : NULL en S42 et S44 (aucun jalon). Cumulé : NULL en S42 (aucun jalon encore) ;
    S43 = (5,2056056 + 9,88101265) / 2 ; S46 = 26,41186825 / 4."""
    hebdo, cumule = colonne(base, "cout_par_jalon_m"), colonne(base, "cout_par_jalon_cumul_m")
    assert hebdo[0] is None and hebdo[2] is None
    assert hebdo[1] == pytest.approx(9.88101265 / 2, abs=1e-9)
    assert hebdo[3] == pytest.approx(6.95525, abs=1e-9)
    assert cumule[0] is None
    assert cumule[1] == pytest.approx(15.08661825 / 2, abs=1e-9)
    assert cumule[2] == pytest.approx(16.23661825 / 2, abs=1e-9)
    assert cumule[4] == pytest.approx(26.41186825 / 4, abs=1e-9)


def test_semaine_de_maintenant_hors_des_ratios(base):
    """S47 a 3 jalons et 2,27 h actives, mais elle est en cours : aucun ratio. Son libellé le dit."""
    derniere = list(rendement(base).values())[-1]
    assert (derniere["en_cours"], derniere["semaine_affichee"]) == (True, "S47 en cours")
    assert derniere["jalons_acceptes"] == 3 and derniere["heures_actives"] > 0
    assert (derniere["cout_par_jalon_m"], derniere["cout_par_jalon_cumul_m"], derniere["intensite_m_par_h"]) \
        == (None, None, None)
    assert [v["en_cours"] for v in rendement(base).values()] == [False] * 5 + [True]


def test_session_sans_actif_min_hors_de_l_intensite(base):
    """S45 : 6,95525 M, mais la session harness du 11-08 (0,445 M) n'a pas d'actif_min : seule la
    session P01 du 11-05 compte, 6,51025 M en 93 min."""
    assert colonne(base, "intensite_m_par_h")[3] == pytest.approx(6.51025 / (93 / 60), abs=1e-9)
    assert colonne(base, "intensite_m_par_h")[0] == pytest.approx(5.2056056 / (63 / 60), abs=1e-9)


def test_croissance_par_palier(base):
    """Semaine typique (médiane des semaines closes S43 à S46) : (3,6 + 6,95525) / 2 = 5,277625 M et
    1 jalon. S43 : base S42 de 5,2056056 M, sous la semaine typique → absente. S44 : 16,23661825 /
    15,08661825 - 1 et 2 / 2 - 1 = 0 (un vrai zéro : aucun jalon de plus). S45 : 23,19186825 /
    16,23661825 - 1 et 3 / 2 - 1. S47 en cours : absente."""
    tokens, jalons = colonne(base, "croissance_tokens"), colonne(base, "croissance_jalons")
    assert tokens[:2] == [None, None] and jalons[:2] == [None, None]
    assert tokens[2] == pytest.approx(16.23661825 / 15.08661825 - 1, abs=1e-9)
    assert jalons[2] == 0
    assert tokens[3] == pytest.approx(23.19186825 / 16.23661825 - 1, abs=1e-9)
    assert jalons[3] == pytest.approx(0.5, abs=1e-9)
    assert jalons[4] == pytest.approx(4 / 3 - 1, abs=1e-9)
    assert (tokens[-1], jalons[-1]) == (None, None)


def test_derniers_cumuls_egaux_aux_totaux(base):
    v, derniere = ligne(base), list(rendement(base).values())[-1]
    assert derniere["cumul_m"] == pytest.approx(v["conso_cumulee_m"], abs=1e-9)
    assert derniere["cumul_attribue_m"] == pytest.approx(v["conso_cumulee_m"] - v["conso_non_attribuee_m"], abs=1e-9)
    assert derniere["jalons_cumul"] == v["jalons_acceptes"]


def test_recoupement_sans_ecart(base, renomme):
    assert recouper(["--export", str(V2), "--mart", str(base)]) == 0
    assert recouper(["--export", str(renomme[0]), "--mart", str(renomme[1])]) == 0


def test_recoupement_detecte_un_ratio_fausse(base, tmp_path):
    """Intensité faussée de 0,01 dans une copie du mart : le recoupement sort en code 1."""
    copie = tmp_path / "mart"
    shutil.copytree(base, copie)
    source, cible = (base / "fait_vue_semaine.parquet").as_posix(), (copie / "fait_vue_semaine.parquet").as_posix()
    with duckdb.connect(":memory:") as con:
        con.execute(f"COPY (SELECT * REPLACE (intensite_m_par_h + 0.01 AS intensite_m_par_h) "
                    f"FROM read_parquet('{source}')) TO '{cible}' (FORMAT parquet)")
    assert recouper(["--export", str(V2), "--mart", str(copie)]) == 1
