"""CLI adapter for the shared, read-only tutorial lookup service."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from mainsequence_sdk_tutorial.tutorial_lookup import (
    SCHEMA_VERSION,
    TutorialLookupError,
    checkpoint_section,
    list_checkpoints,
    load_sections,
    search_sections,
)


def _print_payload(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    if "checkpoints" in payload:
        for checkpoint in payload["checkpoints"]:
            print(f"{checkpoint['number']}: {checkpoint['title']}")
        return
    if "section" in payload:
        print(payload["section"]["markdown"], end="")
        return
    for match in payload.get("matches", []):
        print(f"{match['heading']}\n  {match['excerpt']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mainsequence-tutorial-helper",
        description="Retrieve evidence from the canonical MainSequence SDK tutorial.",
    )
    parser.add_argument(
        "--tutorial-path",
        help=argparse.SUPPRESS,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    checkpoints_parser = subparsers.add_parser("checkpoints", help="List tutorial checkpoints.")
    checkpoints_parser.add_argument("--json", action="store_true", help="Return structured JSON.")

    show_parser = subparsers.add_parser("show", help="Return one complete checkpoint.")
    show_parser.add_argument("checkpoint", type=int, help="Checkpoint number.")
    show_parser.add_argument("--json", action="store_true", help="Return structured JSON.")

    search_parser = subparsers.add_parser("search", help="Search tutorial sections.")
    search_parser.add_argument("query", help="Words or phrase to find.")
    search_parser.add_argument("--limit", type=int, default=5, choices=range(1, 11))
    search_parser.add_argument("--json", action="store_true", help="Return structured JSON.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    as_json = bool(arguments.json)
    try:
        source, sections = load_sections(arguments.tutorial_path)
        payload: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "source": source}
        if arguments.command == "checkpoints":
            payload["checkpoints"] = list_checkpoints(sections)
        elif arguments.command == "show":
            section = checkpoint_section(sections, arguments.checkpoint)
            payload["section"] = asdict(section)
        else:
            payload["query"] = arguments.query
            payload["matches"] = search_sections(sections, arguments.query, arguments.limit)
        _print_payload(payload, as_json)
        return 0
    except TutorialLookupError as error:
        if as_json:
            print(
                json.dumps(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "error": {"code": "tutorial_lookup_error", "message": str(error)},
                    },
                    indent=2,
                )
            )
        else:
            print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
