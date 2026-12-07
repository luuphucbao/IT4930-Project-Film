# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/shared/data_loader.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Trình đọc dữ liệu chỉ đọc từ tầng Bronze Parquet (qua DuckDB bộ nhớ) hoặc cơ sở dữ liệu lakehouse P01.
# ==============================================================================
"""Read delivered Bronze Parquet directly, or existing P01 views read-only.

Bronze mode uses an ephemeral in-memory DuckDB; source files are never modified.
Unresolved entity IDs remain null, with explicit mapping status.
"""

from pathlib import Path
from contextlib import contextmanager

# P01 currently uses TMDB IDs as movie_key. Resolve against dim_movie rather
# than renaming arbitrary IDs; unresolved records must be counted in the audit.
LAKEHOUSE_QUERIES = {
    "tags": """SELECT m.movie_key, t.movielens_user_id, t.movielens_movie_id,
        t.tag, t.tag_timestamp, t.tmdb_id
        FROM silver_tags t LEFT JOIN dim_movie m ON t.tmdb_id = m.movie_key""",
    "awards": """SELECT m.movie_key, e.imdb_id, e.tmdb_id, e.awards_raw
        FROM silver_movie_enrichment e
        LEFT JOIN dim_movie m ON e.tmdb_id = m.movie_key""",
    "oscars": """SELECT m.movie_key, s.tmdb_id, s.title_source,
        s.release_year, s.awards_count, s.nominations_count,
        m.title, m.original_title, m.release_year AS canonical_release_year
        FROM silver_wikipedia_benchmarks s
        LEFT JOIN dim_movie m ON s.tmdb_id = m.movie_key
        WHERE lower(s.benchmark_type) = 'oscars'""",
}


# Chọn bộ truy vấn SQL tương ứng với kết nối DuckDB đang mở (chế độ Bronze tạm hay lakehouse P01).
def _queries(connection):
    tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
    if "p05_bronze_tags" in tables:
        return {name: f"SELECT * FROM p05_bronze_{name}" for name in
                ("tags", "awards", "oscars", "movies")}
    return LAKEHOUSE_QUERIES


# Kiểm tra danh sách cột khả dụng của từng bảng đầu vào bằng DESCRIBE mà không nạp dữ liệu vào bộ nhớ.
def inspect_inputs(connection) -> dict:
    """Check view/schema availability without materializing millions of tags."""
    return {
        name: [row[0] for row in connection.execute(f"DESCRIBE ({sql})").fetchall()]
        for name, sql in _queries(connection).items()
    }


# Nạp toàn bộ các bảng đầu vào từ kết nối DuckDB thành từ điển DataFrame theo tên nguồn.
def load_inputs(connection) -> dict:
    """Convenience loader; TODO: replace full tag load with batched processing."""
    return {name: connection.execute(sql).df() for name, sql in _queries(connection).items()}


# Mở kết nối DuckDB chỉ đọc tới kho P01 và tự động ánh xạ TEMP VIEW tới tệp Parquet cục bộ nếu đường dẫn gốc bị lệch.
@contextmanager
def connect_read_only(path: Path):
    """Read P01; repair relocated P05 file references only in this session.

    A readable database view/table is always used unchanged. Broken external
    references can be shadowed by TEMP views over the delivered local files.
    The source DuckDB is never modified and missing data is never fabricated.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Missing P01 database: {path}. Obtain the team delivery first.")
    import duckdb

    dependencies = {
        "silver_tags": "02_silver",
        "silver_movie_enrichment": "02_silver",
        "silver_wikipedia_benchmarks": "02_silver",
        "dim_movie": "03_gold",
    }
    with duckdb.connect(str(path), read_only=True) as connection:
        names = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
        for name, folder in dependencies.items():
            if name not in names:
                continue
            try:
                connection.execute(f'SELECT * FROM "{name}" LIMIT 0')
            except duckdb.IOException as exc:
                local_path = path.parent / folder / f"{name}.parquet"
                if not local_path.is_file():
                    raise FileNotFoundError(
                        f"P01 view {name} references an unavailable file. "
                        f"Expected local delivery: {local_path}"
                    ) from exc
                # Escape SQL string literals; names come from the fixed allowlist.
                literal = str(local_path.resolve()).replace("'", "''")
                connection.execute(
                    f'CREATE TEMP VIEW "{name}" AS SELECT * FROM read_parquet(\'{literal}\')'
                )
        yield connection


# Required columns are based on the actual delivered P05 Bronze schemas.
BRONZE_SCHEMAS = {
    "movielens_tags": {"movielens_user_id", "movielens_movie_id", "tag", "tag_timestamp"},
    "omdb_movies": {"tmdb_id", "imdb_id", "omdb_title", "year", "awards", "plot"},
    "wikipedia_oscars": {"title", "release_year", "awards", "nominations"},
    "tmdb_movies": {"tmdb_id", "title", "original_title", "overview", "release_date"},
    "movielens_links": {"movielens_movie_id", "tmdb_id"},
}


# Tạo kết nối DuckDB bộ nhớ phơi bày các view chuẩn hóa từ tệp Bronze Parquet mà không sửa tệp gốc hay nội suy ánh xạ mơ hồ.
@contextmanager
def connect_bronze(bronze_dir: Path):
    """Expose lazy normalized views from four required files and optional links.

    Raw columns (including _source_file/_ingested_at when present) survive.
    movie_key derived from a positive TMDB ID is a candidate key, not proof of
    membership in the P01 Gold catalog. Oscar entity resolution is left to the
    extractor; no title-only or fuzzy joins are performed here.
    """
    bronze_dir = Path(bronze_dir)
    paths = {name: bronze_dir / f"bronze_raw_{name}.parquet" for name in BRONZE_SCHEMAS}
    missing = [str(path) for name, path in paths.items()
               if name != "movielens_links" and not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing P05 Bronze files: " + ", ".join(missing))
    import duckdb

    with duckdb.connect(":memory:") as connection:
        for name, path in paths.items():
            if not path.is_file():
                continue
            relation = connection.read_parquet(str(path))
            absent = BRONZE_SCHEMAS[name] - set(relation.columns)
            if absent:
                raise ValueError(f"{path.name}: missing columns {sorted(absent)}")
            relation.create_view(f"p05_raw_{name}")

        # DISTINCT duplicates in a mapping must not multiply tag events.
        # Conflicting mappings remain unresolved rather than choosing one ID.
        if paths["movielens_links"].is_file():
            connection.execute("""CREATE TEMP VIEW p05_links AS
                SELECT movielens_movie_id,
                    CASE WHEN count(DISTINCT TRY_CAST(tmdb_id AS BIGINT))
                        FILTER (WHERE TRY_CAST(tmdb_id AS BIGINT)>0)=1
                    THEN max(TRY_CAST(tmdb_id AS BIGINT))
                        FILTER (WHERE TRY_CAST(tmdb_id AS BIGINT)>0) END AS tmdb_id,
                    count(DISTINCT TRY_CAST(tmdb_id AS BIGINT))
                        FILTER (WHERE TRY_CAST(tmdb_id AS BIGINT)>0)>1 AS conflict
                FROM p05_raw_movielens_links GROUP BY movielens_movie_id""")
            connection.execute("""CREATE TEMP VIEW p05_bronze_tags AS
                SELECT t.*, l.tmdb_id, l.tmdb_id AS movie_key,
                    CASE WHEN l.conflict THEN 'conflicting_links'
                         WHEN l.tmdb_id IS NULL THEN 'unmapped'
                         ELSE 'tmdb_id_from_links' END AS mapping_status
                FROM p05_raw_movielens_tags t
                LEFT JOIN p05_links l USING (movielens_movie_id)""")
        else:
            connection.execute("""CREATE TEMP VIEW p05_bronze_tags AS
                SELECT *, NULL::BIGINT AS tmdb_id, NULL::BIGINT AS movie_key,
                    'missing_links' AS mapping_status FROM p05_raw_movielens_tags""")
        connection.execute("""CREATE TEMP VIEW p05_bronze_awards AS
            SELECT *, CASE WHEN TRY_CAST(tmdb_id AS BIGINT)>0
                THEN TRY_CAST(tmdb_id AS BIGINT) END AS movie_key,
                awards AS awards_raw,
                CASE WHEN TRY_CAST(tmdb_id AS BIGINT)>0 THEN 'tmdb_id_from_source'
                     ELSE 'unmapped' END AS mapping_status
            FROM p05_raw_omdb_movies""")
        connection.execute("""CREATE TEMP VIEW p05_bronze_oscars AS
            SELECT *, title AS title_source, awards AS awards_count,
                nominations AS nominations_count, NULL::BIGINT AS movie_key,
                'requires_entity_resolution' AS mapping_status
            FROM p05_raw_wikipedia_oscars""")
        connection.execute("""CREATE TEMP VIEW p05_bronze_movies AS
            SELECT *, CASE WHEN TRY_CAST(tmdb_id AS BIGINT)>0
                THEN TRY_CAST(tmdb_id AS BIGINT) END AS movie_key,
                TRY_CAST(substr(CAST(release_date AS VARCHAR),1,4) AS INTEGER)
                    AS release_year
            FROM p05_raw_tmdb_movies""")
        yield connection


# Thống kê số dòng, lược đồ cột, số bản ghi chưa ánh xạ và phân bố trạng thái ánh xạ của từng nguồn đầu vào.
def input_summary(connection) -> dict:
    """Dynamic counts and mapping status; does not materialize tag DataFrames."""
    summary = {}
    for name, sql in _queries(connection).items():
        columns = [row[0] for row in connection.execute(f"DESCRIBE ({sql})").fetchall()]
        item = {"columns": columns,
                "rows": connection.execute(f"SELECT count(*) FROM ({sql})").fetchone()[0]}
        if "movie_key" in columns:
            missing, distinct = connection.execute(
                f"SELECT count(*) FILTER (WHERE movie_key IS NULL), "
                f"count(DISTINCT movie_key) FROM ({sql})"
            ).fetchone()
            item.update(unmapped_rows=missing, distinct_movie_keys=distinct)
        if "mapping_status" in columns:
            item["mapping_status"] = dict(connection.execute(
                f"SELECT mapping_status, count(*) FROM ({sql}) GROUP BY 1").fetchall())
        summary[name] = item
    return summary
