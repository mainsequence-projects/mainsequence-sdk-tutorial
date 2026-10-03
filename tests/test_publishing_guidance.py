from __future__ import annotations

import re
from pathlib import Path

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
GUIDANCE = [
    CODE_REPOSITORY_ROOT / "README.md",
    CODE_REPOSITORY_ROOT / "AGENTS.md",
    *sorted((CODE_REPOSITORY_ROOT / "docs").glob("*.md")),
    CODE_REPOSITORY_ROOT / ".agents" / "skills" / "tutorial-guidance" / "SKILL.md",
]
MIGRATION_COMMAND = re.compile(r"\bmetatables\b.*\bmigrations\s+(upgrade|downgrade)\b")


def _command_lines(path: Path) -> list[str]:
    """Return fenced code lines, joining backslash continuations into one command."""

    lines: list[str] = []
    pending = ""
    fenced = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            continue
        if line.rstrip().endswith("\\"):
            pending += line.rstrip()[:-1] + " "
            continue
        lines.append(pending + line)
        pending = ""
    return lines


def test_documented_migration_commands_only_target_the_local_runtime() -> None:
    for path in GUIDANCE:
        for line in _command_lines(path):
            if MIGRATION_COMMAND.search(line):
                assert "--local" in line, f"{path.name}: {line.strip()}"


def test_documented_sync_is_the_dependency_refresh_only() -> None:
    for path in GUIDANCE:
        for line in _command_lines(path):
            if "code-repository sync" in line:
                assert "--message" not in line and "--dry-run" not in line, (
                    f"{path.name}: {line.strip()}"
                )


def test_tutorial_teaches_the_deployment_migration_job() -> None:
    tutorial = (CODE_REPOSITORY_ROOT / "docs" / "index.md").read_text(encoding="utf-8")

    assert "run_job: tutorial-migration-job" in tutorial
    assert "scripts/migrate_tutorial.py" in tutorial
    assert "git push" in tutorial
