"""Le contrôle de l'ancienne unité voit chaque sorte de trace, dans chaque partie du champ, et
échoue plutôt que de ne rien lire."""
from __future__ import annotations

from pathlib import Path

import pytest

from outils.controle_ancienne_unite import CHAMP, main, traces

PLANTEES = [
    ("colonne en M", "select sum(cout_total_m) as x"),
    ("colonne en M", "tete_semaine_m double"),
    ("unité écrite", "-- coût en millions d'équivalents tokens"),
    ("unité M", 'title = "Coût cumulé (M)"'),
    ("unité M", "consommation : 12 M cette semaine"),
    ("unité M", 'formatString: 0.0 "M"'),
    ("unité M", 'valeur & " M" )'),
    ("cible 10 pour 10 sessions", "attendu : 10 pour 10 sessions"),
    ("cible 10 pour 10 sessions", "barrieres_cible_pour_10_sessions,10"),
    ("cible 15 %", "vert jusqu'à médiane + 15 %"),
    ("cible 15 %", "tolerance,0.15"),
    ("loi de Poisson", "test de Poisson"),
]
SAINES = ["20 premiers passages", "95 % ou 115 %", "version 0.152", "Power Query (langage M)", "format M/d/yyyy",
          "semaine_iso", "usd_total", "10 sur 20 ; 5 jalons pour 10 $"]


def poser(racine: Path, entree: str, texte: str) -> None:
    chemin = racine / entree
    if not entree.endswith(".md"):
        chemin = chemin / "essai.txt"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte + "\n", encoding="utf-8")


@pytest.fixture
def racine(tmp_path: Path) -> Path:
    for entree in CHAMP:
        poser(tmp_path, entree, "\n".join(SAINES))
    return tmp_path


def test_arbre_sain(racine):
    assert traces(racine)[1] == []
    assert main(["--racine", str(racine)]) == 0


@pytest.mark.parametrize("nom, texte", PLANTEES)
def test_trace_plantee_vue(racine, nom, texte):
    poser(racine, "powerbi", texte)
    trouvees = traces(racine)[1]
    assert trouvees and all(f" : {nom} : " in t for t in trouvees), trouvees
    assert main(["--racine", str(racine)]) == 1


@pytest.mark.parametrize("entree", CHAMP)
def test_chaque_partie_du_champ_est_lue(racine, entree):
    poser(racine, entree, "consommation : 12 M")
    assert main(["--racine", str(racine)]) == 1


def test_contexte_et_compilation_hors_champ(racine):
    (racine / "Contexte.md").write_text("12 M\n", encoding="utf-8")
    poser(racine, "dbt/target", "12 M")
    assert main(["--racine", str(racine)]) == 0


def test_rien_a_lire_est_un_echec(tmp_path):
    for entree in CHAMP:
        if not entree.endswith(".md"):
            (tmp_path / entree).mkdir()
    assert main(["--racine", str(tmp_path)]) == 1
