"""Checks against a fixed copy of the wiki snapshot."""

import json
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest

from mewgenics_api.catalog.models import Ability, Enemy, Item, ItemSet, Resource, StatusEffect
from mewgenics_api.ingest.build import build, record_counts
from mewgenics_api.ingest.normalize import Catalog, normalize
from mewgenics_api.ingest.validate import ValidationFailed, validate
from mewgenics_api.ingest.wiki import TABLES


@pytest.fixture(scope="module")
def catalog(raw: Path) -> Catalog:
    return normalize({table: json.loads((raw / f"{table}.json").read_text()) for table in TABLES})


@pytest.fixture
def connection(database: Path) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(database)) as opened:
        yield opened


def find[T: Resource](catalog: Catalog, resource: str, record_id: str, model: type[T]) -> T:
    record = next(record for record in catalog[resource] if record.id == record_id)
    assert isinstance(record, model)
    return record


def test_ability_has_both_versions(catalog: Catalog) -> None:
    ability = find(catalog, "abilities", "skull-bash", Ability)
    assert ability.character_class.id == "butcher"
    assert ability.mana_cost is not None and ability.mana_cost.min == 5
    assert [effect.id for effect in ability.status_effects] == ["stun"]
    assert ability.upgraded is not None
    assert ability.upgraded.description != ability.description


def test_champion_is_part_of_its_enemy(catalog: Catalog) -> None:
    stacy = find(catalog, "enemies", "stacy", Enemy)
    assert stacy.health is not None and stacy.health.min == 11
    assert stacy.champion is not None and stacy.champion.health is not None
    assert stacy.champion.health.min == 22
    assert not [enemy.id for enemy in catalog["enemies"] if "(Champion)" in enemy.name]


def test_set_and_items_link_to_each_other(catalog: Catalog) -> None:
    rock = find(catalog, "item_sets", "rock", ItemSet)
    assert rock.description
    for ref in rock.items:
        assert "rock" in [item_set.id for item_set in find(catalog, "items", ref.id, Item).sets]
    assert find(catalog, "items", "rune-of-perthro", Item).counts_for_any_set


@pytest.mark.parametrize("table", ["Items", "Entities", "Mutations", "Disorders"])
def test_unnamed_rows_are_left_out(catalog: Catalog, raw: Path, table: str) -> None:
    tables = {name: json.loads((raw / f"{name}.json").read_text()) for name in TABLES}
    field = "Name" if "Name" in TABLES[table] else "Title"
    unnamed = tables[table][0] | {field: ""}
    assert normalize({**tables, table: [*tables[table], unnamed]}) == catalog


def test_wiki_drafts_are_ignored(catalog: Catalog) -> None:
    pages = [record.wiki_url for records in catalog.values() for record in records]
    assert not [page for page in pages if page.endswith("/beta")]


def test_effects_that_the_wiki_does_not_describe_are_kept(catalog: Catalog) -> None:
    assert find(catalog, "status_effects", "random-stat-up", StatusEffect).description is None


def test_validation_reports_bad_data(catalog: Catalog) -> None:
    rock = find(catalog, "item_sets", "rock", ItemSet)
    broken = rock.model_copy(update={"name": " ", "description": "[[Rock]]"})
    sets = [broken if record is rock else record for record in catalog["item_sets"]]
    with pytest.raises(ValidationFailed) as error:
        validate({**catalog, "item_sets": sets, "classes": catalog["classes"][1:]})
    assert "item_sets/rock: leftover markup" in error.value.problems
    assert "item_sets/rock: missing name" in error.value.problems
    assert any("unknown classes reference" in problem for problem in error.value.problems)


def test_validation_rejects_a_large_drop(catalog: Catalog) -> None:
    with pytest.raises(ValidationFailed, match="items: dropped from 1500"):
        validate(catalog, {"items": 1500})


def test_filter_by_class_and_mana(connection: sqlite3.Connection) -> None:
    found = connection.execute(
        """
        SELECT document FROM records AS r
        WHERE resource = 'abilities'
          AND EXISTS (SELECT 1 FROM facets WHERE resource = r.resource AND id = r.id
                      AND key = 'class' AND value = 'mage')
          AND EXISTS (SELECT 1 FROM facets WHERE resource = r.resource AND id = r.id
                      AND key = 'mana_cost_min' AND value <= 3)
        """
    ).fetchall()
    assert found
    for (document,) in found:
        ability = Ability.model_validate_json(document)
        assert ability.character_class.id == "mage"
        assert ability.mana_cost is not None and (ability.mana_cost.min or 0) <= 3


def test_build_is_repeatable(raw: Path, database: Path, tmp_path: Path) -> None:
    build(raw, tmp_path / "again.sqlite")
    assert (tmp_path / "again.sqlite").read_bytes() == database.read_bytes()


def test_failed_build_keeps_the_previous_database(
    raw: Path, database: Path, tmp_path: Path
) -> None:
    broken = tmp_path / "raw"
    shutil.copytree(raw, broken)
    (broken / "Items.json").write_text("[]")
    copy = tmp_path / "live.sqlite"
    copy.write_bytes(database.read_bytes())
    with pytest.raises(ValidationFailed):
        build(broken, copy)
    assert record_counts(copy) == record_counts(database)


def test_schema_rejects_invalid_records_and_facets(database: Path, tmp_path: Path) -> None:
    copy = tmp_path / "checked.sqlite"
    copy.write_bytes(database.read_bytes())
    with closing(sqlite3.connect(copy)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO records VALUES ('items', 'bad', 'Bad', '{not-json')")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO records VALUES ('items', 'blank', '   ', '{}')")
        record_id = conn.execute(
            "SELECT id FROM records WHERE resource = 'abilities' LIMIT 1"
        ).fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO facets VALUES ('abilities', 'element', '', ?)", (record_id,))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO facets VALUES ('abilities', 'mana_cost_min', 1.5, ?)", (record_id,)
            )
        existing = conn.execute(
            "SELECT id, value FROM facets"
            " WHERE resource = 'abilities' AND key = 'mana_cost_min' LIMIT 1"
        ).fetchone()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO facets VALUES ('abilities', 'mana_cost_min', ?, ?)",
                (existing[1] + 1, existing[0]),
            )
