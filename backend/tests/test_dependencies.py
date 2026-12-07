"""Vercel installs the backend from pyproject.toml, CI and Docker from requirements.txt: they must list the same packages.

Stage 1 added exchange_calendars to requirements.txt only; on Vercel every quote then failed (404) because the
market calendar could not be imported.
"""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _lines(items: list[str]) -> set[str]:
    return {i.strip() for i in items if i.strip() and not i.strip().startswith("#")}


def test_pyproject_and_requirements_list_the_same_packages() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    assert _lines(project) == _lines(requirements)
