"""Decide whether a freshly built catalog is good enough to publish."""

import re
from collections.abc import Iterable, Iterator, Mapping

from mewgenics_api.catalog.models import Ref, Resource

# Around 80% of what the wiki held in December 2026.
MINIMUM_COUNTS = {
    "abilities": 950,
    "items": 875,
    "item_sets": 80,
    "classes": 14,
    "enemies": 280,
    "mutations": 300,
    "disorders": 100,
    "status_effects": 120,
}
MAXIMUM_SHRINK = 0.05
_MARKUP = re.compile(r"\[\[|\]\]|\{\{|\}\}|</?[a-z]+[\s>/]|&#?\w+;|\x00")


class ValidationFailed(RuntimeError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


def _strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for child in value.values():
            yield from _strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _strings(child)


def _references(record: Resource) -> Iterator[tuple[str, Ref]]:
    if character_class := getattr(record, "character_class", None):
        yield "classes", character_class
    for version in (record, getattr(record, "upgraded", None)):
        for effect in getattr(version, "status_effects", []):
            yield "status_effects", effect
    for item_set in getattr(record, "sets", []):
        yield "item_sets", item_set
    for item in getattr(record, "items", []):
        yield "items", item


def validate(
    catalog: Mapping[str, list[Resource]],
    previous_counts: Mapping[str, int] | None = None,
    removed_ids: Iterable[str] = (),
) -> None:
    problems = []
    if removed := " ".join(f"--allow-removed {label}" for label in removed_ids):
        problems.append(f"published ids removed, accept them with {removed}")
    ids = {name: {record.id for record in records} for name, records in catalog.items()}
    for name, minimum in MINIMUM_COUNTS.items():
        count = len(catalog.get(name, []))
        if count < minimum:
            problems.append(f"{name}: {count} records, expected at least {minimum}")
        previous = (previous_counts or {}).get(name, 0)
        if count < previous * (1 - MAXIMUM_SHRINK):
            problems.append(f"{name}: dropped from {previous} to {count} records")
        if len(ids.get(name, ())) != count:
            problems.append(f"{name}: duplicated ids")
    for name, records in catalog.items():
        for record in records:
            label = f"{name}/{record.id}"
            if not record.name.strip():
                problems.append(f"{label}: missing name")
            if any(_MARKUP.search(text) for text in _strings(record.model_dump())):
                problems.append(f"{label}: leftover markup")
            problems += [
                f"{label}: unknown {target} reference {ref.id!r}"
                for target, ref in _references(record)
                if ref.id not in ids[target]
            ]
    if problems:
        raise ValidationFailed(problems)
