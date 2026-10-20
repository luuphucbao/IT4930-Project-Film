"""Portable path labels for P07-generated artifacts and logs."""
from __future__ import annotations

from pathlib import Path


def project_relative_path(path: str | Path, project_root: str | Path) -> str:
    """Return a POSIX path relative to the repository, never a machine-specific absolute path.

    Files outside the project are labelled as ``external/<basename>`` in metadata;
    this is a display label, not a substitute for sharing external source files.
    """
    resolved = Path(path).expanduser().resolve()
    root = Path(project_root).expanduser().resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        return f"external/{resolved.name}"
