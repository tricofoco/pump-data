"""Load / save projects as JSON."""

from __future__ import annotations

import json
from pathlib import Path

from pump_curves.models import Project


def save_project(project: Project, path: str | Path) -> None:
    Path(path).write_text(json.dumps(project.to_dict(), indent=2), encoding="utf-8")


def load_project(path: str | Path) -> Project:
    """Load a project. Raises ``OSError`` / ``ValueError`` on bad files."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Not a pump curve project file.")
    try:
        return Project.from_dict(data)
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Malformed project file: {exc}") from exc
