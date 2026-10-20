"""P06 configuration: corpus scope, embedding model and artifact locations.

The Gold DuckDB file shipped in ``data/`` holds 28 user VIEWs pointing at the
upstream author's absolute D: drive, so every table is read straight from
Parquet here instead of through ``movie_lakehouse.duckdb``.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLD_DIR = REPO_ROOT / "data" / "03_gold"
SILVER_DIR = REPO_ROOT / "data" / "02_silver"
ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"

DIM_MOVIE = GOLD_DIR / "dim_movie.parquet"
BRIDGE_MOVIE_GENRE = GOLD_DIR / "bridge_movie_genre.parquet"
DIM_GENRE = GOLD_DIR / "dim_genre.parquet"

# Only the TMDB slice carries prose text; the 87.423 MovieLens archive rows
# have NULL overview and NULL tagline. See docs/06_p06/01_corpus_scope.md.
CATALOG_SOURCE = "tmdb_2026"
MIN_OVERVIEW_CHARS = 30

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384
DEFAULT_TOP_K = 50

EMBEDDINGS_FILE = ARTIFACT_DIR / "movie_embeddings.npy"
CORPUS_FILE = ARTIFACT_DIR / "movie_corpus.parquet"
INDEX_META_FILE = ARTIFACT_DIR / "index_meta.json"


def parquet(path: Path) -> str:
    """Render a Parquet path for use inside DuckDB SQL."""
    return path.as_posix()


def ensure_artifact_dir() -> Path:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    return ARTIFACT_DIR
