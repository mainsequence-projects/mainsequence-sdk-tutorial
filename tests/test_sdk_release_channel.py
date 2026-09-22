from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
SDK_PACKAGES = ("mainsequence", "ms-tau-sdk")


def test_sdk_release_channel_matches_branch_and_deployment_requirements() -> None:
    branch = subprocess.check_output(
        ["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
        cwd=ROOT,
        text=True,
    ).strip()
    assert branch in {"main", "development"}

    config = tomllib.loads((ROOT / "uv.toml").read_text(encoding="utf-8"))
    assert config["prerelease"] == ("allow" if branch == "development" else "if-necessary")

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    declared = {
        canonicalize_name(Requirement(value).name)
        for value in project["project"]["dependencies"]
    }
    assert set(SDK_PACKAGES).issubset(declared)

    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    for package in SDK_PACKAGES:
        locked = [
            Version(item["version"])
            for item in lock["package"]
            if canonicalize_name(item["name"]) == package
        ]
        assert len(locked) == 1, f"Expected one locked {package} version"
        version = locked[0]
        if branch == "development":
            assert version.is_devrelease, f"{package} must be a development release"
        else:
            assert not version.is_prerelease, f"{package} must be a stable release"

        exported = re.findall(
            rf"^{re.escape(package)}==([^\s;]+)",
            requirements,
            flags=re.MULTILINE,
        )
        assert exported == [str(version)], f"{package} requirements differ from uv.lock"

    tau_version = next(
        item["version"] for item in lock["package"] if item["name"] == "ms-tau-sdk"
    )
    tau_pin = (ROOT / ".agents/skills/ms_tau_sdk/PINNED_FROM.txt").read_text(
        encoding="utf-8"
    )
    assert f"pinned_version={tau_version}" in tau_pin
