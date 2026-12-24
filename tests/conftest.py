"""Une seule exécution du pipeline sur le jeu des cas connus, partagée par les tests qui le lisent."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.commun import CAS, lancer


@pytest.fixture(scope="session")
def marts_cas(tmp_path_factory) -> Path:
    return lancer(CAS, tmp_path_factory.mktemp("cas"))
