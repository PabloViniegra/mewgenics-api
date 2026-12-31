"""Query parameters of each list endpoint.

Every field a subclass adds is named (or aliased) after the facet it filters by. Allowed text
values come from the data, so the store checks them.
"""

import unicodedata
from typing import Annotated, Literal, get_origin

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_OFFSET = 100_000

Values = Annotated[list[str], Field(max_length=20)]
Bound = Annotated[int, Field(ge=0, le=1_000_000)]
type NameSort = Literal["name", "-name"]


def fold(text: str) -> str:
    """Drop case and accents, so that "fotus" finds "Der Fötus"."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: str | None = Field(None, min_length=1, max_length=100, description="Text in the name.")
    sort: str = "name"
    limit: int = Field(50, ge=1, le=100)
    offset: int = Field(0, ge=0, le=MAX_OFFSET)

    @field_validator("q")
    @classmethod
    def _has_searchable_text(cls, value: str | None) -> str | None:
        if value is not None and not fold(value):
            raise ValueError("has no text to search for")
        return value


class ChangesQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(10, ge=1, le=100)
    offset: int = Field(0, ge=0, le=MAX_OFFSET)


class AbilityFilters(Filters):
    sort: Literal["name", "-name", "mana_cost", "-mana_cost"] = "name"
    kind: Values = Field([], description="`active` or `passive`.")
    character_class: Values = Field([], alias="class", description="Class id, such as `mage`.")
    type: Values = Field([], description="Such as `melee` or `heal`. Base version only.")
    power_type: Values = Field([], description="Such as `physical-damage`. Base version only.")
    element: Values = Field([], description="Such as `fire`. Base version only.")
    tag: Values = Field([], description="Such as `mobility`.")
    status_effect: Values = Field([], description="Status effect id, base or upgraded version.")
    mana_cost_min: Bound | None = Field(None, description="Base version only.")
    mana_cost_max: Bound | None = Field(None, description="Base version only.")
    basic_attack: bool | None = None
    unused: bool | None = None


class ItemFilters(Filters):
    sort: NameSort = "name"
    rarity: Values = Field([], description="Such as `rare`.")
    slot: Values = Field([], description="Such as `weapon`.")
    element: Values = Field([], description="Such as `fire`.")
    set: Values = Field([], description="Item set id.")
    status_effect: Values = Field([], description="Status effect id.")
    cursed: bool | None = None
    parasite: bool | None = None
    quest: bool | None = None
    side_quest: bool | None = None
    unused: bool | None = None


class ItemSetFilters(Filters):
    sort: NameSort = "name"
    item: Values = Field([], description="Item id.")
    status_effect: Values = Field([], description="Status effect id.")


class ClassFilters(Filters):
    sort: NameSort = "name"


class EnemyFilters(Filters):
    sort: Literal["name", "-name", "health", "-health"] = "name"
    type: Values = Field([], description="Such as `boss`.")
    location: Values = Field(
        [], description="Location id, such as `the-lab`. Includes enemies found everywhere."
    )
    health_min: Bound | None = None
    health_max: Bound | None = None
    champion: bool | None = Field(None, description="Whether it has a champion version.")


class MutationFilters(Filters):
    sort: NameSort = "name"
    kind: Values = Field([], description="`mutation` or `birth-defect`.")
    body_part: Values = Field([], description="Such as `tail`.")
    tag: Values = Field([], description="Such as `bird`.")
    stat_up: Values = Field([], description="Stat it raises, such as `strength`.")
    stat_down: Values = Field([], description="Stat it lowers, such as `charisma`.")
    status_effect: Values = Field([], description="Status effect id.")


class DisorderFilters(Filters):
    sort: NameSort = "name"
    pool: Values = Field([], description="Such as `mental`.")
    status_effect: Values = Field([], description="Status effect id.")


class StatusEffectFilters(Filters):
    sort: NameSort = "name"
    type: Values = Field([], description="Such as `buff` or `debuff`.")
    status_effect: Values = Field([], description="Id of a status effect it refers to.")
    unused: bool | None = None


REPEATABLE = {
    field.alias or name
    for model in Filters.__subclasses__()
    for name, field in model.model_fields.items()
    if get_origin(field.annotation) is list
}
