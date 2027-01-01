import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from itertools import product
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi import FastAPI
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.exceptions import ToolError
from memory_store import MemoryStore

from mewgenics_api.accounts.limits import Limiter
from mewgenics_api.accounts.service import Accounts
from mewgenics_api.accounts.settings import OAuthClient, Settings
from mewgenics_api.app import create_app
from mewgenics_api.ingest.build import build

RESOURCES = (
    "abilities",
    "items",
    "item-sets",
    "classes",
    "enemies",
    "mutations",
    "disorders",
    "status-effects",
)
BASE_URL = "http://localhost"


@asynccontextmanager
async def connected(
    app: FastAPI, key: str | None = None
) -> AsyncIterator[Client[StreamableHttpTransport]]:
    def make_http_client(
        headers: dict[str, str] | None = None,
        timeout: httpx2.Timeout | None = None,
        auth: httpx2.Auth | None = None,
        follow_redirects: bool = False,
    ) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app),
            headers=headers,
            timeout=timeout,
            auth=auth,
            follow_redirects=follow_redirects,
        )

    transport = StreamableHttpTransport(
        BASE_URL + "/mcp",
        headers={"X-API-Key": key} if key else None,
        httpx_client_factory=make_http_client,
    )
    async with Client(transport) as client:
        yield client


def test_agent_can_discover_and_query_catalog(database: Path) -> None:
    async def check() -> None:
        app = create_app(database)
        async with app.router.lifespan_context(app), connected(app) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            assert tools.keys() == {
                "catalog_info",
                "list_changes",
                "get_record",
                *(f"search_{r.replace('-', '_')}" for r in RESOURCES),
            }
            assert all(
                tool.annotations and tool.annotations.read_only_hint for tool in tools.values()
            )

            info = (await client.call_tool("catalog_info")).structured_content
            assert info and info["source"] == "https://mewgenics.wiki.gg/"
            assert info["license"] == "CC BY-SA 4.0"

            for resource in RESOURCES:
                search = f"search_{resource.replace('-', '_')}"
                page = (
                    await client.call_tool(search, {"filters": {"limit": 1}})
                ).structured_content
                assert page and len(page["data"]) == 1
                found = page["data"][0]
                record = await client.call_tool(
                    "get_record", {"resource": resource, "record_id": found["id"]}
                )
                assert record.structured_content == found

    asyncio.run(check())


def test_mcp_items_match_rest_for_generated_pages(database: Path) -> None:
    async def check() -> None:
        app = create_app(database)
        async with (
            app.router.lifespan_context(app),
            connected(app) as client,
            httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url=BASE_URL) as rest,
        ):
            for limit, offset, sort, q in product(
                (1, 7, 100), (0, 9, 100_000), ("name", "-name"), (None, "ép", "no-such-item")
            ):
                filters: dict[str, int | str] = {"limit": limit, "offset": offset, "sort": sort}
                if q is not None:
                    filters["q"] = q
                result = await client.call_tool("search_items", {"filters": filters})
                expected = await rest.get("/v1/items", params=filters)
                assert expected.status_code == 200
                assert result.structured_content == expected.json(), filters

    asyncio.run(check())


def test_mcp_searches_return_short_pages_by_default(database: Path) -> None:
    async def check() -> None:
        app = create_app(database)
        async with app.router.lifespan_context(app), connected(app) as client:
            for arguments in ({}, {"filters": {"q": "a"}}):
                page = (await client.call_tool("search_items", arguments)).structured_content
                assert page and len(page["data"]) == page["pagination"]["limit"] == 10
            schemas = [
                str(tool.input_schema)
                for tool in await client.list_tools()
                if tool.name.startswith("search_")
            ]
            assert len(schemas) == len(RESOURCES)
            assert all("'default': 10" in s and "'default': 50" not in s for s in schemas)

    asyncio.run(check())


def test_mcp_errors_say_where_to_find_ids(database: Path) -> None:
    async def check() -> None:
        app = create_app(database)
        async with app.router.lifespan_context(app), connected(app) as client:
            with pytest.raises(ToolError, match=r"class: Unknown value 'Mage'.*search_classes"):
                await client.call_tool("search_abilities", {"filters": {"class": ["Mage"]}})
            with pytest.raises(ToolError, match=r"kind: Unknown value 'x'.*active, passive"):
                await client.call_tool("search_abilities", {"filters": {"kind": ["x"]}})
            with pytest.raises(ToolError, match="search_item_sets"):
                await client.call_tool("get_record", {"resource": "item-sets", "record_id": "x"})

    asyncio.run(check())


def test_mcp_validation_and_missing_record(database: Path) -> None:
    async def check() -> None:
        app = create_app(database)
        async with app.router.lifespan_context(app), connected(app) as client:
            for filters in ({"limit": 0}, {"unknown": True}, {"slot": ["no-such-slot"]}):
                with pytest.raises(ToolError):
                    await client.call_tool("search_items", {"filters": filters})
            with pytest.raises(ToolError, match="No record with id"):
                await client.call_tool("get_record", {"resource": "items", "record_id": "missing"})

            result = await client.call_tool(
                "search_abilities", {"filters": {"class": ["mage"], "limit": 1}}
            )
            assert result.structured_content and result.structured_content["data"]

    asyncio.run(check())


def test_mcp_uses_api_keys_and_shares_rest_quota(database: Path) -> None:
    async def check() -> None:
        oauth = OAuthClient("test", "test")
        settings = Settings(BASE_URL, b"a secret only used for tests here", oauth, oauth, "test")
        store = MemoryStore()
        accounts = Accounts(settings, store, clock=lambda: 1.0)
        accounts.per_minute = Limiter(2, 60, accounts.clock)
        store.save_login("github:7", "Ann", accounts.now())
        key, stored = accounts.create_key("github:7", "agent")
        app = create_app(database, accounts)
        async with app.router.lifespan_context(app):
            for invalid in (None, "invalid"):
                async with connected(app, invalid) as client:
                    with pytest.raises(ToolError, match="401"):
                        await client.call_tool("catalog_info")
            async with (
                connected(app, key) as client,
                httpx2.AsyncClient(
                    transport=httpx2.ASGITransport(app=app), base_url=BASE_URL
                ) as rest,
            ):
                assert (await client.call_tool("catalog_info")).structured_content
                response = await rest.get("/v1", headers={"X-API-Key": key})
                assert response.status_code == 200
                assert response.headers["X-RateLimit-Remaining"] == "0"
                with pytest.raises(ToolError, match=r"429.*Retry"):
                    await client.call_tool("catalog_info")
                assert accounts.revoke_key("github:7", stored.id)
                with pytest.raises(ToolError, match="401"):
                    await client.call_tool("catalog_info")

    asyncio.run(check())


def test_mcp_list_changes_matches_rest(raw: Path, tmp_path: Path) -> None:
    log = tmp_path / "changes.json"
    entry: dict[str, Any] = {"added": [], "changed": [], "removed": []}
    log.write_text(json.dumps([entry | {"downloaded_at": f"2027-01-0{day}"} for day in (1, 3, 2)]))
    db = tmp_path / "changes.sqlite"
    build(raw, db, changes_file=log)

    async def check() -> None:
        app = create_app(db)
        async with (
            app.router.lifespan_context(app),
            connected(app) as client,
            httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url=BASE_URL) as rest,
        ):
            for arguments, params in (
                ({}, {}),
                ({"query": {"limit": 2, "offset": 1}}, {"limit": 2, "offset": 1}),
            ):
                result = await client.call_tool("list_changes", arguments)
                expected = await rest.get("/v1/changes", params=params)
                assert expected.status_code == 200
                assert result.structured_content == expected.json()

    asyncio.run(check())
