"""Read-only access to the catalog database."""

import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from queue import Empty, Full, LifoQueue

from mewgenics_api.catalog.filters import Filters, fold
from mewgenics_api.catalog.models import SCHEMA_VERSION

# Filters that hold the id of another resource. An id that exists but matches nothing is valid.
REFERENCES = {
    "class": "classes",
    "item": "items",
    "set": "item_sets",
    "status_effect": "status_effects",
}
EVERYWHERE = "all"
POOL_SIZE = 16

type Condition = tuple[str, list[str | int]]


class UnknownValue(Exception):
    def __init__(self, field: str, value: str, allowed: set[str]) -> None:
        super().__init__(f"Unknown value '{value}'")
        self.field = field
        self.allowed = [] if field in REFERENCES else sorted(allowed)


class CatalogStore:
    def __init__(self, database: Path) -> None:
        if not database.is_file():
            raise FileNotFoundError(
                f"{database} does not exist. Create it with: uv run mewgenics-ingest build"
            )
        # The file never changes while it is being served, so SQLite can skip locking.
        self._uri = f"{database.absolute().as_uri()}?mode=ro&immutable=1"
        self._pool: LifoQueue[sqlite3.Connection] = LifoQueue(maxsize=POOL_SIZE)
        with closing(self._open()) as connection:
            self.metadata: dict[str, str] = dict(
                connection.execute("SELECT key, value FROM metadata")
            )
            if self.metadata["schema_version"] != str(SCHEMA_VERSION):
                raise RuntimeError(f"{database} has another schema version. Build it again.")
            self.counts: dict[str, int] = dict(
                connection.execute("SELECT resource, count(*) FROM records GROUP BY resource")
            )
            # Searchable name of each record, by resource and id.
            self._names: defaultdict[str, dict[str, str]] = defaultdict(dict)
            for resource, record_id, name in connection.execute(
                "SELECT resource, id, name FROM records"
            ):
                self._names[resource][record_id] = fold(name)
            self._known: defaultdict[tuple[str, str], set[str]] = defaultdict(set)
            for resource, key, value in connection.execute(
                "SELECT DISTINCT resource, key, value FROM facets WHERE typeof(value) = 'text'"
            ):
                self._known[resource, key].add(value)
            for resource in self.counts:
                for key, target in REFERENCES.items():
                    self._known[resource, key] = set(self._names[target])

    def _open(self) -> sqlite3.Connection:
        # Pooled connections are borrowed by one thread at a time across worker threads.
        return sqlite3.connect(self._uri, uri=True, check_same_thread=False)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        try:
            connection = self._pool.get_nowait()
        except Empty:
            connection = self._open()
        try:
            yield connection
        except Exception:
            connection.close()
            raise
        try:
            self._pool.put_nowait(connection)
        except Full:
            connection.close()

    def close(self) -> None:
        while True:
            try:
                self._pool.get_nowait().close()
            except Empty:
                return

    def get(self, resource: str, record_id: str) -> str | None:
        """Return the JSON document of a record."""
        with self._connection() as connection:
            row = connection.execute(
                "SELECT document FROM records WHERE resource = ? AND id = ?", (resource, record_id)
            ).fetchone()
        return row[0] if row else None

    def changes(self, limit: int, offset: int) -> tuple[list[str], int]:
        """Return the JSON documents of the latest refreshes that changed data, and their total."""
        with self._connection() as connection:
            total: int = connection.execute("SELECT count(*) FROM changes").fetchone()[0]
            rows = connection.execute(
                "SELECT document FROM changes ORDER BY downloaded_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [document for (document,) in rows], total

    def search(self, resource: str, filters: Filters) -> tuple[list[str], int]:
        """Return one page of JSON documents and the total number of matches."""
        facet_conditions = list(self._facet_conditions(resource, filters))
        conditions: list[Condition] = [("resource = ?", [resource])]
        if filters.q:
            text = fold(filters.q)
            found = [record for record, name in self._names[resource].items() if text in name]
            if not found:
                return [], 0
            conditions.append(("id IN (SELECT value FROM json_each(?))", [json.dumps(found)]))
        conditions.extend(facet_conditions)
        where = " AND ".join(sql for sql, _ in conditions)
        parameters = [value for _, values in conditions for value in values]

        descending = filters.sort.startswith("-")
        direction = "DESC" if descending else "ASC"
        field = filters.sort.removeprefix("-")
        order = f"name COLLATE NOCASE {direction}, id"
        order_parameters: list[str | int] = []
        if field != "name":
            order = f"""(SELECT value FROM facets WHERE resource = records.resource
                AND id = records.id AND key = ?) {direction} NULLS LAST, name COLLATE NOCASE, id"""
            order_parameters.append(f"{field}_max" if descending else f"{field}_min")

        with self._connection() as connection:
            total: int = connection.execute(
                f"SELECT count(*) FROM records WHERE {where}", parameters
            ).fetchone()[0]
            if total == 0 or filters.offset >= total:
                return [], total
            rows = connection.execute(
                f"SELECT document FROM records WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?",
                [*parameters, *order_parameters, filters.limit, filters.offset],
            ).fetchall()
        return [document for (document,) in rows], total

    def _facet_conditions(self, resource: str, filters: Filters) -> Iterator[Condition]:
        facets = filters.model_dump(by_alias=True, exclude=set(Filters.model_fields))
        for key, value in facets.items():
            if value is None or value == []:
                continue
            facet, values = key, [value]
            test = "= ?"
            if isinstance(value, list):
                known = self._known[resource, key]
                for item in value:
                    if item not in known:
                        raise UnknownValue(key, item, known)
                values = [*value, EVERYWHERE] if key == "location" else value
                test = f"IN ({', '.join('?' * len(values))})"
            # A range such as "2-5" matches when any part of it is within the bounds.
            elif key.endswith("_min"):
                facet, test = f"{key.removesuffix('_min')}_max", ">= ?"
            elif key.endswith("_max"):
                facet, test = f"{key.removesuffix('_max')}_min", "<= ?"
            yield (
                f"id IN (SELECT id FROM facets WHERE resource = ? AND key = ? AND value {test})",
                [resource, facet, *values],
            )
