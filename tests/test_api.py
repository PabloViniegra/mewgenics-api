import re
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from mewgenics_api.app import create_app
from mewgenics_api.catalog.models import (
    Ability,
    CharacterClass,
    Disorder,
    Enemy,
    Item,
    ItemSet,
    Mutation,
    Resource,
    StatusEffect,
)
from mewgenics_api.catalog.router import Page
from mewgenics_api.catalog.store import CatalogStore

RESOURCES: dict[str, type[Resource]] = {
    "abilities": Ability,
    "items": Item,
    "item-sets": ItemSet,
    "classes": CharacterClass,
    "enemies": Enemy,
    "mutations": Mutation,
    "disorders": Disorder,
    "status-effects": StatusEffect,
}


@pytest.fixture(scope="module")
def client(database: Path) -> TestClient:
    return TestClient(create_app(database), raise_server_exceptions=False)


def get(client: TestClient, path: str, status: int = 200) -> Any:
    response = client.get(path)
    assert response.status_code == status, response.text
    return response.json()


def ids(client: TestClient, path: str) -> list[str]:
    return [record["id"] for record in get(client, path)["data"]]


@pytest.mark.parametrize(("path", "model"), RESOURCES.items())
def test_every_resource_has_list_and_detail(
    client: TestClient, path: str, model: type[Resource]
) -> None:
    page = get(client, f"/v1/{path}?limit=3")
    records = TypeAdapter(list[model]).validate_python(page["data"])  # type: ignore[valid-type]
    assert len(records) == 3
    assert page["pagination"]["limit"] == 3 and page["pagination"]["offset"] == 0
    assert get(client, f"/v1/{path}/{page['data'][0]['id']}") == page["data"][0]


def test_info_credits_the_wiki(client: TestClient) -> None:
    info = get(client, "/v1")
    assert info["source"] == "https://mewgenics.wiki.gg/"
    assert info["license"] == "CC BY-SA 4.0"
    assert info["resources"]["classes"] == 14


def test_pages_cover_every_record_once(client: TestClient) -> None:
    pages = [ids(client, f"/v1/items?limit=100&offset={offset}") for offset in range(0, 1200, 100)]
    found = [record for page in pages for record in page]
    total = get(client, "/v1/items")["pagination"]["total"]
    assert len(found) == len(set(found)) == total
    assert ids(client, "/v1/items?offset=100000") == []


def test_filters_are_combined(client: TestClient) -> None:
    page = get(client, "/v1/abilities?class=mage&mana_cost_max=3&limit=100")
    abilities = Page[Ability].model_validate(page).data
    assert abilities
    for ability in abilities:
        assert ability.character_class.id == "mage"
        assert ability.mana_cost is not None and (ability.mana_cost.min or 0) <= 3


def test_repeated_filter_matches_any_value(client: TestClient) -> None:
    def total(query: str) -> int:
        count: int = get(client, f"/v1/items?{query}")["pagination"]["total"]
        return count

    both = total("rarity=rare&rarity=very-rare")
    assert both == total("rarity=rare") + total("rarity=very-rare") > 0


def test_booleans(client: TestClient) -> None:
    cursed = get(client, "/v1/items?cursed=true&limit=100")
    others = get(client, "/v1/items?cursed=false")
    assert cursed["data"] and all(item["cursed"] for item in cursed["data"])
    every = get(client, "/v1/items")["pagination"]["total"]
    assert cursed["pagination"]["total"] + others["pagination"]["total"] == every


def test_ranges_overlap_the_bounds(client: TestClient) -> None:
    # Birthwort has 18-24 health.
    query = "/v1/enemies?q=birthwort"
    assert ids(client, f"{query}&health_min=24&health_max=30") == ["birthwort"]
    assert ids(client, f"{query}&health_min=10&health_max=18") == ["birthwort"]
    assert ids(client, f"{query}&health_min=25") == []
    assert ids(client, f"{query}&health_max=17") == []


def test_location_includes_enemies_found_everywhere(client: TestClient) -> None:
    page = get(client, "/v1/enemies?location=the-lab&limit=100")
    locations = [{place["id"] for place in enemy["locations"]} for enemy in page["data"]]
    assert all(found & {"the-lab", "all"} for found in locations)
    assert {"all"} in locations and any("the-lab" in found for found in locations)


@pytest.mark.parametrize("text", ["fotus", "FÖTUS"])
def test_name_search_ignores_case_and_accents(client: TestClient, text: str) -> None:
    names = [enemy["name"] for enemy in get(client, f"/v1/enemies?q={text}")["data"]]
    assert "Der Fötus" in names


def test_name_search_has_no_wildcards(client: TestClient) -> None:
    assert ids(client, "/v1/items?q=%25") == []


def test_sort(client: TestClient) -> None:
    names = [item["name"].lower() for item in get(client, "/v1/classes?sort=-name")["data"]]
    assert names == sorted(names, reverse=True)
    strongest = get(client, "/v1/enemies?sort=-health&limit=5")["data"]
    health = [enemy["health"]["max"] for enemy in strongest]
    assert health == sorted(health, reverse=True) and health[0] == 1000
    last = get(client, "/v1/enemies?sort=health&limit=1&offset=350")["data"][0]
    assert last["health"] is None or last["health"]["min"] is None


@pytest.mark.parametrize(
    ("path", "field"), [("abilities", "name"), ("enemies", "health"), ("abilities", "mana_cost")]
)
@pytest.mark.parametrize("descending", [False, True])
def test_whole_order(client: TestClient, path: str, field: str, descending: bool) -> None:
    sort = f"-{field}" if descending else field
    found: list[dict[str, Any]] = []
    while page := get(client, f"/v1/{path}?sort={sort}&limit=100&offset={len(found)}")["data"]:
        found += page

    def name(record: dict[str, Any]) -> str:
        return "".join(char.lower() if char.isascii() else char for char in record["name"])

    def amount(record: dict[str, Any]) -> int | None:
        value: int | None = (record[field] or {}).get("max" if descending else "min")
        return value

    expected = sorted(found, key=lambda record: record["id"])
    if field == "name":
        expected.sort(key=name, reverse=descending)
    else:
        expected.sort(key=name)
        expected.sort(key=lambda record: amount(record) or 0, reverse=descending)
        expected.sort(key=lambda record: amount(record) is None)
    assert [record["id"] for record in found] == [record["id"] for record in expected]


def test_unknown_value_lists_the_allowed_ones(client: TestClient) -> None:
    error = get(client, "/v1/items?rarity=legendary", 422)["error"]
    assert error["details"][0]["field"] == "rarity"
    assert "very-rare" in error["details"][0]["allowed"]


def test_known_reference_without_matches_is_an_empty_page(client: TestClient) -> None:
    effects = [effect["id"] for effect in get(client, "/v1/status-effects?limit=100")["data"]]
    totals = [
        get(client, f"/v1/disorders?status_effect={effect}")["pagination"]["total"]
        for effect in effects
    ]
    assert 0 in totals and any(totals)
    error = get(client, "/v1/disorders?status_effect=nope", 422)["error"]
    assert error["details"][0]["allowed"] == []


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("limit=0", "limit"),
        ("limit=101", "limit"),
        ("offset=-1", "offset"),
        ("offset=99999999999999999999999", "offset"),
        ("mana_cost_max=99999999999999999999999", "mana_cost_max"),
        ("mana_cost_max=three", "mana_cost_max"),
        ("sort=health", "sort"),
        ("colour=red", "colour"),
        ("character_class=mage", "character_class"),
        ("q=", "q"),
        ("q=%CC%81", "q"),
        (f"q={'a' * 101}", "q"),
        ("&".join(["class=mage"] * 21), "class"),
        ("limit=1&limit=2", "limit"),
        ("unused=true&unused=false", "unused"),
    ],
)
def test_invalid_parameters_are_rejected(client: TestClient, query: str, field: str) -> None:
    error = get(client, f"/v1/abilities?{query}", 422)["error"]
    assert error["code"] == "unprocessable_content"
    assert error["details"][0]["field"] == field


@pytest.mark.parametrize("path", ["/v1", "/v1/items/rune-of-perthro"])
def test_parameters_are_rejected_where_there_are_none(client: TestClient, path: str) -> None:
    assert get(client, f"{path}?x=1", 422)["error"]["details"][0]["field"] == "x"


@pytest.mark.parametrize(
    "path", ["/v1/items/", "/v1/items/nope", "/v1/items/%27%20OR%201=1", "/v1/nope"]
)
def test_missing_records_and_routes_share_the_error_shape(client: TestClient, path: str) -> None:
    assert get(client, path, 404)["error"]["code"] == "not_found"


def test_only_reads_are_allowed(client: TestClient) -> None:
    response = client.post("/v1/items", json={})
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"
    assert response.headers["allow"] == "GET, HEAD"


def test_browsers_can_call_it_from_any_site(client: TestClient) -> None:
    response = client.get("/v1/classes", headers={"Origin": "https://example.com"})
    assert response.headers["access-control-allow-origin"] == "*"


def test_unexpected_failures_keep_the_error_shape(database: Path) -> None:
    app = create_app(database)

    @app.get("/broken")
    def broken() -> None:
        raise ValueError("private detail")

    response = TestClient(app, raise_server_exceptions=False).get("/broken")
    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == "*"
    assert response.json()["error"]["code"] == "internal_server_error"
    assert "private detail" not in response.text


def test_health_and_database_from_the_environment(
    database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MEWGENICS_DATABASE", str(database))
    assert get(TestClient(create_app()), "/health") == {"status": "ok"}
    monkeypatch.setenv("MEWGENICS_DATABASE", "missing.sqlite")
    with pytest.raises(FileNotFoundError, match=r"missing\.sqlite"):
        create_app()


def test_openapi_documents_filters_and_errors(client: TestClient) -> None:
    schema = get(client, "/openapi.json")
    operation = schema["paths"]["/v1/abilities"]["get"]
    assert {"class", "mana_cost_max", "limit"} <= {p["name"] for p in operation["parameters"]}
    assert "ErrorResponse" in str(operation["responses"]["422"])


def test_docs_only_run_the_pinned_files(client: TestClient) -> None:
    page = client.get("/docs").text
    tags = re.findall(r"<(?:script|link)[^>]+https://[^>]+>", page)
    assert len(tags) == 2
    for tag in tags:
        assert re.search(r"swagger-ui-dist@\d+\.\d+\.\d+/", tag)
        assert 'integrity="sha384-' in tag and 'crossorigin="anonymous"' in tag
    assert client.get("/redoc").status_code == 404


def test_long_responses_are_compressed(client: TestClient) -> None:
    assert client.get("/v1/abilities").headers["content-encoding"] == "gzip"
    plain = client.get("/v1/abilities", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in plain.headers


@pytest.mark.parametrize("path", ["/v1/items/missing", "/v1/items?bad=1", "/nothing"])
def test_errors_are_not_cached(client: TestClient, path: str) -> None:
    assert client.get(path).headers["cache-control"] == "no-store"


def test_missing_database_says_how_to_create_it(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="mewgenics-ingest build"):
        CatalogStore(tmp_path / "missing.sqlite")


def test_database_from_another_version_is_rejected(database: Path, tmp_path: Path) -> None:
    old = tmp_path / "old.sqlite"
    old.write_bytes(database.read_bytes())
    with closing(sqlite3.connect(old)) as connection, connection:
        connection.execute("UPDATE metadata SET value = '0' WHERE key = 'schema_version'")
    with pytest.raises(RuntimeError, match="schema version"):
        CatalogStore(old)


def test_empty_text_search_still_validates_facets(client: TestClient) -> None:
    error = get(client, "/v1/abilities?q=zzzzzz&element=not-an-element", status=422)
    assert error["error"]["code"] == "unprocessable_content"


def test_store_reuses_and_closes_pooled_connections(database: Path) -> None:
    store = CatalogStore(database)
    for _ in range(3):
        thread = threading.Thread(target=store.get, args=("classes", "fighter"))
        thread.start()
        thread.join()
    assert store._pool.qsize() == 1
    pooled = store._pool.get_nowait()
    store._pool.put_nowait(pooled)
    store.close()
    assert store._pool.empty()
    with pytest.raises(sqlite3.ProgrammingError):
        pooled.execute("SELECT 1")
    assert store.get("classes", "fighter") is not None
    store.close()
