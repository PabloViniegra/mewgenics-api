"""HTTP endpoints of the catalog."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel

from mewgenics_api.catalog.filters import (
    REPEATABLE,
    AbilityFilters,
    ChangesQuery,
    ClassFilters,
    DisorderFilters,
    EnemyFilters,
    Filters,
    ItemFilters,
    ItemSetFilters,
    MutationFilters,
    StatusEffectFilters,
)
from mewgenics_api.catalog.models import (
    Ability,
    CharacterClass,
    DataChanges,
    Disorder,
    Enemy,
    Item,
    ItemSet,
    Model,
    Mutation,
    StatusEffect,
)
from mewgenics_api.catalog.store import CatalogStore
from mewgenics_api.errors import ErrorResponse


class Pagination(BaseModel):
    total: int
    limit: int
    offset: int


class Page[T: Model](BaseModel):
    data: list[T]
    pagination: Pagination


class CatalogInfo(BaseModel):
    source: str
    license: str
    license_url: str
    downloaded_at: str
    resources: dict[str, int]


def _store(request: Request) -> CatalogStore:
    store: CatalogStore = request.app.state.store
    return store


Store = Annotated[CatalogStore, Depends(_store)]


def _reject(names: list[str], message: str) -> None:
    if names:
        raise RequestValidationError([{"loc": ("query", name), "msg": message} for name in names])


def _single_values(request: Request) -> None:
    query = request.query_params
    repeated = [name for name in query if name not in REPEATABLE and len(query.getlist(name)) > 1]
    _reject(repeated, "Only one value is allowed")


def _no_parameters(request: Request) -> None:
    _reject(list(request.query_params), "Unknown parameter")


INVALID: dict[int | str, dict[str, object]] = {422: {"model": ErrorResponse}}
lists = APIRouter(
    prefix="/v1", tags=["catalog"], responses=INVALID, dependencies=[Depends(_single_values)]
)
details = APIRouter(
    prefix="/v1", tags=["catalog"], responses=INVALID, dependencies=[Depends(_no_parameters)]
)
NOT_FOUND: dict[int | str, dict[str, object]] = {404: {"model": ErrorResponse}}


# Documents are stored as the JSON to send, so they are returned without parsing them again.
def _page(store: CatalogStore, resource: str, filters: Filters) -> Response:
    return _respond(*store.search(resource, filters), filters)


def _respond(documents: list[str], total: int, query: Filters | ChangesQuery) -> Response:
    pagination = Pagination(total=total, limit=query.limit, offset=query.offset)
    body = f'{{"data":[{",".join(documents)}],"pagination":{pagination.model_dump_json()}}}'
    return Response(body, media_type="application/json")


def _detail(store: CatalogStore, resource: str, record_id: str) -> Response:
    document = store.get(resource, record_id)
    if document is None:
        raise HTTPException(404, f"No record with id '{record_id}' in {resource}")
    return Response(document, media_type="application/json")


@details.get("")
def catalog_info(store: Store) -> CatalogInfo:
    """Data source, licence, date and number of records."""
    return CatalogInfo.model_validate(store.metadata | {"resources": store.counts})


@lists.get("/changes", response_model=Page[DataChanges])
def list_changes(store: Store, query: Annotated[ChangesQuery, Query()]) -> Response:
    """List what each refresh of the data added, changed or removed, the latest first.

    A refresh without differences has no entry.
    """
    return _respond(*store.changes(query.limit, query.offset), query)


@lists.get("/abilities", response_model=Page[Ability])
def list_abilities(store: Store, filters: Annotated[AbilityFilters, Query()]) -> Response:
    """List abilities."""
    return _page(store, "abilities", filters)


@details.get("/abilities/{record_id}", response_model=Ability, responses=NOT_FOUND)
def get_ability(store: Store, record_id: str) -> Response:
    """Get one ability by id."""
    return _detail(store, "abilities", record_id)


@lists.get("/items", response_model=Page[Item])
def list_items(store: Store, filters: Annotated[ItemFilters, Query()]) -> Response:
    """List items."""
    return _page(store, "items", filters)


@details.get("/items/{record_id}", response_model=Item, responses=NOT_FOUND)
def get_item(store: Store, record_id: str) -> Response:
    """Get one item by id."""
    return _detail(store, "items", record_id)


@lists.get("/item-sets", response_model=Page[ItemSet])
def list_item_sets(store: Store, filters: Annotated[ItemSetFilters, Query()]) -> Response:
    """List item sets."""
    return _page(store, "item_sets", filters)


@details.get("/item-sets/{record_id}", response_model=ItemSet, responses=NOT_FOUND)
def get_item_set(store: Store, record_id: str) -> Response:
    """Get one item set by id."""
    return _detail(store, "item_sets", record_id)


@lists.get("/classes", response_model=Page[CharacterClass])
def list_classes(store: Store, filters: Annotated[ClassFilters, Query()]) -> Response:
    """List classes."""
    return _page(store, "classes", filters)


@details.get("/classes/{record_id}", response_model=CharacterClass, responses=NOT_FOUND)
def get_class(store: Store, record_id: str) -> Response:
    """Get one class by id."""
    return _detail(store, "classes", record_id)


@lists.get("/enemies", response_model=Page[Enemy])
def list_enemies(store: Store, filters: Annotated[EnemyFilters, Query()]) -> Response:
    """List enemies, minibosses and bosses."""
    return _page(store, "enemies", filters)


@details.get("/enemies/{record_id}", response_model=Enemy, responses=NOT_FOUND)
def get_enemy(store: Store, record_id: str) -> Response:
    """Get one enemy by id."""
    return _detail(store, "enemies", record_id)


@lists.get("/mutations", response_model=Page[Mutation])
def list_mutations(store: Store, filters: Annotated[MutationFilters, Query()]) -> Response:
    """List mutations and birth defects."""
    return _page(store, "mutations", filters)


@details.get("/mutations/{record_id}", response_model=Mutation, responses=NOT_FOUND)
def get_mutation(store: Store, record_id: str) -> Response:
    """Get one mutation by id."""
    return _detail(store, "mutations", record_id)


@lists.get("/disorders", response_model=Page[Disorder])
def list_disorders(store: Store, filters: Annotated[DisorderFilters, Query()]) -> Response:
    """List disorders."""
    return _page(store, "disorders", filters)


@details.get("/disorders/{record_id}", response_model=Disorder, responses=NOT_FOUND)
def get_disorder(store: Store, record_id: str) -> Response:
    """Get one disorder by id."""
    return _detail(store, "disorders", record_id)


@lists.get("/status-effects", response_model=Page[StatusEffect])
def list_status_effects(store: Store, filters: Annotated[StatusEffectFilters, Query()]) -> Response:
    """List status effects."""
    return _page(store, "status_effects", filters)


@details.get("/status-effects/{record_id}", response_model=StatusEffect, responses=NOT_FOUND)
def get_status_effect(store: Store, record_id: str) -> Response:
    """Get one status effect by id."""
    return _detail(store, "status_effects", record_id)
