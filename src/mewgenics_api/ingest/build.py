"""Build the read-only SQLite catalog from the raw snapshot."""

import json
import os
import sqlite3
from collections.abc import Collection, Iterator
from contextlib import closing
from pathlib import Path

from mewgenics_api.catalog.models import (
    RESOURCES,
    SCHEMA_VERSION,
    Ability,
    DataChanges,
    Disorder,
    Enemy,
    Item,
    ItemSet,
    Mutation,
    Quantity,
    Resource,
    StatusEffect,
)
from mewgenics_api.ingest.changes import Documents, add_entry, compare, read_changes, write_changes
from mewgenics_api.ingest.normalize import Catalog, normalize
from mewgenics_api.ingest.validate import validate
from mewgenics_api.ingest.values import DataError
from mewgenics_api.ingest.wiki import SNAPSHOT_FILE, TABLES

# `document` is the response body; the other columns and `facets` exist to filter and sort.
SCHEMA = """
CREATE TABLE metadata (
    key TEXT PRIMARY KEY CHECK (length(trim(key)) > 0),
    value TEXT NOT NULL
) WITHOUT ROWID, STRICT;
CREATE TABLE records (
    resource TEXT NOT NULL CHECK (length(trim(resource)) > 0),
    id TEXT NOT NULL CHECK (length(trim(id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    document TEXT NOT NULL CHECK (json_valid(document)),
    PRIMARY KEY (resource, id)
) WITHOUT ROWID, STRICT;
CREATE INDEX records_by_name ON records (resource, name COLLATE NOCASE, id);
CREATE TABLE facets (
    resource TEXT NOT NULL,
    key TEXT NOT NULL CHECK (length(trim(key)) > 0),
    value ANY NOT NULL CHECK (
        typeof(value) = 'integer' OR (typeof(value) = 'text' AND length(value) > 0)
    ),
    id TEXT NOT NULL,
    PRIMARY KEY (resource, key, value, id),
    FOREIGN KEY (resource, id) REFERENCES records (resource, id)
) WITHOUT ROWID, STRICT;
CREATE INDEX facets_by_record ON facets (resource, id, key);
CREATE TABLE changes (
    downloaded_at TEXT PRIMARY KEY CHECK (length(trim(downloaded_at)) > 0),
    document TEXT NOT NULL CHECK (json_valid(document))
) WITHOUT ROWID, STRICT;
CREATE UNIQUE INDEX facets_single_value ON facets (resource, id, key)
WHERE key IN (
    'mana_cost_min', 'mana_cost_max', 'health_min', 'health_max',
    'unused', 'basic_attack', 'champion', 'cursed', 'parasite', 'quest', 'side_quest'
);
"""

type Facet = tuple[str, str | int | None]


def _bounds(key: str, value: Quantity | None) -> Iterator[Facet]:
    if value:
        yield f"{key}_min", value.min
        yield f"{key}_max", value.max


def _facets(record: Resource) -> Iterator[Facet]:
    for effect in getattr(record, "status_effects", []):
        yield "status_effect", effect.id
    match record:
        case Ability():
            yield from (("kind", record.kind), ("class", record.character_class.id))
            yield from (("type", record.type), ("power_type", record.power_type))
            yield from (("unused", record.unused), ("basic_attack", record.is_basic_attack))
            yield from _bounds("mana_cost", record.mana_cost)
            yield from (("element", element) for element in record.elements)
            yield from (("tag", tag) for tag in record.tags)
            if record.upgraded:
                yield from (("status_effect", link.id) for link in record.upgraded.status_effects)
        case Item():
            yield from (("rarity", record.rarity), ("slot", record.slot))
            yield from (("cursed", record.cursed), ("parasite", record.parasite))
            yield from (("quest", record.quest), ("side_quest", record.side_quest))
            yield "unused", record.unused
            yield from (("set", item_set.id) for item_set in record.sets)
            yield from (("element", element) for element in record.elements)
        case ItemSet():
            yield from (("item", item.id) for item in record.items)
        case Enemy():
            yield "type", record.type
            yield from _bounds("health", record.health)
            yield "champion", record.champion is not None
            yield from (("location", location.id) for location in record.locations)
        case Mutation():
            yield from (("kind", record.kind), ("body_part", record.body_part))
            yield "tag", record.tag
            yield from (("stat_up", modifier.stat) for modifier in record.buffs)
            yield from (("stat_down", modifier.stat) for modifier in record.debuffs)
        case Disorder():
            yield from (("pool", pool) for pool in record.pools)
        case StatusEffect():
            yield from (("type", record.type), ("unused", record.unused))


def write_database(
    catalog: Catalog, metadata: dict[str, str], changes: list[DataChanges], path: Path
) -> None:
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        connection.executemany("INSERT INTO metadata VALUES (?, ?)", sorted(metadata.items()))
        connection.executemany(
            "INSERT INTO changes VALUES (?, ?)",
            [(entry.downloaded_at, entry.model_dump_json()) for entry in changes],
        )
        for resource, records in sorted(catalog.items()):
            connection.executemany(
                "INSERT INTO records VALUES (?, ?, ?, ?)",
                [
                    (resource, record.id, record.name, record.model_dump_json())
                    for record in records
                ],
            )
            facets = {
                (resource, key, int(value) if isinstance(value, bool) else value, record.id)
                for record in records
                for key, value in _facets(record)
                if value is not None
            }
            connection.executemany(
                "INSERT INTO facets VALUES (?, ?, ?, ?)", sorted(facets, key=lambda row: str(row))
            )
        connection.commit()
        connection.execute("ANALYZE")
        connection.commit()
        connection.execute("VACUUM")


def record_counts(path: Path) -> dict[str, int]:
    with closing(sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True)) as connection:
        return dict(connection.execute("SELECT resource, count(*) FROM records GROUP BY resource"))


def _previous(path: Path) -> tuple[dict[str, str], Documents]:
    """Metadata of an earlier build, and its documents by resource and id."""
    documents: Documents = {}
    with closing(sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True)) as connection:
        metadata = dict(connection.execute("SELECT key, value FROM metadata"))
        for resource, record_id, document in connection.execute(
            "SELECT resource, id, document FROM records"
        ):
            documents.setdefault(resource, {})[record_id] = json.loads(document)
    return metadata, documents


def build(
    raw_directory: Path,
    database: Path,
    *,
    changes_file: Path | None = None,
    record_changes: bool = False,
    allow_shrink: bool = False,
    allow_removed: Collection[str] = (),
) -> dict[str, int]:
    """Replace `database` only if the new catalog passes validation.

    `changes_file` is the log of earlier refreshes. With `record_changes`, the differences with the
    database that is replaced are added to it.
    """
    tables = {
        table: json.loads((raw_directory / f"{table}.json").read_text(encoding="utf-8"))
        for table in TABLES
    }
    snapshot = json.loads((raw_directory / SNAPSHOT_FILE).read_text(encoding="utf-8"))
    catalog = normalize(tables)
    built, previous = _previous(database) if database.exists() else ({}, {})
    counts = {resource: len(documents) for resource, documents in previous.items()}
    difference = compare(previous, catalog, snapshot["downloaded_at"])
    changes = read_changes(changes_file) if changes_file else []
    # The log has the ids whose removal was accepted after the previous build.
    accepted = {
        f"{record.resource}/{record.id}"
        for entry in changes
        if entry.downloaded_at >= built.get("downloaded_at", "")
        for record in entry.removed
    }.union(allow_removed)
    validate(
        catalog,
        None if allow_shrink else counts,
        [
            label
            for record in difference.removed
            if (label := f"{record.resource}/{record.id}") not in accepted
        ],
    )
    if record_changes:
        if built.get("schema_version") != str(SCHEMA_VERSION):
            raise DataError("Recording changes needs a database built by this version of the code")
        changes = add_entry(changes, difference)
    metadata = {
        "schema_version": str(SCHEMA_VERSION),
        "downloaded_at": snapshot["downloaded_at"],
        "source": "https://mewgenics.wiki.gg/",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        # The website has no Python to ask, and it lists the fields of each resource.
        "json_schemas": json.dumps(
            {
                resource: model.model_json_schema(mode="serialization")
                for resource, model in RESOURCES.items()
            }
        ),
    }
    database.parent.mkdir(parents=True, exist_ok=True)
    temporary = database.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    write_database(catalog, metadata, changes, temporary)
    if record_changes and changes_file:
        write_changes(changes_file, changes)
    os.replace(temporary, database)
    return record_counts(database)
