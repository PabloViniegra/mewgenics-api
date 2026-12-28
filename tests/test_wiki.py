import json
from pathlib import Path

import httpx
import pytest

from mewgenics_api.ingest import wiki


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("time.sleep", lambda _: None)


def client(*responses: httpx.Response) -> httpx.Client:
    remaining = iter(responses)
    return httpx.Client(transport=httpx.MockTransport(lambda _: next(remaining)))


def rows(count: int) -> httpx.Response:
    row = {"title": {"Name": "Mage", "UnlockMethod": None}}
    return httpx.Response(200, json={"cargoquery": [row] * count})


def test_fetch_table_reads_every_page_and_retries() -> None:
    result = wiki.fetch_table(client(rows(500), httpx.Response(503), rows(3)), "Classes")
    assert len(result) == 503
    assert result[0] == {"Name": "Mage", "UnlockMethod": ""}


def test_fetch_table_fails_when_the_wiki_stays_down() -> None:
    with pytest.raises(wiki.WikiError):
        wiki.fetch_table(client(*[httpx.Response(503)] * wiki.MAX_ATTEMPTS), "Classes")


def test_fetch_table_reports_query_errors() -> None:
    with pytest.raises(wiki.WikiError, match="no such table"):
        wiki.fetch_table(client(httpx.Response(200, json={"error": "no such table"})), "Classes")


def test_failed_download_keeps_the_previous_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "Classes.json").write_text(json.dumps(["old"]))

    def fetch(_: httpx.Client, table: str) -> list[wiki.Row]:
        if table == "Keywords":
            raise wiki.WikiError("down")
        return []

    monkeypatch.setattr(wiki, "fetch_table", fetch)
    with pytest.raises(wiki.WikiError):
        wiki.download(tmp_path)
    assert [file.name for file in tmp_path.iterdir()] == ["Classes.json"]
    assert json.loads((tmp_path / "Classes.json").read_text()) == ["old"]
