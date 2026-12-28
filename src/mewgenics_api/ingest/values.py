"""Parse individual wiki values."""

import re
import unicodedata
from collections.abc import Sequence

from mewgenics_api.catalog.models import Quantity, StatModifier
from mewgenics_api.ingest.markup import plain_text

_NUMBER = re.compile(r"([+-]?\d+)%?")
_RANGE = re.compile(r"(\d+)\s*[-–/]\s*(\d+)")
_MODIFIER = re.compile(r"([+-]\d+) ([A-Z][A-Za-z ]*)")


class DataError(ValueError):
    """The wiki data does not have the expected shape."""


def slug(text: str) -> str:
    if text == "*":
        return "asterisk"
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    ascii_text = re.sub(r"['’]", "", ascii_text.lower()).replace("+", " plus ")
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")


def optional_text(markup: str) -> str | None:
    text = plain_text(markup)
    return None if text in ("", "-", "?", "???") else text


def optional_slug(markup: str) -> str | None:
    text = optional_text(markup)
    return slug(text) if text else None


def split_list(markup: str) -> list[str]:
    return [part.strip() for part in plain_text(markup).split(",") if part.strip()]


def slugs(markup: str) -> list[str]:
    return [slug(part) for part in split_list(markup)]


def flag(value: str) -> bool:
    if value not in ("", "0", "1"):
        raise DataError(f"unexpected boolean {value!r}")
    return value == "1"


def quantity(markup: str) -> Quantity | None:
    text = plain_text(markup, icons_as_text=False)
    if not text:
        return None
    if number := _NUMBER.fullmatch(text):
        value = int(number[1])
        return Quantity(text=text, min=value, max=value)
    if bounds := _RANGE.fullmatch(text):
        low, high = sorted((int(bounds[1]), int(bounds[2])))
        return Quantity(text=text, min=low, max=high)
    return Quantity(text=text)


def stat_modifiers(markup: str) -> list[StatModifier]:
    modifiers = []
    for part in re.split(r"[,\n]", plain_text(markup)):
        part = part.strip()
        if part in ("", "None"):
            continue
        match = _MODIFIER.fullmatch(part)
        if not match:
            raise DataError(f"unexpected stat modifier {part!r}")
        modifiers.append(StatModifier(stat=slug(match[2]), amount=int(match[1])))
    return modifiers


def assign_ids(entries: Sequence[tuple[str, ...]]) -> list[str]:
    """Slug each entry's name, telling clashes apart with the first qualifier that can.

    Ids do not depend on row order: an entry only keeps the plain slug in a clash when its
    qualifier is that same slug.
    """
    groups: dict[str, list[int]] = {}
    for index, (name, *_) in enumerate(entries):
        groups.setdefault(slug(name), []).append(index)
    ids = [""] * len(entries)
    for base, members in groups.items():
        if len(members) == 1:
            ids[members[0]] = base
            continue
        for column in zip(*(entries[index][1:] for index in members), strict=True):
            qualifiers = [slug(value) for value in column]
            if all(qualifiers) and len(set(qualifiers)) == len(members):
                for index, qualifier in zip(members, qualifiers, strict=True):
                    suffix = qualifier.removeprefix(base).strip("-")
                    ids[index] = f"{base}-{suffix}" if suffix else base
                break
        else:
            raise DataError(f"cannot tell apart {[entries[index] for index in members]}")
    if "" in ids or len(set(ids)) != len(ids):
        repeated = sorted({record_id for record_id in ids if ids.count(record_id) > 1})
        raise DataError(f"empty or duplicated ids: {repeated}")
    return ids
