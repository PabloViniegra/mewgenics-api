# Agent guide

Public, read-only API with Mewgenics game data taken from https://mewgenics.wiki.gg/.
Today the repository contains the data pipeline and the catalog API. Accounts, API keys, the website
and the deployment do not exist yet. Check the code before describing a feature as available.

## Commands

| Task | Command |
|---|---|
| Install | `uv sync` |
| Test | `uv run pytest` |
| One test file | `uv run pytest tests/test_values.py` |
| Lint and format | `uv run ruff check` and `uv run ruff format` |
| Types | `uv run mypy` |
| Refresh the wiki snapshot | `uv run mewgenics-ingest download` |
| Validate and build the database | `uv run mewgenics-ingest build` |
| Run the API | `uv run uvicorn --factory mewgenics_api.app:create_app --reload` |
| Run the container | `docker compose up --build` |

Before handing over a change, tests, `ruff check`, `ruff format --check` and `mypy` must pass. If
you touched `ingest/` or `catalog/`, run `build` too.

## Layout

- `src/mewgenics_api/app.py`: creates the FastAPI application.
- `src/mewgenics_api/errors.py`: the single error shape of the API.
- `src/mewgenics_api/catalog/models.py`: public shape of the data, shared by the build and the API.
- `src/mewgenics_api/catalog/filters.py`: query parameters of each list endpoint.
- `src/mewgenics_api/catalog/store.py`: read-only queries on the database.
- `src/mewgenics_api/catalog/router.py`: the `/v1` endpoints.
- `src/mewgenics_api/ingest/wiki.py`: downloads the wiki tables into `data/raw/`.
- `src/mewgenics_api/ingest/markup.py`: wiki HTML and wikitext to plain text.
- `src/mewgenics_api/ingest/values.py`: numbers, stat modifiers, slugs and ids.
- `src/mewgenics_api/ingest/normalize.py`: raw tables to linked records.
- `src/mewgenics_api/ingest/validate.py`: checks that block a bad build.
- `src/mewgenics_api/ingest/build.py`: writes `data/mewgenics.sqlite`.

## Data rules

- Every record has a name. Rows without one are left out of the database.
- Never invent or fill in game data. Unknown values stay `null`; corrections belong in the wiki.
- Published ids are part of the public contract. Do not change how they are generated without
  saying so explicitly.
- Wiki pages ending in `/beta` are drafts and are excluded.
- Unexpected input raises `DataError`. Do not skip it silently or loosen a validation limit to make
  a build pass; find out what changed in the wiki first.
- The same snapshot must always produce the same database.
- The database is read-only at runtime, and the API must never query the wiki.
- Out of scope for v1: events, chapters, weather, tiles, achievements, music, familiars, images,
  translations and GraphQL.

## API rules

- Paths, parameters and response fields under `/v1` are a public contract. Adding is fine; removing
  or renaming needs explicit approval.
- A new filter needs a facet in `ingest/build.py` with the same name. Raise `SCHEMA_VERSION` when
  the models or the tables change shape.
- Handlers are plain `def`: SQLite calls block, so they must run outside the event loop.
- Reject unknown parameters and values with the common error shape; never ignore them.

## Working rules

- Python 3.13, strict typing, simple code. Prefer the standard library to a new dependency.
- Keep changes to what was asked. No speculative features or unrelated cleanup.
- Comment only a reason that the code cannot show.
- Cover behaviour changes with a test, using real wiki samples for parsing.
- Tests must not use the network. Run `download` only when fresh data is needed, and keep its
  delays between requests: the wiki is a community service.
- Do not edit `data/raw/` by hand or commit the SQLite file.
- Never commit secrets, `.env` files or personal data.
- Commit or push only when asked. Use Conventional Commits, without AI attribution, and never
  bypass hooks or force-push.

## Licences

Code is MIT. Game data is CC BY-SA 4.0: keep the wiki attribution wherever the data is published.
