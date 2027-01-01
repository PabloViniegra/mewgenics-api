<p align="center">
  <img src="web/public/favicon.svg" width="220" alt="Mewgenics API logo: the head of a lavender cat with a single yellow eye and one tooth">
</p>

# Mewgenics API

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Code: MIT](https://img.shields.io/badge/code-MIT-green)](LICENSE)
[![Data: CC BY-SA 4.0](https://img.shields.io/badge/data-CC_BY--SA_4.0-lightgrey)](data/README.md)

Read-only HTTP API with structured game data for Mewgenics, taken from the
[Mewgenics Wiki](https://mewgenics.wiki.gg/).

**Use it:** the public instance is at <https://mewgenics-api.web.app>. Sign in there with GitHub or
Discord to create a free API key, or run the API yourself, without accounts or keys.

## Run it

With [Docker](https://docs.docker.com/get-started/get-docker/):

```sh
git clone https://github.com/PabloViniegra/mewgenics-api.git
cd mewgenics-api
docker compose up --build
```

Then open <http://localhost:8000/docs> for the interactive documentation, or try:

```sh
curl "http://localhost:8000/v1/abilities?class=mage&mana_cost_max=3"
```

## Endpoints

Each resource has a list, `/v1/<resource>`, and a detail, `/v1/<resource>/<id>`. `/v1` returns the
data source, licence, date and number of records.

| Resource | Includes |
|---|---|
| `abilities` | Active and passive abilities, base and upgraded, with class, mana cost and power |
| `items` | Rarity, slot, uses, damage and sets |
| `item-sets` | Bonus and member items |
| `classes` | Stat changes and level-up stats |
| `enemies` | Enemies, minibosses and bosses, with their champion version and locations |
| `mutations` | Mutations and birth defects by body part |
| `disorders` | Description and pools |
| `status-effects` | Buffs, debuffs and other effects that the records above refer to |

Records without a name in the wiki are left out.

`/v1/changes` lists what each refresh of the data added, changed or removed, the latest first. It
accepts `limit` (1 to 100, 10 by default) and `offset`.

Lists accept:

- `limit` (1 to 100, 50 by default) and `offset`. The response has `data` and `pagination`, with the
  `total` number of matches.
- `sort`: `name` or `-name`; also `mana_cost` for abilities and `health` for enemies.
- `q`: text in the name, ignoring case and accents.
- Filters of each resource, such as `rarity=rare` or `status_effect=stun`. Repeat one to match any
  of its values; different filters are combined. `/docs` lists them all.

For abilities, `type`, `power_type`, `element` and mana cost filters look at the base version only;
`status_effect` also covers the upgraded one.

Unknown parameters or values, and repeated `limit`, `offset`, `sort`, `q`, number or true/false
parameters, return a 422 error that names the field. For filters with a short set of values, it also
lists the allowed ones:

```json
{
  "error": {
    "code": "unprocessable_content",
    "message": "Invalid request parameters",
    "details": [
      {"field": "kind", "message": "Unknown value 'curse'", "allowed": ["birth-defect", "mutation"]}
    ]
  }
}
```

## Run it without Docker

You need [uv](https://docs.astral.sh/uv/), which also installs Python 3.13 if it is missing.

```sh
uv sync
uv run mewgenics-ingest build
uv run uvicorn --no-access-log --factory mewgenics_api.app:create_app
```

`MEWGENICS_DATABASE` changes the path of the database, `data/mewgenics.sqlite` by default. Restart
the API after building the database again.

## MCP for AI agents

Connect a Streamable HTTP MCP client to `http://127.0.0.1:8000/mcp` locally or to
`https://mewgenics-api.web.app/mcp` after deployment.

- Use `search_*` to browse the eight catalog resources. Pass an optional `filters` object with
  the same fields as the corresponding REST endpoint. Use arrays for repeatable filters and
  `limit` and `offset` for pagination. `limit` is 10 by default here, to keep the answers short.
- Use `get_record` with the resource path segment from the [endpoint list](#endpoints) and the
  exact `record_id` from a search result.
- Use `catalog_info` for the Mewgenics Wiki source, CC BY-SA 4.0 license, snapshot date and counts.
- Use `list_changes` for what each weekly wiki refresh added, changed or removed, the latest first.

Try a local instance with accounts disabled.

```sh
uv run fastmcp list http://127.0.0.1:8000/mcp
uv run fastmcp call http://127.0.0.1:8000/mcp search_items --input-json '{"filters":{"q":"barbed","limit":1}}'
```

With accounts enabled, tool discovery is public and tool calls require the same `X-API-Key`
header as REST. Both transports share the key's quota. For Codex, add this to its `config.toml`
and set `MEWGENICS_API_KEY` in the environment that starts Codex.

```toml
[mcp_servers.mewgenics]
url = "https://mewgenics-api.web.app/mcp"
env_http_headers = { "X-API-Key" = "MEWGENICS_API_KEY" }
```

## Accounts and API keys

They are off by default, and a copy for yourself does not need them. When they are on, every `/v1`
request needs a key in the `X-API-Key` header:

- Users sign in with GitHub or Discord at `/auth/github/login` or `/auth/discord/login`.
- Sessions last 7 days. Logging out ends them in every browser and does not affect the keys.
- Each account can have 3 keys. A key is shown once; only its hash is stored.
- Each key allows 60 requests per minute and 5,000 per UTC day. Responses say what is left in the
  `X-RateLimit-*` headers, and a 429 says when to retry in `Retry-After`. Replacing a key does not
  reset its limits.
- The account stores the id and name from the provider and a random session value, never the email.
  Users can delete it, which revokes its keys. The daily request counters keep only that id;
  Firestore deletes them, usually within a day after they expire at midnight UTC.

To try it, register an OAuth application in [GitHub](https://github.com/settings/applications/new)
and in [Discord](https://discord.com/developers/applications). Their callback addresses are
`http://localhost:4321/auth/github/callback` and `http://localhost:4321/auth/discord/callback`. Copy
`.env.example` to `.env`, fill it in with `MEWGENICS_PUBLIC_URL=http://localhost:4321`, and run:

```sh
docker compose -f compose.yaml -f compose.accounts.yaml up --build
```

This uses the Firestore emulator. Then [run the website](#website) and sign in at
<http://localhost:4321/account>.

To use a real Firestore database, set the variables of [.env.example](.env.example),
`MEWGENICS_ACCOUNTS=true` and `GOOGLE_CLOUD_PROJECT`, and add a
[TTL policy](https://firebase.google.com/docs/firestore/ttl) on the `expires_at` field of the `usage`
collection. Run a single instance: the limits are counted in its memory.

## Website

The website in `web/` explains the API, writes requests with the filters of each resource and lets
users manage their keys. You need [Node.js](https://nodejs.org/) 24 and [pnpm](https://pnpm.io/).
Its counts and examples come from the database, so build that first:

```sh
uv run mewgenics-ingest build
cd web
pnpm install
pnpm dev
```

Open <http://localhost:4321>. To run requests from its pages, keep the API running on port 8000.

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.png">
  <img src="docs/images/architecture.png" alt="Architecture of the public instance. Firebase Hosting serves the website and passes API requests to FastAPI on Cloud Run, which reads the game data from SQLite, the accounts from Firestore and its secrets from Secret Manager. GitHub Actions deploys each push to main and refreshes the wiki data every week.">
</picture>

This is the public instance. The game data travels inside the Docker image, so the API never queries
the wiki. A copy run with Docker, without accounts, only needs FastAPI and SQLite.
[docs/deployment.md](docs/deployment.md) has the details.

## Game data

`mewgenics-ingest build` creates `data/mewgenics.sqlite` from the snapshot included in the
repository, without contacting the wiki. To fetch fresh data, download a new snapshot and build
again:

```sh
uv run mewgenics-ingest download
uv run mewgenics-ingest build
```

If the new data fails validation, `build` reports why and keeps the previous database. It also
stops when a resource loses more than 5% of its records; use `build --allow-shrink` if the drop is
legitimate.

Published ids are part of the API, so `build` also stops when one disappears. Find out why in the
wiki, then accept each one with `--allow-removed`, such as `--allow-removed items/a-snack`. A drop of
more than 5% needs `--allow-shrink` too. Ids that `data/changes.json` already lists as removed since
the previous build need nothing. CI makes the same check against the published version.

`build --record-changes` adds the differences with the previous database to `data/changes.json`. The
weekly refresh uses it. Use it too when a change in the code removes or renames ids.

## Using the database

Each row of `records` holds a complete JSON document. `facets` holds the values to filter by.
This query lists mage abilities that cost 3 mana or less:

```sql
SELECT r.name, r.document
FROM records AS r
JOIN facets AS c ON c.resource = r.resource AND c.id = r.id AND c.key = 'class'
JOIN facets AS m ON m.resource = r.resource AND m.id = r.id AND m.key = 'mana_cost_min'
WHERE r.resource = 'abilities' AND c.value = 'mage' AND m.value <= 3
ORDER BY r.name;
```

## Development

Open pull requests against `main` and use Conventional Commits. Include what changed and how
you verified it. Report bugs through [GitHub Issues](https://github.com/PabloViniegra/mewgenics-api/issues)
and follow the [security policy](SECURITY.md) for vulnerabilities.

```sh
uv run pytest
uv run ruff check
uv run ruff format --check
uv run mypy
```

For the website, run `pnpm check`, `pnpm test`, `pnpm build` and `pnpm test:e2e` in `web/`. The last
one tests the built pages in a browser, which `pnpm exec playwright install chromium` downloads.

The tests of the Firestore storage are skipped unless `FIRESTORE_EMULATOR_HOST` points to an
emulator; CI always runs them.

[AGENTS.md](AGENTS.md) describes the code layout and the rules for data changes.
[docs/deployment.md](docs/deployment.md) explains how to run an instance with accounts and a website on
Google Cloud.

## Roadmap

1. Data pipeline (done)
2. Read-only HTTP API with filters and pagination, and a Docker image to host it yourself (done)
3. Accounts and API keys for the official instance (done)
4. Website with interactive documentation (done)
5. Weekly data refresh and deployment (done)

## Licence

The code is under the [MIT licence](LICENSE). The game data belongs to the Mewgenics Wiki
contributors and is under [CC BY-SA 4.0](data/README.md): credit the wiki and share adaptations
under the same licence.

This is an unofficial fan project, not affiliated with the developers of Mewgenics.
