"""The HTTP application."""

import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from importlib.metadata import version
from pathlib import Path

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from mewgenics_api.accounts.router import KEY_ERRORS, KEY_HEADER, LIMIT_HEADERS, require_key
from mewgenics_api.accounts.router import router as account_router
from mewgenics_api.accounts.service import Accounts, accounts_from_env
from mewgenics_api.catalog.mcp import add_catalog_tools
from mewgenics_api.catalog.router import details, lists
from mewgenics_api.catalog.store import CatalogStore
from mewgenics_api.docs import router as docs_router
from mewgenics_api.errors import add_error_handlers, body_too_large

DEFAULT_DATABASE = "data/mewgenics.sqlite"

DESCRIPTION = """
Read-only game data for Mewgenics, taken from the [Mewgenics Wiki](https://mewgenics.wiki.gg/)
and published under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Repeat a filter to match any of its values: `?element=fire&element=ice`. Different filters are
combined, so a record has to match all of them.

Unofficial fan project, not affiliated with the developers of Mewgenics.
"""


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    app.state.store.close()
    if app.state.accounts:
        app.state.accounts.close()


async def _limit_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    # Starlette can send a plain-text 413 before our exception handlers run.
    if response.status_code == 413:
        return body_too_large()
    response.headers.update(getattr(request.state, "limit_headers", {}))
    return response


def create_app(database: Path | None = None, accounts: Accounts | None = None) -> FastAPI:
    """Without `accounts`, the environment decides whether the instance has them."""
    accounts = accounts or accounts_from_env()
    app = FastAPI(
        title="Mewgenics API",
        version=version("mewgenics-api"),
        description=DESCRIPTION,
        # Behind a TLS proxy the redirect would point to http://, which browsers block.
        redirect_slashes=False,
        docs_url=None,
        redoc_url=None,
        lifespan=_lifespan,
    )
    store = CatalogStore(database or Path(os.environ.get("MEWGENICS_DATABASE", DEFAULT_DATABASE)))
    app.state.store = store
    app.state.accounts = accounts
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET"],
        allow_headers=[KEY_HEADER],
        expose_headers=LIMIT_HEADERS,
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=6)
    add_error_handlers(app)
    app.include_router(docs_router)
    if accounts:
        app.middleware("http")(_limit_headers)
        app.include_router(account_router)
        app.include_router(lists, dependencies=[Depends(require_key)], responses=KEY_ERRORS)
        app.include_router(details, dependencies=[Depends(require_key)], responses=KEY_ERRORS)
    else:
        app.include_router(lists)
        app.include_router(details)
    add_catalog_tools(app, store, accounts)

    @app.get("/health", tags=["service"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
