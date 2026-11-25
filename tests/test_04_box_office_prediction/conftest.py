"""P04 keeps temporary test files in its writable, ignored artifacts folder."""

from pathlib import Path
import shutil
import tempfile

import pytest


@pytest.fixture
def tmp_path():
    """Avoid Windows %TEMP% directories owned by another pytest process/user."""
    repository = Path(__file__).resolve().parents[2]
    root = (repository /
            "src/04_box_office_prediction/artifacts/pytest_tmp").resolve()
    if not root.is_relative_to(repository):
        raise RuntimeError("P04 test artifacts must remain inside the repository.")
    root.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="case-", dir=root)).resolve()
    if directory.parent != root:
        raise RuntimeError("Temporary test directory escaped P04 artifacts.")
    try:
        yield directory
    finally:
        if directory.parent == root and directory != root:
            shutil.rmtree(directory, ignore_errors=True)
