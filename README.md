# Mewgenics API

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Code: MIT](https://img.shields.io/badge/code-MIT-green)](LICENSE)
[![Data: CC BY-SA 4.0](https://img.shields.io/badge/data-CC_BY--SA_4.0-lightgrey)](data/README.md)

Read-only HTTP API with structured game data for Mewgenics, taken from the
[Mewgenics Wiki](https://mewgenics.wiki.gg/).

**Status:** you can run the API yourself, without accounts or keys. There is no official public
instance yet; see the [roadmap](#roadmap).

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
uv run uvicorn --factory mewgenics_api.app:create_app
```

`MEWGENICS_DATABASE` changes the path of the database, `data/mewgenics.sqlite` by default. Restart
the API after building the database again.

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

```sh
uv run pytest
uv run ruff check
uv run ruff format --check
uv run mypy
```

[AGENTS.md](AGENTS.md) describes the code layout and the rules for data changes.

## Roadmap

1. Data pipeline (done)
2. Read-only HTTP API with filters and pagination, and a Docker image to host it yourself (done)
3. Accounts and API keys for the official instance
4. Website with interactive documentation
5. Weekly data refresh and deployment

## Licence

The code is under the [MIT licence](LICENSE). The game data belongs to the Mewgenics Wiki
contributors and is under [CC BY-SA 4.0](data/README.md): credit the wiki and share adaptations
under the same licence.

This is an unofficial fan project, not affiliated with the developers of Mewgenics.
