from pathlib import Path
from zipfile import ZipFile

import pytest

from mewgenics_api.ingest.build import build

# The wiki of 2026-12-28. The weekly refresh changes `data/raw`, and with it any value a test names.
SNAPSHOT = Path(__file__).parent / "data" / "snapshot.zip"


@pytest.fixture(scope="session")
def raw(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("raw")
    with ZipFile(SNAPSHOT) as snapshot:
        snapshot.extractall(path)
    return path


@pytest.fixture(scope="session")
def database(raw: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("catalog") / "mewgenics.sqlite"
    build(raw, path)
    return path
