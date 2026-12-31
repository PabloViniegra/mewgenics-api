# Game data

The files in `raw/` are structured tables downloaded from the
[Mewgenics Wiki](https://mewgenics.wiki.gg/), written by its contributors and licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). They are not covered by the MIT
licence of the code. Anything built from them, including `mewgenics.sqlite`, carries the same
CC BY-SA 4.0 licence; the build cleans, filters and restructures the original data.

The fixed copy that the tests use, `tests/data/snapshot.zip`, is under the same licence.

`changes.json` lists the records that each refresh added, changed or removed. It comes from the same
tables and has the same licence.

Do not edit these files by hand: `uv run mewgenics-ingest download` replaces the
tables and `build --record-changes` adds to the log. Corrections
belong in the wiki.
