"""Command line for refreshing the game data."""

import argparse
import sys
from pathlib import Path

from mewgenics_api.ingest.build import build
from mewgenics_api.ingest.validate import ValidationFailed
from mewgenics_api.ingest.values import DataError
from mewgenics_api.ingest.wiki import WikiError, download

MAX_REPORTED_PROBLEMS = 50


def main() -> None:
    parser = argparse.ArgumentParser(prog="mewgenics-ingest", description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"), help="raw snapshot folder")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("download", help="download the wiki tables into the raw snapshot")
    build_command = commands.add_parser("build", help="validate the snapshot and build SQLite")
    build_command.add_argument("--database", type=Path, default=Path("data/mewgenics.sqlite"))
    build_command.add_argument(
        "--allow-shrink", action="store_true", help="accept far fewer records than the last build"
    )
    arguments = parser.parse_args()
    try:
        if arguments.command == "download":
            download(arguments.raw)
        else:
            counts = build(arguments.raw, arguments.database, allow_shrink=arguments.allow_shrink)
            for resource, count in counts.items():
                print(f"{resource}: {count}")
    except ValidationFailed as error:
        shown = error.problems[:MAX_REPORTED_PROBLEMS]
        hidden = len(error.problems) - len(shown)
        sys.exit("\n".join(shown + ([f"... and {hidden} more"] if hidden else [])))
    except (WikiError, DataError) as error:
        sys.exit(str(error))
