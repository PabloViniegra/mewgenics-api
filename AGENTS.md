# Agent guide

Public, read-only API with Mewgenics game data taken from https://mewgenics.wiki.gg/.
The repository contains the data pipeline, the catalog API, the accounts with API keys, the website
and their deployment: each push to `main` that passes CI goes live at https://mewgenics-api.web.app.
Check the code before describing a feature as available.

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
| Run it with accounts | `docker compose -f compose.yaml -f compose.accounts.yaml up --build` |
| Install the website | `pnpm install` in `web/` |
| Run the website | `pnpm dev` in `web/`, with the API running |
| Check the website | `pnpm check`, `pnpm test`, `pnpm build` and `pnpm test:e2e` in `web/` |

The website reads `data/mewgenics.sqlite` when it is built, so run `mewgenics-ingest build` first.

Before handing over a change, tests, `ruff check`, `ruff format --check` and `mypy` must pass. If
you touched `ingest/` or `catalog/`, run `build` too. If you touched `accounts/`, start the Firestore
emulator (see `ci.yml`; it needs Java 25) and run the tests with `FIRESTORE_EMULATOR_HOST` set;
without it they skip Firestore.

## Git workflow

1. Start with `git status --short --branch`. Check the working tree and index with `git diff` and
   `git diff --cached`. Preserve any existing changes outside the task, including staged changes.
2. For work headed to a pull request, branch from an up-to-date `origin/main`. Open the PR
   against `main` when authorized and include what changed and how you verified it.
3. This repository authorizes agents to commit and push changes within the task's scope without
   asking for separate permission unless the user directs otherwise. Run the relevant checks in
   [Commands](#commands), stage only the intended paths or hunks and review the staged diff. Use
   Conventional Commits without AI attribution. Keep Git hooks enabled and follow
   `~/.codex/references/ponytail-precommit.md` before committing or pushing.
4. Never force-push. GitHub blocks deletion and force pushes on `main`. Updates to `main` can
   deploy to production. The weekly data refresh pushes its snapshot directly to `main` and invokes
   the deployment workflow itself.

Keep the generated SQLite database, secrets, `.env` files, and personal data out of commits.

## Layout

- `src/mewgenics_api/app.py`: creates the FastAPI application.
- `src/mewgenics_api/errors.py`: the single error shape of the API.
- `src/mewgenics_api/docs.py`: the `/docs` page, with a pinned Swagger UI.
- `src/mewgenics_api/catalog/models.py`: public shape of the data, shared by the build and the API. The
  text under each field is its documentation in OpenAPI and on the website.
- `src/mewgenics_api/catalog/filters.py`: query parameters of each list endpoint.
- `src/mewgenics_api/catalog/store.py`: read-only queries on the database.
- `src/mewgenics_api/catalog/router.py`: the `/v1` endpoints.
- `src/mewgenics_api/accounts/settings.py`: environment variables; accounts are off by default.
- `src/mewgenics_api/accounts/router.py`: the `/auth` endpoints and the key check of `/v1`.
- `src/mewgenics_api/accounts/service.py`: keys and limits of the running application.
- `src/mewgenics_api/accounts/oauth.py`: sign-in with GitHub and Discord.
- `src/mewgenics_api/accounts/tokens.py`: signed cookies and API keys.
- `src/mewgenics_api/accounts/limits.py`: limits per minute and per day.
- `src/mewgenics_api/accounts/store.py` and `firestore.py`: storage contract and its Firestore version.
- `src/mewgenics_api/ingest/wiki.py`: downloads the wiki tables into `data/raw/`.
- `src/mewgenics_api/ingest/markup.py`: wiki HTML and wikitext to plain text.
- `src/mewgenics_api/ingest/values.py`: numbers, stat modifiers, slugs and ids.
- `src/mewgenics_api/ingest/normalize.py`: raw tables to linked records.
- `src/mewgenics_api/ingest/validate.py`: checks that block a bad build.
- `src/mewgenics_api/ingest/changes.py`: log of what each refresh changed, in `data/changes.json`.
- `src/mewgenics_api/ingest/build.py`: writes `data/mewgenics.sqlite`.
- `web/src/pages/`: Astro pages; `web/src/layouts/` and `web/src/components/` hold their parts.
- `web/src/styles/`: design tokens, base styles and the ink borders.
- `web/src/data/catalog.ts`: counts and example responses taken from the database.
- `web/src/data/resources.ts`: filters, pockets and texts of each resource page.
- `web/src/data/fields.ts`: fields of each record, from the JSON Schema that the build stores.
- `web/src/scripts/`: what runs in the browser: the request panel and the account page.
- `web/e2e/`: browser tests of the built website, with the API simulated.
- `firebase.json`: what the website serves, its security headers and what it passes to the API.
- `.github/workflows/`: `ci.yml` checks and calls `deploy.yml`; `refresh.yml` updates the data weekly.
- `docs/deployment.md`: how the official instance is set up on Google Cloud.
- `tests/data/snapshot.zip`: fixed copy of the wiki data, so a refresh cannot break the tests.

## Data rules

- Every record has a name. Rows without one are left out of the database.
- Never invent or fill in game data. Unknown values stay `null`; corrections belong in the wiki.
- Published ids are part of the public contract. Do not change how they are generated without
  saying so explicitly. `build` stops when one disappears; use `--allow-removed` only after finding
  out why. CI compares with the published version, so record the removal with `--record-changes`.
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

## Account rules

- Without `MEWGENICS_ACCOUNTS=true` the API must work with no accounts, keys or Firestore.
- Store only the provider id, the name, a random session value and key hashes. Never store or log
  emails, access tokens or whole keys.
- Requests that change something need the session cookie and the `Origin` of the website.
- The cookie must be called `__session`: Firebase Hosting drops any other.
- Limits live in memory, so the service runs as one instance. Every new Firestore read or write per
  request counts against its free quota.
- `tests/memory_store.py` and `accounts/firestore.py` must pass the same tests.

## Website rules

- Read `DESIGN.md` before changing how something looks, and `PRODUCT.md` before adding a page.
- Styles are CSS Modules, one per component, with the values of `web/src/styles/tokens.css`. When a
  token changes, update `DESIGN.md` and `.impeccable/design.json` too.
- A new filter in the API needs its entry in `web/src/data/resources.ts`.
- The pages have no inline scripts: the Content-Security-Policy of `firebase.json` refuses them. It
  also names the version of Swagger UI and the hash of the script in `docs.py`.
- Do not use art, logos or typefaces from the game: there is no confirmed permission.

## Working rules

- Python 3.13, strict typing, simple code. Prefer the standard library to a new dependency.
- Keep changes to what was asked. No speculative features or unrelated cleanup.
- Comment only a reason that the code cannot show.
- Cover behaviour changes with a test, using real wiki samples for parsing.
- Tests must not use the network. Run `download` only when fresh data is needed, and keep its
  delays between requests: the wiki is a community service.
- Do not edit `data/raw/` or `data/changes.json` by hand.

## Licences

Code is MIT. Game data is CC BY-SA 4.0: keep the wiki attribution wherever the data is published.
