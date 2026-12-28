# Game data

The files in `raw/` are structured tables downloaded from the
[Mewgenics Wiki](https://mewgenics.wiki.gg/), written by its contributors and licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). They are not covered by the MIT
licence of the code. Anything built from them, including `mewgenics.sqlite`, carries the same
CC BY-SA 4.0 licence; the build cleans, filters and restructures the original data.

Do not edit these files by hand: `uv run mewgenics-ingest download` replaces them. Corrections
belong in the wiki.
