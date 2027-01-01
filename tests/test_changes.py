import json
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from mewgenics_api.app import create_app
from mewgenics_api.catalog.models import ChangedRecord, DataChanges, EditedRecord
from mewgenics_api.ingest import cli
from mewgenics_api.ingest.build import build
from mewgenics_api.ingest.changes import add_entry
from mewgenics_api.ingest.validate import ValidationFailed
from mewgenics_api.ingest.values import DataError

LATER = "2027-01-04T05:17:00+00:00"


NAMESAKE = {
    "ID": "NewOne",
    "Name": "Punctured Eye",
    "Page": "Punctured Eye (new)",
    "Pools": "Mental",
}


@pytest.fixture
def refreshed(raw: Path, tmp_path: Path) -> Path:
    """A later snapshot, where Anxiety has another text."""
    later = tmp_path / "raw"
    shutil.copytree(raw, later)
    (later / "snapshot.json").write_text(json.dumps({"downloaded_at": LATER}))
    rows = disorders(later)
    next(row for row in rows if row["ID"] == "Anxiety")["Description"] = "Other."
    save(later, rows)
    return later


@pytest.fixture
def live(database: Path, tmp_path: Path) -> Path:
    copy = tmp_path / "live.sqlite"
    shutil.copy(database, copy)
    return copy


@pytest.fixture
def log(tmp_path: Path) -> Path:
    path = tmp_path / "changes.json"
    path.write_text("[]")
    return path


def disorders(raw: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = json.loads((raw / "Disorders.json").read_text())
    return rows


def save(raw: Path, rows: list[dict[str, str]]) -> None:
    (raw / "Disorders.json").write_text(json.dumps(rows))


def add_namesake(raw: Path) -> None:
    """Two records with one name are told apart in their ids, so the published one goes away."""
    save(raw, [*disorders(raw), {"Description": "New.", "StatusEffects": "", **NAMESAKE}])


def test_a_published_id_cannot_disappear_unnoticed(refreshed: Path, live: Path, log: Path) -> None:
    add_namesake(refreshed)
    before = live.read_bytes()
    with pytest.raises(ValidationFailed) as error:
        build(refreshed, live, changes_file=log, record_changes=True, allow_shrink=True)
    [problem] = error.value.problems
    assert problem.endswith("accept them with --allow-removed disorders/punctured-eye")
    assert live.read_bytes() == before
    assert log.read_text() == "[]"

    build(refreshed, live, allow_removed=["disorders/punctured-eye"])
    assert live.read_bytes() != before


def test_a_refresh_is_logged_and_served(refreshed: Path, live: Path, log: Path) -> None:
    add_namesake(refreshed)
    options: dict[str, Any] = {"changes_file": log, "record_changes": True}
    build(refreshed, live, **options, allow_removed=["disorders/punctured-eye"])
    # Building the same data again finds no differences and must not lose the entry.
    build(refreshed, live, **options)

    client = TestClient(create_app(live))
    page = client.get("/v1/changes").json()
    assert page["pagination"] == {"total": 1, "limit": 10, "offset": 0}
    [entry] = page["data"]
    assert entry == json.loads(log.read_text())[0]
    assert entry["downloaded_at"] == LATER
    assert entry["changed"] == [
        {
            "resource": "disorders",
            "id": "anxiety",
            "name": "Anxiety",
            "fields": ["description"],
        }
    ]
    assert entry["removed"] == [
        {"resource": "disorders", "id": "punctured-eye", "name": "Punctured Eye"}
    ]
    assert [record["name"] for record in entry["added"]] == ["Punctured Eye", "Punctured Eye"]
    for record in entry["added"] + entry["changed"]:
        assert client.get(f"/v1/{record['resource']}/{record['id']}").status_code == 200


def test_a_logged_removal_is_accepted_in_older_databases(
    refreshed: Path, live: Path, log: Path
) -> None:
    add_namesake(refreshed)
    older = live.with_name("older.sqlite")
    published = live.with_name("published.sqlite")
    shutil.copy(live, older)
    shutil.copy(live, published)
    removed = ["disorders/punctured-eye"]
    build(refreshed, live, changes_file=log, record_changes=True, allow_removed=removed)
    build(refreshed, older, changes_file=log)

    [entry] = json.loads(log.read_text())
    log.write_text(json.dumps([entry | {"downloaded_at": "2026-01-01T00:00:00+00:00"}]))
    with pytest.raises(ValidationFailed):
        build(refreshed, published, changes_file=log)


def test_a_snapshot_keeps_one_entry_with_all_its_changes() -> None:
    def entry(record_id: str, fields: list[str] | None = None) -> DataChanges:
        if fields is not None:
            edited = EditedRecord(resource="items", id=record_id, name=record_id, fields=fields)
            return DataChanges(downloaded_at=LATER, added=[], changed=[edited], removed=[])
        record = ChangedRecord(resource="items", id=record_id, name=record_id)
        return DataChanges(downloaded_at=LATER, added=[record], changed=[], removed=[])

    [joined] = add_entry(add_entry([], entry("b")), entry("a"))
    assert [record.id for record in joined.added] == ["a", "b"]
    assert add_entry([joined], entry("a")) == [joined]

    [merged] = add_entry(
        add_entry([], entry("a", ["description", "rarity"])), entry("a", ["rarity", "slot"])
    )
    assert merged.changed == [
        EditedRecord(resource="items", id="a", name="a", fields=["description", "rarity", "slot"])
    ]


def test_changes_are_paged_from_the_latest(raw: Path, tmp_path: Path, log: Path) -> None:
    entry: dict[str, Any] = {"added": [], "changed": [], "removed": []}
    log.write_text(json.dumps([entry | {"downloaded_at": f"2027-01-0{day}"} for day in (1, 3, 2)]))
    build(raw, tmp_path / "new.sqlite", changes_file=log)
    client = TestClient(create_app(tmp_path / "new.sqlite"))
    page = client.get("/v1/changes?limit=2&offset=1").json()
    assert [entry["downloaded_at"] for entry in page["data"]] == ["2027-01-02", "2027-01-01"]
    assert page["pagination"]["total"] == 3
    assert client.get("/v1/changes?q=slap").status_code == 422


def test_a_refresh_without_differences_has_no_entry(raw: Path, live: Path, log: Path) -> None:
    build(raw, live, changes_file=log, record_changes=True)
    assert json.loads(log.read_text()) == []


def test_changes_are_not_recorded_against_another_schema(
    refreshed: Path, live: Path, log: Path
) -> None:
    with closing(sqlite3.connect(live)) as connection, connection:
        connection.execute("UPDATE metadata SET value = '1' WHERE key = 'schema_version'")
    for database in (live, live.with_name("missing.sqlite")):
        with pytest.raises(DataError, match="Recording changes"):
            build(refreshed, database, changes_file=log, record_changes=True)


def test_command_line_accepts_a_removed_id(
    refreshed: Path, live: Path, log: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_namesake(refreshed)
    command = ["mewgenics-ingest", "--raw", str(refreshed), "build", "--database", str(live)]
    command += ["--changes", str(log), "--record-changes"]
    monkeypatch.setattr(sys, "argv", command)
    with pytest.raises(SystemExit, match="--allow-removed disorders/punctured-eye"):
        cli.main()
    monkeypatch.setattr(sys, "argv", [*command, "--allow-removed", "disorders/punctured-eye"])
    cli.main()
    assert len(json.loads(log.read_text())) == 1
