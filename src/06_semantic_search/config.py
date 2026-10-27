"""P06 configuration: corpus scope, embedding model and artifact locations.

Supports both direct Parquet reads and DuckDB queries over ``movie_lakehouse.duckdb``
in read-only mode.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLD_DIR = REPO_ROOT / "data" / "03_gold"
SILVER_DIR = REPO_ROOT / "data" / "02_silver"
ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"
FIGURES_DIR = REPO_ROOT / "docs" / "06_p06" / "figures"
LAKEHOUSE_DB = REPO_ROOT / "data" / "movie_lakehouse.duckdb"

DIM_MOVIE = GOLD_DIR / "dim_movie.parquet"
BRIDGE_MOVIE_GENRE = GOLD_DIR / "bridge_movie_genre.parquet"
DIM_GENRE = GOLD_DIR / "dim_genre.parquet"
BRIDGE_MOVIE_PERSON = GOLD_DIR / "bridge_movie_person.parquet"
DIM_PERSON = GOLD_DIR / "dim_person.parquet"
SILVER_MOVIE_ENRICHMENT = SILVER_DIR / "silver_movie_enrichment.parquet"
SILVER_TAGS = SILVER_DIR / "silver_tags.parquet"

# Only the TMDB slice carries prose text; the 84,430 MovieLens archive rows
# have NULL overview and NULL tagline. See docs/06_p06/01_corpus_scope.md.
CATALOG_SOURCE = "tmdb_2026"
MIN_OVERVIEW_CHARS = 30

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384
DEFAULT_TOP_K = 50

EMBEDDINGS_FILE = ARTIFACT_DIR / "movie_embeddings.npy"
CORPUS_FILE = ARTIFACT_DIR / "movie_corpus.parquet"
INDEX_META_FILE = ARTIFACT_DIR / "index_meta.json"
EVAL_METRICS_FILE = ARTIFACT_DIR / "evaluation_metrics.json"


def parquet(path: Path) -> str:
    """Render a Parquet path for use inside DuckDB SQL."""
    return path.as_posix()


def ensure_artifact_dir() -> Path:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    return ARTIFACT_DIR


def ensure_figures_dir() -> Path:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    return FIGURES_DIR
