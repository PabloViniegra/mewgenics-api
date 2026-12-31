import json
import re
from pathlib import Path

from mewgenics_api.app import create_app
from mewgenics_api.catalog.store import CatalogStore

RESOURCES = Path(__file__).parent.parent / "web" / "src" / "data" / "resources.ts"
COMMON = {"q", "sort", "limit", "offset"}


def test_the_website_documents_every_filter(database: Path) -> None:
    documented = {}
    for page in re.split(r'\n\s+slug: "', RESOURCES.read_text(encoding="utf-8"))[1:]:
        slug = page.partition('"')[0]
        own = re.findall(r'\b(?:choices|ids)\("\w+", "(\w+)"', page)
        own += re.findall(r'\b(?:flag|bound)\("(\w+)"', page)
        documented[slug] = COMMON | set(own)

    paths = create_app(database).openapi()["paths"]
    accepted = {
        path.removeprefix("/v1/"): {
            parameter["name"] for parameter in operation["get"]["parameters"]
        }
        for path, operation in paths.items()
        if path.startswith("/v1/") and "{" not in path and path != "/v1/changes"
    }
    assert documented == accepted


def test_the_website_can_describe_every_field(database: Path) -> None:
    store = CatalogStore(database)
    schemas = json.loads(store.metadata["json_schemas"])
    assert schemas.keys() == store.counts.keys()
    for schema in schemas.values():
        for model in (schema, *schema.get("$defs", {}).values()):
            missing = [
                name for name, field in model["properties"].items() if "description" not in field
            ]
            assert not missing
