from pathlib import Path

import pytest

from mewgenics_api.ingest.build import build

RAW = Path(__file__).parent.parent / "data" / "raw"


@pytest.fixture(scope="session")
def database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("catalog") / "mewgenics.sqlite"
    build(RAW, path)
    return path
