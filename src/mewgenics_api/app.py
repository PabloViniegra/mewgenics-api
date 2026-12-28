"""The HTTP application."""

import os
from importlib.metadata import version
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from mewgenics_api.catalog.router import details, lists
from mewgenics_api.catalog.store import CatalogStore
from mewgenics_api.errors import add_error_handlers

DEFAULT_DATABASE = "data/mewgenics.sqlite"

DESCRIPTION = """
Read-only game data for Mewgenics, taken from the [Mewgenics Wiki](https://mewgenics.wiki.gg/)
and published under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Repeat a filter to match any of its values: `?element=fire&element=ice`. Different filters are
combined, so a record has to match all of them.

Unofficial fan project, not affiliated with the developers of Mewgenics.
"""


def create_app(database: Path | None = None) -> FastAPI:
    app = FastAPI(
        title="Mewgenics API",
        version=version("mewgenics-api"),
        description=DESCRIPTION,
        # Behind a TLS proxy the redirect would point to http://, which browsers block.
        redirect_slashes=False,
    )
    app.state.store = CatalogStore(
        database or Path(os.environ.get("MEWGENICS_DATABASE", DEFAULT_DATABASE))
    )
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])
    add_error_handlers(app)
    app.include_router(lists)
    app.include_router(details)

    @app.get("/health", tags=["service"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
