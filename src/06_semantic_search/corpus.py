"""Build the P06 retrieval corpus from the Gold star schema.

Scope: ``dim_movie`` rows whose ``catalog_source`` is ``tmdb_2026``. Those are
the only rows in the lakehouse carrying an ``overview`` and a ``tagline``; the
87.423 ``movielens_archive`` rows ship title only.
"""

from __future__ import annotations

import duckdb
import pandas as pd

from .config import (
    BRIDGE_MOVIE_GENRE,
    CATALOG_SOURCE,
    DIM_GENRE,
    DIM_MOVIE,
    MIN_OVERVIEW_CHARS,
    parquet,
)

CORPUS_SQL = f"""
WITH genres AS (
    SELECT bg.movie_key, string_agg(g.genre_name, ', ' ORDER BY g.genre_name) AS genre_text
    FROM read_parquet('{parquet(BRIDGE_MOVIE_GENRE)}') AS bg
    JOIN read_parquet('{parquet(DIM_GENRE)}') AS g ON bg.genre_key = g.genre_key
    GROUP BY bg.movie_key
)
SELECT
    m.movie_key,
    m.title,
    m.original_title,
    m.release_year,
    m.release_date,
    m.runtime,
    m.original_language,
    m.collection_name,
    m.poster_path,
    m.status,
    coalesce(m.tagline, '')   AS tagline,
    m.overview,
    coalesce(gn.genre_text, '') AS genres
FROM read_parquet('{parquet(DIM_MOVIE)}') AS m
LEFT JOIN genres AS gn ON m.movie_key = gn.movie_key
WHERE m.catalog_source = ?
  AND m.overview IS NOT NULL
  AND length(trim(m.overview)) >= ?
ORDER BY m.movie_key
"""


def compose_text(title: str, release_year: object, genres: str, tagline: str, overview: str) -> str:
    """Flatten one movie into the single string handed to Sentence-BERT.

    Title and genres lead so a short query like "space survival" still lands
    near sci-fi titles; tagline and overview carry the plot semantics.
    """
    head = f"{title} ({release_year})" if release_year is not None else str(title)
    parts = [head]
    if genres:
        parts.append(f"Genres: {genres}.")
    tagline = (tagline or "").strip()
    if tagline:
        parts.append(tagline.rstrip(".") + ".")
    parts.append(overview.strip())
    return " ".join(part for part in parts if part)


def load_corpus(
    connection: duckdb.DuckDBPyConnection | None = None,
    catalog_source: str = CATALOG_SOURCE,
    min_overview_chars: int = MIN_OVERVIEW_CHARS,
) -> pd.DataFrame:
    """Return the retrieval corpus, one row per movie, with a ``text`` column."""
    own_connection = connection is None
    connection = connection or duckdb.connect()
    try:
        frame = connection.execute(CORPUS_SQL, [catalog_source, min_overview_chars]).df()
    finally:
        if own_connection:
            connection.close()

    frame["text"] = [
        compose_text(row.title, row.release_year, row.genres, row.tagline, row.overview)
        for row in frame.itertuples(index=False)
    ]
    return frame.reset_index(drop=True)


def corpus_stats(frame: pd.DataFrame) -> dict:
    """Summarise the corpus for the build report and the P09 handoff."""
    return {
        "movies": int(len(frame)),
        "with_genres": int((frame["genres"].str.len() > 0).sum()),
        "with_tagline": int((frame["tagline"].str.strip().str.len() > 0).sum()),
        "mean_text_chars": round(float(frame["text"].str.len().mean()), 1),
        "mean_overview_chars": round(float(frame["overview"].str.len().mean()), 1),
        "catalog_source": CATALOG_SOURCE,
        "release_year_min": int(frame["release_year"].min()),
        "release_year_max": int(frame["release_year"].max()),
    }
