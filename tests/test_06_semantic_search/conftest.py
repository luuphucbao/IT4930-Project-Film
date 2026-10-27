"""Make ``src.06_semantic_search`` importable from the repository root.

The package directory starts with a digit, so it cannot appear in an import
statement; tests reach it through ``importlib.import_module``.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

GOLD_DIR = ROOT / "data" / "03_gold"

requires_gold = pytest.mark.skipif(
    not (GOLD_DIR / "dim_movie.parquet").exists(),
    reason="Gold Parquet not downloaded; see README section 1",
)
