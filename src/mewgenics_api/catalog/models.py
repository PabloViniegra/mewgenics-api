"""Public shape of the game data, shared by the builder and the API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

# Raise it when these models or the database tables change shape.
SCHEMA_VERSION = 1


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Ref(Model):
    id: str
    name: str


class Quantity(Model):
    """A game value as written in the wiki, with bounds when it is a plain number or range."""

    text: str
    min: int | None = None
    max: int | None = None


class StatModifier(Model):
    stat: str
    amount: int


class EffectLink(Ref):
    quantity: Quantity | None = None


class Resource(Model):
    id: str
    name: str
    description: str | None
    wiki_url: str


class AbilityVersion(Model):
    description: str | None
    type: str | None = None
    mana_cost: Quantity | None = None
    power: Quantity | None = None
    power_type: str | None = None
    elements: list[str] = []
    status_effects: list[EffectLink]


class Ability(AbilityVersion, Resource):
    game_id: str | None
    kind: Literal["active", "passive"]
    character_class: Ref
    upgraded: AbilityVersion | None
    tags: list[str] = []
    sub_types: list[str] = []
    is_basic_attack: bool = False
    is_sub_ability: bool = False
    in_new_adventure_pool: bool = False
    unlock_method: str | None
    unused: bool


class Item(Resource):
    game_id: str | None
    rarity: str | None
    slot: str | None
    uses: Quantity | None
    damage: Quantity | None
    damage_types: list[str]
    elements: list[str]
    sets: list[Ref]
    counts_for_any_set: bool
    status_effects: list[EffectLink]
    quest: bool
    side_quest: bool
    cursed: bool
    parasite: bool
    unlock_method: str | None
    unused: bool


class ItemSet(Resource):
    """`description` is the bonus granted once `pieces_required` items are equipped."""

    pieces_required: int
    items: list[Ref]
    status_effects: list[EffectLink]


class CharacterClass(Resource):
    game_id: str
    buffs: list[StatModifier]
    debuffs: list[StatModifier]
    level_up_stats: list[str]
    unlock_method: str | None


class EnemyStats(Model):
    game_id: str | None
    description: str | None
    type: str
    health: Quantity | None
    shield: Quantity | None
    holy_shield: Quantity | None
    damage: Quantity | None
    movement: Quantity | None
    luck: Quantity | None
    size: str | None


class Enemy(EnemyStats, Resource):
    locations: list[Ref]
    champion: EnemyStats | None


class Mutation(Resource):
    kind: Literal["mutation", "birth-defect"]
    body_part: str
    tag: str | None
    buffs: list[StatModifier]
    debuffs: list[StatModifier]
    status_effects: list[EffectLink]
    effects: str | None


class Disorder(Resource):
    game_id: str | None
    pools: list[str]
    status_effects: list[EffectLink]


class StatusEffect(Resource):
    game_id: str | None
    type: str | None
    status_effects: list[EffectLink]
    unused: bool
