# Mewgenics API

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Code: MIT](https://img.shields.io/badge/code-MIT-green)](LICENSE)
[![Data: CC BY-SA 4.0](https://img.shields.io/badge/data-CC_BY--SA_4.0-lightgrey)](data/README.md)

Structured game data for Mewgenics, taken from the
[Mewgenics Wiki](https://mewgenics.wiki.gg/), on its way to becoming a public read-only API.

**Status:** the data pipeline works. The HTTP API is not available yet; see the [roadmap](#roadmap).

## What it does

The pipeline downloads the wiki's structured tables, turns their markup into plain text, links
related records and writes a validated SQLite database.

| Resource | Includes |
|---|---|
| `abilities` | Active and passive abilities, base and upgraded, with class, mana cost and power |
| `items` | Rarity, slot, uses, damage and sets |
| `item_sets` | Bonus and member items |
| `classes` | Stat changes and level-up stats |
| `enemies` | Enemies, minibosses and bosses, with their champion version and locations |
| `mutations` | Mutations and birth defects by body part |
| `disorders` | Description and pools |
| `status_effects` | Buffs, debuffs and other effects that the records above refer to |

Records without a name in the wiki are left out.

## Getting started

You need [uv](https://docs.astral.sh/uv/), which also installs Python 3.13 if it is missing.

```sh
git clone https://github.com/PabloViniegra/mewgenics-api.git
cd mewgenics-api
uv sync
uv run mewgenics-ingest build
```

This builds `data/mewgenics.sqlite` from the snapshot included in the repository, without
contacting the wiki. To fetch fresh data, download a new snapshot and build again:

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
2. Read-only HTTP API with filters and pagination, and a Docker image to host it yourself
3. Accounts and API keys for the official instance
4. Website with interactive documentation
5. Weekly data refresh and deployment

## Licence

The code is under the [MIT licence](LICENSE). The game data belongs to the Mewgenics Wiki
contributors and is under [CC BY-SA 4.0](data/README.md): credit the wiki and share adaptations
under the same licence.

This is an unofficial fan project, not affiliated with the developers of Mewgenics.
