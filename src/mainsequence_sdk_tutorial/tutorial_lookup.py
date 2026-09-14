"""Shared, read-only lookup service for the canonical tutorial documentation."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1"
DEFAULT_TUTORIAL_PATH = Path("docs/index.md")
HEADING_PATTERN = re.compile(r"^## (?P<heading>.+)$")
CHECKPOINT_PATTERN = re.compile(r"^Checkpoint (?P<number>\d+)\s+[—-]\s+(?P<title>.+)$")
WORD_PATTERN = re.compile(r"[\w'-]+", re.UNICODE)


class TutorialLookupError(ValueError):
    """Raised when the canonical tutorial cannot satisfy a lookup."""


@dataclass(frozen=True)
class TutorialSection:
    heading: str
    anchor: str
    markdown: str
    checkpoint: int | None
    checkpoint_title: str | None


def _slugify(heading: str) -> str:
    normalized = unicodedata.normalize("NFKD", heading).casefold()
    characters = [character if character.isalnum() else " " for character in normalized]
    return "-".join("".join(characters).split())


def parse_sections(markdown: str) -> list[TutorialSection]:
    """Parse second-level tutorial sections without interpreting their contents."""

    lines = markdown.splitlines()
    starts: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        match = HEADING_PATTERN.match(line)
        if match:
            starts.append((index, match.group("heading").strip()))

    sections: list[TutorialSection] = []
    for position, (start, heading) in enumerate(starts):
        end = starts[position + 1][0] if position + 1 < len(starts) else len(lines)
        checkpoint_match = CHECKPOINT_PATTERN.match(heading)
        sections.append(
            TutorialSection(
                heading=heading,
                anchor=_slugify(heading),
                markdown="\n".join(lines[start:end]).strip() + "\n",
                checkpoint=(int(checkpoint_match.group("number")) if checkpoint_match else None),
                checkpoint_title=(checkpoint_match.group("title") if checkpoint_match else None),
            )
        )
    return sections


def _resolve_tutorial_path(explicit_path: str | None) -> Path:
    if explicit_path:
        path = Path(explicit_path)
        if path.is_file():
            return path
        raise TutorialLookupError(f"Tutorial file does not exist: {path}")

    current = Path.cwd().resolve()
    for repository_root in (current, *current.parents):
        candidate = repository_root / DEFAULT_TUTORIAL_PATH
        if candidate.is_file():
            return candidate
    raise TutorialLookupError(
        "Could not find docs/index.md. Run this command from the tutorial repository."
    )


def load_sections(explicit_path: str | None = None) -> tuple[str, list[TutorialSection]]:
    path = _resolve_tutorial_path(explicit_path)
    sections = parse_sections(path.read_text(encoding="utf-8"))
    if not sections:
        raise TutorialLookupError("The tutorial contains no second-level sections.")
    return DEFAULT_TUTORIAL_PATH.as_posix(), sections


def list_checkpoints(sections: Sequence[TutorialSection]) -> list[dict[str, Any]]:
    return [
        {
            "number": section.checkpoint,
            "title": section.checkpoint_title,
            "heading": section.heading,
            "anchor": section.anchor,
        }
        for section in sections
        if section.checkpoint is not None
    ]


def checkpoint_section(
    sections: Sequence[TutorialSection], checkpoint: int
) -> TutorialSection:
    for section in sections:
        if section.checkpoint == checkpoint:
            return section
    raise TutorialLookupError(f"Checkpoint {checkpoint} does not exist in the tutorial.")


def _query_terms(query: str) -> list[str]:
    return list(dict.fromkeys(term.casefold() for term in WORD_PATTERN.findall(query) if term))


def _excerpt(markdown: str, terms: Sequence[str], width: int = 280) -> str:
    compact = " ".join(markdown.split())
    lower = compact.casefold()
    positions = [lower.find(term) for term in terms if lower.find(term) >= 0]
    start = max(0, (min(positions) if positions else 0) - width // 4)
    end = min(len(compact), start + width)
    prefix = "…" if start else ""
    suffix = "…" if end < len(compact) else ""
    return f"{prefix}{compact[start:end].strip()}{suffix}"


def search_sections(
    sections: Sequence[TutorialSection], query: str, limit: int = 5
) -> list[dict[str, Any]]:
    terms = _query_terms(query)
    if not terms:
        raise TutorialLookupError("Search query must contain at least one word.")
    normalized_query = " ".join(terms)
    matches: list[tuple[int, int, TutorialSection]] = []
    for index, section in enumerate(sections):
        haystack = f"{section.heading}\n{section.markdown}".casefold()
        term_hits = sum(min(haystack.count(term), 3) for term in terms)
        if term_hits == 0:
            continue
        phrase_bonus = 10 if normalized_query in " ".join(haystack.split()) else 0
        heading_bonus = sum(2 for term in terms if term in section.heading.casefold())
        matches.append((phrase_bonus + heading_bonus + term_hits, index, section))

    matches.sort(key=lambda item: (-item[0], item[1]))
    return [
        {
            "heading": section.heading,
            "anchor": section.anchor,
            "checkpoint": section.checkpoint,
            "score": score,
            "excerpt": _excerpt(section.markdown, terms),
        }
        for score, _, section in matches[:limit]
    ]
