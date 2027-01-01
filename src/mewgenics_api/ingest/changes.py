"""Log of what each refresh of the wiki changed in the records."""

import os
from collections.abc import Mapping
from pathlib import Path

from pydantic import TypeAdapter

from mewgenics_api.catalog.models import ChangedRecord, DataChanges, EditedRecord
from mewgenics_api.ingest.normalize import Catalog

# Parsed documents by resource and id.
type Documents = dict[str, dict[str, dict[str, object]]]

_LOG = TypeAdapter(list[DataChanges])


def compare(previous: Documents, catalog: Catalog, downloaded_at: str) -> DataChanges:
    added: list[ChangedRecord] = []
    changed: list[EditedRecord] = []
    removed: list[ChangedRecord] = []
    for name, records in sorted(catalog.items()):
        resource = name.replace("_", "-")
        old = previous.get(name, {})
        new = {record.id: record for record in records}
        for record_id, record in sorted(new.items()):
            if record_id not in old:
                added.append(ChangedRecord(resource=resource, id=record_id, name=record.name))
            elif fields := _different(old[record_id], record.model_dump(mode="json")):
                changed.append(
                    EditedRecord(resource=resource, id=record_id, name=record.name, fields=fields)
                )
        removed += [
            ChangedRecord(resource=resource, id=record_id, name=str(old[record_id]["name"]))
            for record_id in sorted(old.keys() - new.keys())
        ]
    return DataChanges(downloaded_at=downloaded_at, added=added, changed=changed, removed=removed)


def _different(old: Mapping[str, object], new: Mapping[str, object]) -> list[str]:
    return [field for field in new if field not in old or old[field] != new[field]]


def read_changes(path: Path) -> list[DataChanges]:
    return _LOG.validate_json(path.read_bytes())


def add_entry(changes: list[DataChanges], entry: DataChanges) -> list[DataChanges]:
    """The log with a new entry first, unless nothing changed.

    New code can change the records of a snapshot that has an entry, which then keeps both changes.
    """
    if not (entry.added or entry.changed or entry.removed):
        return changes
    others = []
    for old in changes:
        if old.downloaded_at == entry.downloaded_at:
            entry = DataChanges(
                downloaded_at=entry.downloaded_at,
                added=_join(old.added, entry.added),
                changed=_join_edited(old.changed, entry.changed),
                removed=_join(old.removed, entry.removed),
            )
        else:
            others.append(old)
    return [entry, *others]


def _join(old: list[ChangedRecord], new: list[ChangedRecord]) -> list[ChangedRecord]:
    records = {(record.resource, record.id): record for record in [*old, *new]}
    return [records[key] for key in sorted(records)]


def _join_edited(old: list[EditedRecord], new: list[EditedRecord]) -> list[EditedRecord]:
    records = {(record.resource, record.id): record for record in old}
    for record in new:
        key = (record.resource, record.id)
        if previous := records.get(key):
            fields = list(dict.fromkeys([*previous.fields, *record.fields]))
            record = record.model_copy(update={"fields": fields})
        records[key] = record
    return [records[key] for key in sorted(records)]


def write_changes(path: Path, changes: list[DataChanges]) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(_LOG.dump_json(changes, indent=1) + b"\n")
    os.replace(temporary, path)
