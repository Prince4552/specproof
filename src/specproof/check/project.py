"""Load a `ProjectContext` from `projects/<id>/project.yaml` (dates Amber would supply)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from specproof.config import REPO_ROOT
from specproof.contracts import ProjectContext
from specproof.errors import InvalidInputError

PROJECTS_DIR = REPO_ROOT / "projects"


def load_project_context(
    project_id: str, package_id: str | None = None, projects_dir: Path = PROJECTS_DIR
) -> ProjectContext:
    """Project dates for one package (the first package when `package_id` is None)."""
    path = projects_dir / project_id / "project.yaml"
    if not path.exists():
        raise InvalidInputError(f"no project file {path}")
    data: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    packages = data.get("packages") or []
    pkg = next(
        (p for p in packages if package_id is None or p.get("package_id") == package_id), None
    )
    if pkg is None:
        raise InvalidInputError(f"project {project_id} has no package {package_id!r}")
    ctx = dict(pkg.get("context") or {})
    return ProjectContext(project_id=project_id, package_id=pkg.get("package_id"), **ctx)
