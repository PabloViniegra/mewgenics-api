"""MCP tools for the read-only game catalog."""

import json
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_http_request
from fastmcp.server.middleware import CallNext, Middleware, MiddlewareContext
from fastmcp.tools import ToolResult
from mcp.types import CallToolRequestParams
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from mewgenics_api.accounts.router import KEY_HEADER, require_key
from mewgenics_api.accounts.service import Accounts
from mewgenics_api.accounts.store import StoreUnavailable
from mewgenics_api.catalog.filters import (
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
    Mutation,
    Resource,
    StatusEffect,
)
from mewgenics_api.catalog.router import CatalogInfo, Page, catalog_info
from mewgenics_api.catalog.store import REFERENCES, CatalogStore, UnknownValue

type CatalogResource = Literal[
    "abilities",
    "items",
    "item-sets",
    "classes",
    "enemies",
    "mutations",
    "disorders",
    "status-effects",
]

# A page of the REST size would fill the context of an agent.
SEARCH_LIMIT = 10
SearchLimit = Annotated[int, Field(ge=1, le=100)]


class AbilitySearch(AbilityFilters):
    limit: SearchLimit = SEARCH_LIMIT


class ClassSearch(ClassFilters):
    limit: SearchLimit = SEARCH_LIMIT


class DisorderSearch(DisorderFilters):
    limit: SearchLimit = SEARCH_LIMIT


class EnemySearch(EnemyFilters):
    limit: SearchLimit = SEARCH_LIMIT


class ItemSearch(ItemFilters):
    limit: SearchLimit = SEARCH_LIMIT


class ItemSetSearch(ItemSetFilters):
    limit: SearchLimit = SEARCH_LIMIT


class MutationSearch(MutationFilters):
    limit: SearchLimit = SEARCH_LIMIT


class StatusEffectSearch(StatusEffectFilters):
    limit: SearchLimit = SEARCH_LIMIT


class CatalogAccess(Middleware):
    def __init__(self, accounts: Accounts) -> None:
        self.accounts = accounts

    async def on_call_tool(
        self,
        context: MiddlewareContext[CallToolRequestParams],
        call_next: CallNext[CallToolRequestParams, ToolResult],
    ) -> ToolResult:
        request = get_http_request()
        try:
            await run_in_threadpool(
                require_key, request, self.accounts, request.headers.get(KEY_HEADER)
            )
        except HTTPException as error:
            retry_after = (error.headers or {}).get("Retry-After")
            message = f"{error.status_code}: {error.detail}"
            if retry_after:
                message += f". Retry in {retry_after} seconds."
            raise ToolError(message) from None
        except StoreUnavailable:
            raise ToolError("503: Accounts are temporarily unavailable") from None
        return await call_next(context)


def add_catalog_tools(app: FastAPI, store: CatalogStore, accounts: Accounts | None) -> None:
    mcp = app.mcp(instructions=app.description)
    if accounts is not None:
        mcp.add_middleware(CatalogAccess(accounts))

    read_only = {"readOnlyHint": True, "openWorldHint": False}

    def page[T: Resource](resource: str, filters: Filters, result: type[Page[T]]) -> Page[T]:
        try:
            documents, total = store.search(resource, filters)
        except UnknownValue as error:
            if target := REFERENCES.get(error.field):
                hint = f"Use an id returned by search_{target}."
            else:
                hint = f"Allowed values: {', '.join(error.allowed)}."
            raise ToolError(f"{error.field}: {error}. {hint}") from None
        return result.model_validate(
            {
                "data": [json.loads(document) for document in documents],
                "pagination": {"total": total, "limit": filters.limit, "offset": filters.offset},
            }
        )

    @mcp.tool(name="catalog_info", annotations=read_only)
    def info() -> CatalogInfo:
        """Get the catalog source, license, snapshot date and record counts."""
        return catalog_info(store)

    @mcp.tool(annotations=read_only)
    def list_changes(query: ChangesQuery | None = None) -> Page[DataChanges]:
        """List what each weekly wiki refresh added, changed or removed, the latest first."""
        params = query or ChangesQuery.model_validate({})
        documents, total = store.changes(params.limit, params.offset)
        return Page[DataChanges].model_validate(
            {
                "data": [json.loads(document) for document in documents],
                "pagination": {"total": total, "limit": params.limit, "offset": params.offset},
            }
        )

    @mcp.tool(annotations=read_only)
    def get_record(
        resource: CatalogResource,
        record_id: Annotated[str, Field(description="Exact record ID returned by a search tool.")],
    ) -> dict[str, object]:
        """Get a full catalog record by resource and ID."""
        document = store.get(resource.replace("-", "_"), record_id)
        if document is None:
            raise ToolError(
                f"No record with id '{record_id}' in {resource}."
                f" Use an id returned by search_{resource.replace('-', '_')}."
            )
        record: dict[str, object] = json.loads(document)
        return record

    @mcp.tool(annotations=read_only)
    def search_abilities(filters: AbilitySearch | None = None) -> Page[Ability]:
        """Find active and passive abilities by name, class, element or mana cost."""
        return page("abilities", filters or AbilitySearch.model_validate({}), Page[Ability])

    @mcp.tool(annotations=read_only)
    def search_items(filters: ItemSearch | None = None) -> Page[Item]:
        """Find items by name, rarity, slot, set, element or status effect."""
        return page("items", filters or ItemSearch.model_validate({}), Page[Item])

    @mcp.tool(annotations=read_only)
    def search_item_sets(filters: ItemSetSearch | None = None) -> Page[ItemSet]:
        """Find item sets and their bonuses by name, member item or status effect."""
        return page("item_sets", filters or ItemSetSearch.model_validate({}), Page[ItemSet])

    @mcp.tool(annotations=read_only)
    def search_classes(filters: ClassSearch | None = None) -> Page[CharacterClass]:
        """Find character classes and their stats by name."""
        return page("classes", filters or ClassSearch.model_validate({}), Page[CharacterClass])

    @mcp.tool(annotations=read_only)
    def search_enemies(filters: EnemySearch | None = None) -> Page[Enemy]:
        """Find enemies, minibosses and bosses by name, location, health or champion status."""
        return page("enemies", filters or EnemySearch.model_validate({}), Page[Enemy])

    @mcp.tool(annotations=read_only)
    def search_mutations(filters: MutationSearch | None = None) -> Page[Mutation]:
        """Find mutations and birth defects by name, body part, stat change or status effect."""
        return page("mutations", filters or MutationSearch.model_validate({}), Page[Mutation])

    @mcp.tool(annotations=read_only)
    def search_disorders(filters: DisorderSearch | None = None) -> Page[Disorder]:
        """Find disorders by name, pool or status effect."""
        return page("disorders", filters or DisorderSearch.model_validate({}), Page[Disorder])

    @mcp.tool(annotations=read_only)
    def search_status_effects(filters: StatusEffectSearch | None = None) -> Page[StatusEffect]:
        """Find status effects, including buffs and debuffs, by name or type."""
        return page(
            "status_effects", filters or StatusEffectSearch.model_validate({}), Page[StatusEffect]
        )
