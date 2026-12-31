"""Public shape of the game data, shared by the builder and the API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

# Raise it when these models or the database tables change shape.
SCHEMA_VERSION = 2


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, use_attribute_docstrings=True)


class Ref(Model):
    id: str
    """Id to use in filters, and in the path of its resource when it has one."""
    name: str
    """Name in the game."""


class Quantity(Model):
    """A game value as written in the wiki, with bounds when it is a plain number or range."""

    text: str
    """The value as the wiki writes it."""
    min: int | None = None
    """Lowest value. Null when the text is not a plain number or range."""
    max: int | None = None
    """Highest value. Null when the text is not a plain number or range."""


class StatModifier(Model):
    stat: str
    """Stat that changes."""
    amount: int
    """How much it changes. Negative when it goes down."""


class EffectLink(Ref):
    quantity: Quantity | None = None
    """Amount of the effect. Null when the wiki does not give one."""


class Resource(Model):
    id: str
    """Id to use in the path and in filters."""
    name: str
    """Name in the game."""
    description: str | None
    """Text of the wiki, without its markup."""
    wiki_url: str
    """Page of the wiki to credit and link to."""


class AbilityVersion(Model):
    description: str | None
    """Text of the wiki, without its markup."""
    type: str | None = None
    """What it does, such as melee or buff. Only active abilities have one."""
    mana_cost: Quantity | None = None
    """Mana it costs."""
    power: Quantity | None = None
    """Strength of what it does."""
    power_type: str | None = None
    """What its power does, such as physical-damage or heal."""
    elements: list[str] = []
    """Its elements, such as fire."""
    status_effects: list[EffectLink]
    """Status effects that it refers to."""


class Ability(AbilityVersion, Resource):
    game_id: str | None
    """Id in the files of the game."""
    kind: Literal["active", "passive"]
    """Active or passive."""
    character_class: Ref
    """Class it belongs to."""
    upgraded: AbilityVersion | None
    """The same fields for the upgraded version. Null when it has no upgrade."""
    tags: list[str] = []
    """Tags of the wiki, such as mobility."""
    sub_types: list[str] = []
    """Subtypes of the wiki, such as familiar."""
    is_basic_attack: bool = False
    """Whether it is a basic attack."""
    is_sub_ability: bool = False
    """Whether the wiki marks it as a sub-ability."""
    in_new_adventure_pool: bool = False
    """Whether the wiki puts it in the new adventure pool."""
    unlock_method: str | None
    """How to unlock it."""
    unused: bool
    """Whether it is in the files but the game does not use it."""


class Item(Resource):
    game_id: str | None
    """Id in the files of the game."""
    rarity: str | None
    """Rarity, such as very-rare."""
    slot: str | None
    """Where it goes, such as neck."""
    uses: Quantity | None
    """Times it can be used."""
    damage: Quantity | None
    """Damage it does."""
    damage_types: list[str]
    """What its damage does, such as physical-damage or heal."""
    elements: list[str]
    """Its elements, such as fire."""
    sets: list[Ref]
    """Item sets it belongs to."""
    counts_for_any_set: bool
    """Whether it counts as a piece of any set."""
    status_effects: list[EffectLink]
    """Status effects that it refers to."""
    quest: bool
    """Whether it is a quest item."""
    side_quest: bool
    """Whether it is a side quest item."""
    cursed: bool
    """Whether it is cursed."""
    parasite: bool
    """Whether it is a parasite."""
    unlock_method: str | None
    """How to unlock it."""
    unused: bool
    """Whether it is in the files but the game does not use it."""


class ItemSet(Resource):
    description: str | None
    """Bonus for wearing enough pieces."""
    pieces_required: int
    """Pieces a cat has to wear to get the bonus."""
    items: list[Ref]
    """Items of the set."""
    status_effects: list[EffectLink]
    """Status effects that the bonus refers to."""


class CharacterClass(Resource):
    game_id: str
    """Id in the files of the game."""
    buffs: list[StatModifier]
    """Stats it raises."""
    debuffs: list[StatModifier]
    """Stats it lowers."""
    level_up_stats: list[str]
    """Stats it can gain on level up."""
    unlock_method: str | None
    """How to unlock it."""


class EnemyStats(Model):
    game_id: str | None
    """Id in the files of the game."""
    description: str | None
    """Text of the wiki, without its markup."""
    type: str
    """Kind of enemy, such as boss."""
    health: Quantity | None
    """Health. Null when the wiki gives none."""
    shield: Quantity | None
    """Shield. Null when the wiki gives none."""
    holy_shield: Quantity | None
    """Holy shield. Null when the wiki gives none."""
    damage: Quantity | None
    """Damage it does."""
    movement: Quantity | None
    """Movement. Null when the wiki gives none."""
    luck: Quantity | None
    """Luck. Null when the wiki gives none."""
    size: str | None
    """Size in tiles, such as 2x2."""


class Enemy(EnemyStats, Resource):
    locations: list[Ref]
    """Places where it appears. The id all means everywhere."""
    champion: EnemyStats | None
    """Stats of its champion version. Null when it has none."""


class Mutation(Resource):
    kind: Literal["mutation", "birth-defect"]
    """Mutation or birth defect."""
    body_part: str
    """Part of the body it changes."""
    tag: str | None
    """Tag of the wiki, such as animal."""
    buffs: list[StatModifier]
    """Stats it raises."""
    debuffs: list[StatModifier]
    """Stats it lowers."""
    status_effects: list[EffectLink]
    """Status effects that it refers to."""
    effects: str | None
    """What it does, in more detail than the description."""


class Disorder(Resource):
    game_id: str | None
    """Id in the files of the game."""
    pools: list[str]
    """Pools it comes from."""
    status_effects: list[EffectLink]
    """Status effects that it refers to."""


class StatusEffect(Resource):
    game_id: str | None
    """Id in the files of the game."""
    type: str | None
    """Kind of effect, such as debuff."""
    status_effects: list[EffectLink]
    """Other status effects that it refers to."""
    unused: bool
    """Whether it is in the files but the game does not use it."""


class ChangedRecord(Model):
    resource: str
    """Path segment of its resource, such as item-sets."""
    id: str
    """Id of the record."""
    name: str
    """Name in the game."""


class EditedRecord(ChangedRecord):
    fields: list[str]
    """Fields whose value is different."""


class DataChanges(Model):
    """What one reading of the wiki changed."""

    downloaded_at: str
    """When the wiki was read."""
    added: list[ChangedRecord]
    """Records that are new."""
    changed: list[EditedRecord]
    """Records with the same id and other values."""
    removed: list[ChangedRecord]
    """Records whose id no longer exists."""


RESOURCES: dict[str, type[Resource]] = {
    "abilities": Ability,
    "items": Item,
    "item_sets": ItemSet,
    "classes": CharacterClass,
    "enemies": Enemy,
    "mutations": Mutation,
    "disorders": Disorder,
    "status_effects": StatusEffect,
}
