"""Download the wiki's structured (Cargo) tables."""

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

API_URL = "https://mewgenics.wiki.gg/api.php"
USER_AGENT = "mewgenics-api-ingest/0.1"
PAGE_SIZE = 500
REQUEST_DELAY_SECONDS = 1.0
MAX_ATTEMPTS = 4
SNAPSHOT_FILE = "snapshot.json"

TABLES: dict[str, tuple[str, ...]] = {
    "ActiveAbilities": (
        "Name", "ID", "Description", "Type", "Class", "StatusEffects", "ManaCost", "Power",
        "PowerType", "Element", "UpgradedDescription", "UpgradedType", "UpgradedStatusEffects",
        "UpgradedManaCost", "UpgradedPower", "UpgradedPowerType", "UpgradedElement",
        "UnlockMethod", "Tags", "IsSub", "SubType", "NewAdventurePool", "BasicAttack", "Unused",
    ),
    "PassiveAbilities": (
        "Name", "ID", "Class", "Description", "UpgradedDescription", "StatusEffects",
        "UpgradedStatusEffects", "UnlockMethod", "Unused",
    ),
    "Items": (
        "Name", "ID", "Description", "Rarity", "Slot", "Uses", "Damage", "Quest", "Sidequest",
        "Cursed", "Parasite", "ItemSet", "StatusEffects", "Element", "UnlockMethod", "Unused",
    ),
    "ItemSets": ("SetName", "ItemName", "SlotSort", "SetBonus", "SlotName"),
    "Classes": ("Name", "Id", "Description", "Buffs", "Debuffs", "LevelStats", "UnlockMethod"),
    "Entities": (
        "Title", "Description", "Location", "Health", "Shield", "HolyShield", "Damage",
        "Movement", "Luck", "Type", "IsChampion", "ID", "Size", "IsUnused",
    ),
    "Mutations": (
        "Identifier", "Title", "BodyPart", "Description", "Tag", "Buffs", "Debuffs",
        "StatusEffects", "Effects", "Type",
    ),
    "Disorders": ("Name", "ID", "Description", "Pools", "StatusEffects"),
    "StatusEffects": ("Effect", "Quantity", "SourceType", "SourceName"),
    "Keywords": ("Name", "Description", "Type", "ID", "Unused"),
}  # fmt: skip

type Row = dict[str, str]


class WikiError(RuntimeError):
    """The wiki did not return usable data."""


def _get(client: httpx.Client, params: dict[str, str | int]) -> dict[str, Any]:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = client.get(API_URL, params=params)
            response.raise_for_status()
            payload: dict[str, Any] = response.json()
            return payload
        except (httpx.HTTPError, json.JSONDecodeError) as error:
            if attempt == MAX_ATTEMPTS:
                raise WikiError(f"wiki request failed after {attempt} attempts: {error}") from error
            time.sleep(2**attempt)
    raise AssertionError("unreachable")


def fetch_table(client: httpx.Client, table: str) -> list[Row]:
    fields = ["_pageName=Page", *TABLES[table]]
    rows: list[Row] = []
    while True:
        payload = _get(
            client,
            {
                "action": "cargoquery",
                "format": "json",
                "tables": table,
                "fields": ",".join(fields),
                "order_by": "_ID",
                "limit": PAGE_SIZE,
                "offset": len(rows),
            },
        )
        if "cargoquery" not in payload:
            raise WikiError(f"{table}: {payload.get('error', payload)}")
        page = [entry["title"] for entry in payload["cargoquery"]]
        rows += [{key: value or "" for key, value in row.items()} for row in page]
        if len(page) < PAGE_SIZE:
            return rows
        time.sleep(REQUEST_DELAY_SECONDS)


def download(destination: Path) -> None:
    """Replace the raw snapshot only once every table has downloaded."""
    tables: dict[str, list[Row]] = {}
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30) as client:
        for table in TABLES:
            tables[table] = fetch_table(client, table)
            time.sleep(REQUEST_DELAY_SECONDS)
    destination.mkdir(parents=True, exist_ok=True)
    for table, rows in tables.items():
        rows.sort(key=lambda row: json.dumps(row, sort_keys=True, ensure_ascii=False))
        text = json.dumps(rows, ensure_ascii=False, indent=1, sort_keys=True)
        (destination / f"{table}.json").write_text(text + "\n", encoding="utf-8")
    snapshot = {"downloaded_at": datetime.now(UTC).isoformat(timespec="seconds")}
    (destination / SNAPSHOT_FILE).write_text(json.dumps(snapshot) + "\n", encoding="utf-8")
