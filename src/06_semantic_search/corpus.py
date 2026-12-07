# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/corpus.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Xây dựng kho văn bản phim từ lược đồ Gold và dữ liệu làm giàu Silver
#            (thể loại, đạo diễn, diễn viên, cốt truyện OMDb, thẻ MovieLens).
# ==============================================================================

"""Build the P06 retrieval corpus from the Gold star schema and Silver enrichments.

Scope: TMDB-slice movies with a TMDB overview or OMDb plot of at least 30 characters
(10,885 movies across 1920–2026 on the 29/11/2026 Lakehouse).
Enriched with genres, directors, top cast, OMDb plot, and MovieLens canonical tags.
"""

from __future__ import annotations

import duckdb
import pandas as pd

from .config import (
    BRIDGE_MOVIE_GENRE,
    BRIDGE_MOVIE_PERSON,
    CATALOG_SOURCE,
    DIM_GENRE,
    DIM_MOVIE,
    DIM_PERSON,
    MIN_OVERVIEW_CHARS,
    SILVER_MOVIE_ENRICHMENT,
    SILVER_TAGS,
    parquet,
)

CORPUS_SQL = f"""
WITH genres AS (
    SELECT bg.movie_key, string_agg(g.genre_name, ', ' ORDER BY g.genre_name) AS genre_text
    FROM read_parquet('{parquet(BRIDGE_MOVIE_GENRE)}') AS bg
    JOIN read_parquet('{parquet(DIM_GENRE)}') AS g ON bg.genre_key = g.genre_key
    GROUP BY bg.movie_key
),
directors AS (
    SELECT bp.movie_key, string_agg(DISTINCT p.person_name, ', ' ORDER BY p.person_name) AS director_names
    FROM read_parquet('{parquet(BRIDGE_MOVIE_PERSON)}') AS bp
    JOIN read_parquet('{parquet(DIM_PERSON)}') AS p ON bp.person_key = p.person_key
    WHERE bp.credit_type = 'crew' AND bp.job = 'Director'
    GROUP BY bp.movie_key
),
top_cast AS (
    SELECT movie_key, string_agg(person_name, ', ' ORDER BY credit_order) AS cast_names
    FROM (
        SELECT bp.movie_key, p.person_name, bp.credit_order,
               row_number() OVER (PARTITION BY bp.movie_key ORDER BY bp.credit_order, p.person_name) AS rn
        FROM read_parquet('{parquet(BRIDGE_MOVIE_PERSON)}') AS bp
        JOIN read_parquet('{parquet(DIM_PERSON)}') AS p ON bp.person_key = p.person_key
        WHERE bp.credit_type = 'cast'
    )
    WHERE rn <= 3
    GROUP BY movie_key
),
omdb_enr AS (
    SELECT tmdb_id AS movie_key,
           CASE WHEN plot IS NOT NULL AND plot != 'N/A' THEN trim(plot) ELSE '' END AS omdb_plot,
           CASE WHEN director_text IS NOT NULL AND director_text != 'N/A' THEN trim(director_text) ELSE '' END AS omdb_director
    FROM read_parquet('{parquet(SILVER_MOVIE_ENRICHMENT)}')
),
top_tags AS (
    SELECT tmdb_id AS movie_key, string_agg(tag, ', ' ORDER BY cnt DESC, tag) AS tags_text
    FROM (
        SELECT tmdb_id, lower(trim(tag)) AS tag, count(*) AS cnt,
               row_number() OVER (PARTITION BY tmdb_id ORDER BY count(*) DESC, lower(trim(tag))) AS rn
        FROM read_parquet('{parquet(SILVER_TAGS)}')
        WHERE tmdb_id IS NOT NULL AND tag IS NOT NULL AND length(trim(tag)) >= 2
        GROUP BY tmdb_id, lower(trim(tag))
    )
    WHERE rn <= 8
    GROUP BY tmdb_id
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
    coalesce(m.tagline, '') AS tagline,
    coalesce(m.overview, '') AS overview,
    coalesce(gn.genre_text, '') AS genres,
    coalesce(dr.director_names, oe.omdb_director, '') AS directors,
    coalesce(tc.cast_names, '') AS top_cast,
    coalesce(oe.omdb_plot, '') AS omdb_plot,
    coalesce(tt.tags_text, '') AS user_tags
FROM read_parquet('{parquet(DIM_MOVIE)}') AS m
LEFT JOIN genres AS gn ON m.movie_key = gn.movie_key
LEFT JOIN directors AS dr ON m.movie_key = dr.movie_key
LEFT JOIN top_cast AS tc ON m.movie_key = tc.movie_key
LEFT JOIN omdb_enr AS oe ON m.movie_key = oe.movie_key
LEFT JOIN top_tags AS tt ON m.movie_key = tt.movie_key
WHERE m.catalog_source = ?
  AND (
      (m.overview IS NOT NULL AND length(trim(m.overview)) >= ?)
      OR (oe.omdb_plot IS NOT NULL AND length(trim(oe.omdb_plot)) >= ?)
  )
ORDER BY m.movie_key
"""


# Ghép thông tin siêu dữ liệu và cốt truyện của một phim thành chuỗi văn bản chuẩn hóa cho Sentence-BERT.
def compose_text(
    title: str,
    release_year: object,
    genres: str,
    tagline: str = "",
    overview: str = "",
    *,
    directors: str = "",
    top_cast: str = "",
    omdb_plot: str = "",
    user_tags: str = "",
) -> str:
    """Flatten one movie into the single string handed to Sentence-BERT.

    Title, year, genres, directors, and top cast lead so queries specifying actors or
    directors land near appropriate titles; tagline, overview, OMDb plot, and tags carry
    the plot and mood semantics.
    """
    head = f"{title} ({release_year})" if release_year is not None else str(title)
    parts = [head]
    if genres:
        parts.append(f"Genres: {genres}.")
    directors = (directors or "").strip()
    if directors:
        parts.append(f"Directed by {directors}.")
    top_cast = (top_cast or "").strip()
    if top_cast:
        parts.append(f"Starring: {top_cast}.")
    user_tags = (user_tags or "").strip()
    if user_tags:
        parts.append(f"Keywords: {user_tags}.")
    tagline = (tagline or "").strip()
    if tagline:
        parts.append(tagline.rstrip(".") + ".")
    overview = (overview or "").strip()
    if overview:
        parts.append(overview)
    omdb_plot = (omdb_plot or "").strip()
    # Add OMDb plot if it adds new semantic depth not already present in TMDB overview
    if omdb_plot and omdb_plot.casefold() not in overview.casefold() and overview.casefold() not in omdb_plot.casefold():
        parts.append(omdb_plot)
    return " ".join(part for part in parts if part)


# [P06-CORPUS-BUILDER] Ghép văn bản 10.885 phim từ Gold Star Schema + OMDb plot + Top-8 nhãn MovieLens, chống trùng lặp mô tả
def load_corpus(
    connection: duckdb.DuckDBPyConnection | None = None,
    catalog_source: str = CATALOG_SOURCE,
    min_overview_chars: int = MIN_OVERVIEW_CHARS,
    include_archive_min_tags: int | None = None,
) -> pd.DataFrame:
    """Return the retrieval corpus, one row per movie, with a ``text`` column.

    When ``include_archive_min_tags`` is set, also indexes ``movielens_archive``
    films that have at least that many community tags or an OMDb plot.
    """
    own_connection = connection is None
    connection = connection or duckdb.connect()
    try:
        frame = connection.execute(CORPUS_SQL, [catalog_source, min_overview_chars, min_overview_chars]).df()
        if include_archive_min_tags is not None and include_archive_min_tags >= 0:
            archive_sql = CORPUS_SQL.replace(
                "WHERE m.catalog_source = ?",
                "WHERE m.catalog_source != ?",
            ).replace(
                "AND (\n      (m.overview IS NOT NULL AND length(trim(m.overview)) >= ?)\n      OR (oe.omdb_plot IS NOT NULL AND length(trim(oe.omdb_plot)) >= ?)\n  )",
                "AND (tt.tags_text IS NOT NULL OR oe.omdb_plot IS NOT NULL)",
            )
            archive_df = connection.execute(archive_sql, [catalog_source]).df()
            if not archive_df.empty:
                frame = pd.concat([frame, archive_df], ignore_index=True).drop_duplicates(subset=["movie_key"])
    finally:
        if own_connection:
            connection.close()

    frame["text"] = [
        compose_text(
            row.title,
            row.release_year,
            row.genres,
            row.tagline,
            row.overview,
            directors=getattr(row, "directors", ""),
            top_cast=getattr(row, "top_cast", ""),
            omdb_plot=getattr(row, "omdb_plot", ""),
            user_tags=getattr(row, "user_tags", ""),
        )
        for row in frame.itertuples(index=False)
    ]
    return frame.reset_index(drop=True)


# Tổng hợp các chỉ số thống kê mô tả kho văn bản phim phục vụ báo cáo xây dựng và bàn giao P09.
def corpus_stats(frame: pd.DataFrame) -> dict:
    """Summarise the corpus for the build report and the P09 handoff."""
    return {
        "movies": int(len(frame)),
        "with_genres": int((frame["genres"].str.len() > 0).sum()),
        "with_directors": int((frame["directors"].str.len() > 0).sum()) if "directors" in frame.columns else 0,
        "with_top_cast": int((frame["top_cast"].str.len() > 0).sum()) if "top_cast" in frame.columns else 0,
        "with_tagline": int((frame["tagline"].str.strip().str.len() > 0).sum()),
        "with_omdb_plot": int((frame["omdb_plot"].str.strip().str.len() > 0).sum()) if "omdb_plot" in frame.columns else 0,
        "with_user_tags": int((frame["user_tags"].str.strip().str.len() > 0).sum()) if "user_tags" in frame.columns else 0,
        "mean_text_chars": round(float(frame["text"].str.len().mean()), 1) if not frame.empty else 0.0,
        "mean_overview_chars": round(float(frame["overview"].str.len().mean()), 1) if not frame.empty else 0.0,
        "catalog_source": CATALOG_SOURCE,
        "release_year_min": int(frame["release_year"].dropna().min()) if not frame.empty and frame["release_year"].notna().any() else 0,
        "release_year_max": int(frame["release_year"].dropna().max()) if not frame.empty and frame["release_year"].notna().any() else 0,
        "distinct_years": int(frame["release_year"].nunique()),
        "duplicate_titles": int(frame["title"].duplicated().sum()),
    }
