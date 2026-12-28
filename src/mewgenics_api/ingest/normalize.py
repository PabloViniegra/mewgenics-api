"""Turn raw wiki tables into linked catalog records."""

from collections.abc import Mapping
from urllib.parse import quote

from mewgenics_api.catalog.models import (
    Ability,
    AbilityVersion,
    CharacterClass,
    Disorder,
    EffectLink,
    Enemy,
    EnemyStats,
    Item,
    ItemSet,
    Mutation,
    Ref,
    Resource,
    StatusEffect,
)
from mewgenics_api.ingest.markup import icon_names, plain_text
from mewgenics_api.ingest.values import (
    DataError,
    assign_ids,
    flag,
    optional_slug,
    optional_text,
    quantity,
    slug,
    slugs,
    split_list,
    stat_modifiers,
)
from mewgenics_api.ingest.wiki import Row

WIKI_PAGE_URL = "https://mewgenics.wiki.gg/wiki/"
ENEMY_TYPES = {"Enemy", "Event Enemy", "Miniboss", "Boss"}
EFFECT_KEYWORD_TYPES = {"Buff", "Debuff"}
SET_PIECES_REQUIRED = 3
ANY_SET = "*"

type Tables = Mapping[str, list[Row]]
type Catalog = dict[str, list[Resource]]


def _wiki_url(row: Row) -> str:
    return WIKI_PAGE_URL + quote(plain_text(row["Page"]).replace(" ", "_"), safe="/:()!,'")


def _by_id[T: Resource](records: list[T]) -> list[Resource]:
    return sorted(records, key=lambda record: record.id)


class _Effects:
    """Resolve effect names, collecting every effect the catalog mentions."""

    def __init__(self, keywords: list[Row]) -> None:
        self._keywords = {plain_text(row["Name"]): row for row in keywords}
        self.names = {
            name for name, row in self._keywords.items() if row["Type"] in EFFECT_KEYWORD_TYPES
        }

    def link(self, name: str, amount: str = "") -> EffectLink:
        self.names.add(name)
        return EffectLink(id=slug(name), name=name, quantity=quantity(amount))

    def links(self, markup: str) -> list[EffectLink]:
        parts = (part.partition("=") for part in split_list(markup))
        return [self.link(name.strip(), amount) for name, _, amount in parts]

    def from_table(self, rows: list[Row], source_type: str) -> dict[str, list[EffectLink]]:
        found: dict[str, list[EffectLink]] = {}
        for row in rows:
            if row["SourceType"] == source_type:
                link = self.link(plain_text(row["Effect"]), row["Quantity"])
                links = found.setdefault(plain_text(row["SourceName"]), [])
                if link not in links:
                    links.append(link)
        return found

    def records(self, related: dict[str, list[EffectLink]]) -> list[StatusEffect]:
        names = sorted(self.names)
        records = []
        for name, record_id in zip(names, assign_ids([(name,) for name in names]), strict=True):
            row = self._keywords.get(name)
            records.append(
                StatusEffect(
                    id=record_id,
                    name=name,
                    description=optional_text(row["Description"]) if row else None,
                    wiki_url=_wiki_url(row or {"Page": "Status Effects"}),
                    game_id=optional_text(row["ID"]) if row else None,
                    type=slug(row["Type"]) if row else None,
                    status_effects=related.get(name, []),
                    unused=flag(row["Unused"]) if row else False,
                )
            )
        return records


def _ability_version(row: Row, effects: _Effects, prefix: str = "") -> AbilityVersion:
    return AbilityVersion(
        description=optional_text(row[f"{prefix}Description"]),
        type=optional_slug(row.get(f"{prefix}Type", "")),
        mana_cost=quantity(row.get(f"{prefix}ManaCost", "")),
        power=quantity(row.get(f"{prefix}Power", "")),
        power_type=optional_slug(row.get(f"{prefix}PowerType", "")),
        elements=slugs(row.get(f"{prefix}Element", "")),
        status_effects=effects.links(row[f"{prefix}StatusEffects"]),
    )


def _abilities(tables: Tables, classes: dict[str, Ref], effects: _Effects) -> list[Ability]:
    rows = [("active", row) for row in tables["ActiveAbilities"]]
    rows += [("passive", row) for row in tables["PassiveAbilities"]]
    ids = assign_ids(
        [(plain_text(row["Name"]), kind, row["ID"], row["Page"]) for kind, row in rows]
    )
    records = []
    for record_id, (kind, row) in zip(ids, rows, strict=True):
        class_name = plain_text(row["Class"])
        if class_name not in classes:
            raise DataError(f"ability {row['Name']!r} has unknown class {class_name!r}")
        has_upgrade = bool(row["UpgradedDescription"])
        records.append(
            Ability.model_validate(
                dict(_ability_version(row, effects))
                | {
                    "id": record_id,
                    "name": plain_text(row["Name"]),
                    "wiki_url": _wiki_url(row),
                    "game_id": optional_text(row["ID"]),
                    "kind": kind,
                    "character_class": classes[class_name],
                    "upgraded": _ability_version(row, effects, "Upgraded") if has_upgrade else None,
                    "tags": slugs(row.get("Tags", "")),
                    "sub_types": slugs(row.get("SubType", "")),
                    "is_basic_attack": flag(row.get("BasicAttack", "")),
                    "is_sub_ability": flag(row.get("IsSub", "")),
                    "in_new_adventure_pool": flag(row.get("NewAdventurePool", "")),
                    "unlock_method": optional_text(row["UnlockMethod"]),
                    "unused": flag(row["Unused"]),
                }
            )
        )
    return records


def _items(tables: Tables, effects: _Effects) -> list[Item]:
    rows = tables["Items"]
    ids = assign_ids([(plain_text(row["Name"]), row["ID"], row["Page"]) for row in rows])
    records = []
    for record_id, row in zip(ids, rows, strict=True):
        set_names = split_list(row["ItemSet"])
        records.append(
            Item(
                id=record_id,
                name=plain_text(row["Name"]),
                description=optional_text(row["Description"]),
                wiki_url=_wiki_url(row),
                game_id=optional_text(row["ID"]),
                rarity=optional_slug(row["Rarity"]),
                slot=optional_slug(row["Slot"]),
                uses=quantity(row["Uses"]),
                damage=quantity(row["Damage"]),
                damage_types=[slug(name) for name in icon_names(row["Damage"])],
                elements=slugs(row["Element"]),
                sets=[Ref(id=slug(name), name=name) for name in set_names if name != ANY_SET],
                counts_for_any_set=ANY_SET in set_names,
                status_effects=effects.links(row["StatusEffects"]),
                quest=flag(row["Quest"]),
                side_quest=flag(row["Sidequest"]),
                cursed=flag(row["Cursed"]),
                parasite=flag(row["Parasite"]),
                unlock_method=optional_text(row["UnlockMethod"]),
                unused=flag(row["Unused"]),
            )
        )
    return records


def _item_sets(tables: Tables, items: list[Item], effects: _Effects) -> list[ItemSet]:
    members: dict[str, list[Ref]] = {}
    for item in items:
        for item_set in item.sets:
            members.setdefault(item_set.name, []).append(Ref(id=item.id, name=item.name))
    bonuses: dict[str, str] = {}
    for row in tables["ItemSets"]:
        name, bonus = plain_text(row["SetName"]), plain_text(row["SetBonus"])
        if name and bonus and bonuses.setdefault(name, bonus) != bonus:
            raise DataError(f"item set {name!r} has two different bonuses")
    set_effects = effects.from_table(tables["StatusEffects"], "Set Bonus")
    names = sorted(members.keys() | bonuses.keys())
    return [
        ItemSet(
            id=record_id,
            name=name,
            description=bonuses.get(name),
            wiki_url=WIKI_PAGE_URL + "Item_sets",
            pieces_required=SET_PIECES_REQUIRED,
            items=sorted(members.get(name, []), key=lambda item: item.id),
            status_effects=set_effects.get(name, []),
        )
        for name, record_id in zip(names, assign_ids([(name,) for name in names]), strict=True)
    ]


def _classes(tables: Tables) -> list[CharacterClass]:
    rows = tables["Classes"]
    ids = assign_ids([(plain_text(row["Name"]),) for row in rows])
    return [
        CharacterClass(
            id=record_id,
            name=plain_text(row["Name"]),
            description=optional_text(row["Description"]),
            wiki_url=_wiki_url(row),
            game_id=row["Id"],
            buffs=stat_modifiers(row["Buffs"]),
            debuffs=stat_modifiers(row["Debuffs"]),
            level_up_stats=slugs(row["LevelStats"]),
            unlock_method=optional_text(row["UnlockMethod"]),
        )
        for record_id, row in zip(ids, rows, strict=True)
    ]


def _enemy_stats(row: Row) -> EnemyStats:
    return EnemyStats(
        game_id=optional_text(row["ID"]),
        description=optional_text(row["Description"]),
        type=slug(row["Type"]),
        health=quantity(row["Health"]),
        shield=quantity(row["Shield"]),
        holy_shield=quantity(row["HolyShield"]),
        damage=quantity(row["Damage"]),
        movement=quantity(row["Movement"]),
        luck=quantity(row["Luck"]),
        size=optional_text(row["Size"]),
    )


def _enemy_name(row: Row) -> str:
    return plain_text(row["Title"]).removesuffix(" (Champion)")


def _enemies(tables: Tables) -> list[Enemy]:
    champions: dict[tuple[str, str], Row] = {}
    bases: list[Row] = []
    for row in tables["Entities"]:
        if flag(row["IsChampion"]):
            key = (row["Page"], _enemy_name(row))
            if key in champions:
                raise DataError(f"enemy {key} has two champion versions")
            champions[key] = row
        elif row["Type"] in ENEMY_TYPES:
            bases.append(row)
    # Fight pages also have a header row without stats, often named like the enemy itself.
    with_stats = {slug(_enemy_name(row)) for row in bases if row["ID"] or row["Health"]}
    rows = [
        row
        for row in bases
        if row["ID"] or row["Health"] or slug(_enemy_name(row)) not in with_stats
    ]
    ids = assign_ids([(_enemy_name(row), row["ID"], row["Page"]) for row in rows])
    records = []
    for record_id, row in zip(ids, rows, strict=True):
        name = _enemy_name(row)
        champion = champions.get((row["Page"], name))
        locations = dict.fromkeys(split_list(row["Location"]))
        records.append(
            Enemy.model_validate(
                dict(_enemy_stats(row))
                | {
                    "id": record_id,
                    "name": name,
                    "wiki_url": _wiki_url(row),
                    "locations": [Ref(id=slug(place), name=place) for place in locations],
                    "champion": _enemy_stats(champion) if champion else None,
                }
            )
        )
    return records


def _mutations(tables: Tables, effects: _Effects) -> list[Mutation]:
    return [
        Mutation.model_validate(
            {
                "id": row["Identifier"],
                "name": plain_text(row["Title"]),
                "description": optional_text(row["Description"]),
                "wiki_url": _wiki_url(row),
                "kind": slug(row["Type"]),
                "body_part": slug(plain_text(row["BodyPart"])),
                "tag": optional_slug(row["Tag"]),
                "buffs": stat_modifiers(row["Buffs"]),
                "debuffs": stat_modifiers(row["Debuffs"]),
                "status_effects": effects.links(row["StatusEffects"]),
                "effects": optional_text(row["Effects"]),
            }
        )
        for row in tables["Mutations"]
    ]


def _disorders(tables: Tables, effects: _Effects) -> list[Disorder]:
    rows = tables["Disorders"]
    ids = assign_ids([(plain_text(row["Name"]), row["ID"], row["Page"]) for row in rows])
    return [
        Disorder(
            id=record_id,
            name=plain_text(row["Name"]),
            description=optional_text(row["Description"]),
            wiki_url=_wiki_url(row),
            game_id=optional_text(row["ID"]),
            pools=slugs(row["Pools"]),
            status_effects=effects.links(row["StatusEffects"]),
        )
        for record_id, row in zip(ids, rows, strict=True)
    ]


def _has_name(row: Row) -> bool:
    return all(optional_text(row[field]) for field in ("Name", "Title") if field in row)


def normalize(raw_tables: Tables) -> Catalog:
    # "/beta" subpages are wiki drafts that repeat live records.
    tables = {
        table: [row for row in rows if not row["Page"].endswith("/beta") and _has_name(row)]
        for table, rows in raw_tables.items()
    }
    effects = _Effects(tables["Keywords"])
    classes = _classes(tables)
    class_refs = {record.name: Ref(id=record.id, name=record.name) for record in classes}
    abilities = _abilities(tables, class_refs, effects)
    items = _items(tables, effects)
    item_sets = _item_sets(tables, items, effects)
    mutations = _mutations(tables, effects)
    disorders = _disorders(tables, effects)
    related = effects.from_table(tables["StatusEffects"], "Status Effect")
    return {
        "abilities": _by_id(abilities),
        "items": _by_id(items),
        "item_sets": _by_id(item_sets),
        "classes": _by_id(classes),
        "enemies": _by_id(_enemies(tables)),
        "mutations": _by_id(mutations),
        "disorders": _by_id(disorders),
        "status_effects": _by_id(effects.records(related)),
    }
