"""Le contrôle avant publication lit les commits non poussés, pas seulement l'état final.

Noms fictifs ; chemins et horodatages assemblés par morceaux, pour que ce fichier suivi passe
lui-même le contrôle. Les motifs sont lus dans controle_publication.sh, leur seule source."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

OUTILS = Path(__file__).resolve().parents[1] / "outils"
sys.path.insert(0, str(OUTILS))
from controle_historique import analyser, lire_motifs  # noqa: E402

SCRIPT = (OUTILS / "controle_publication.sh").read_text(encoding="utf-8")
MOTIFS = lire_motifs([re.search(rf"^{v}='([^']*)'", SCRIPT, re.M)[1]
                      for v in ("CHEMIN", "HEURE", "CONTRAT", "INTERDITS")])
NOMS = ["", "atlas"]
CHEMIN = "C:/" + "Users" + "/quelquun/x"
HEURE = "2026-11-28" + "T10:00"
CONTRAT = "2026-11-01" + "-mon-jalon.md"


def git(depot: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                    "-c", "core.hooksPath=aucun", *args], cwd=depot, check=True, capture_output=True)


def valider(depot: Path, message: str = "modification") -> None:
    git(depot, "add", "-A", "-f")
    git(depot, "commit", "-q", "--allow-empty", "-m", message)


def ecrire(depot: Path, chemin: str, texte: str) -> None:
    (depot / chemin).parent.mkdir(parents=True, exist_ok=True)
    (depot / chemin).write_text(texte, encoding="utf-8")


@pytest.fixture
def depot(tmp_path: Path) -> Path:
    """Dépôt dont le premier commit est déjà en ligne."""
    subprocess.run(["git", "init", "-q", "--bare", str(tmp_path / "origin.git")], check=True)
    d = tmp_path / "depot"
    subprocess.run(["git", "init", "-q", "-b", "main", str(d)], check=True)
    git(d, "remote", "add", "origin", str(tmp_path / "origin.git"))
    ecrire(d, "note.md", "rien\n")
    valider(d)
    git(d, "push", "-q", "origin", "main")
    return d


def natures(depot: Path) -> set[tuple[str, str]]:
    return set(analyser(depot, NOMS, MOTIFS, ("atlas-post",))[2])


@pytest.mark.parametrize("chemin, texte, nature", [
    ("note.md", "le projet Atlas avance\n", "nom réel n° 2"),
    ("note.md", CHEMIN + "\n", "chemin de poste"),
    ("donnees/export/a.csv", "jour\n" + HEURE + "\n", "horodatage plus fin que le jour"),
    ("dbt/seeds/a.csv", "contrat\n" + CONTRAT + "\n", "nom de fichier de contrat"),
    ("jalons/contrat.md", "x\n", "fichier interdit"),
])
def test_fuite_corrigee_ensuite_reste_trouvee(depot: Path, chemin: str, texte: str, nature: str) -> None:
    ecrire(depot, chemin, texte)
    valider(depot)
    ecrire(depot, chemin, "rien\n")
    if chemin.startswith("jalons/"):
        (depot / chemin).unlink()
    valider(depot)
    assert natures(depot) == {(nature, chemin)}


def test_nom_dans_un_parquet_remplace(depot: Path) -> None:
    f = depot / "donnees" / "mart" / "a.parquet"
    f.parent.mkdir(parents=True)
    with duckdb.connect(":memory:") as con:
        con.execute(f"COPY (SELECT 'Atlas' AS projet, '{HEURE}' AS jour) TO '{f.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
        valider(depot)
        con.execute(f"COPY (SELECT 'P01' AS projet) TO '{f.as_posix()}' (FORMAT parquet)")
        valider(depot)
    assert natures(depot) == {("nom réel n° 2", "donnees/mart/a.parquet"),
                              ("horodatage plus fin que le jour", "donnees/mart/a.parquet")}


def test_message_de_commit(depot: Path) -> None:
    valider(depot, "Atlas : suite")
    assert natures(depot) == {("nom réel n° 2", "message du commit")}


def test_branche_fusionnee(depot: Path) -> None:
    git(depot, "checkout", "-q", "-b", "essai")
    ecrire(depot, "autre.md", "atlas\n")
    valider(depot)
    ecrire(depot, "autre.md", "rien\n")
    valider(depot)
    git(depot, "checkout", "-q", "main")
    git(depot, "merge", "-q", "--no-ff", "-m", "fusion", "essai")
    assert natures(depot) == {("nom réel n° 2", "autre.md")}


def test_terme_public_et_historique_propre(depot: Path) -> None:
    ecrire(depot, "note.md", "le skill atlas-post\n" + "à " + HEURE + " hors données\n")
    valider(depot)
    commits, lus, trouvailles = analyser(depot, NOMS, MOTIFS, ("atlas-post",))
    assert (commits, lus, trouvailles) == (1, 1, {})


def test_commit_deja_pousse_ignore(depot: Path) -> None:
    ecrire(depot, "note.md", "atlas\n")
    valider(depot)
    git(depot, "push", "-q", "origin", "main")
    assert analyser(depot, NOMS, MOTIFS) == (0, 0, {})


def test_sans_branche_distante_tout_est_lu(depot: Path) -> None:
    git(depot, "update-ref", "-d", "refs/remotes/origin/main")
    assert analyser(depot, NOMS, MOTIFS)[0] == 1
