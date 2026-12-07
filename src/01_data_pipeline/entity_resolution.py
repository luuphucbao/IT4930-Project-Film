# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/entity_resolution.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Cài đặt đối khớp thực thể phim 2 lớp (Exact Matching qua mã định danh và Fuzzy Matching Jaro-Winkler) để xuất bảng kiểm toán tầng Silver.
# ==============================================================================

"""
Module Entity Resolution cho Movie Intelligence Lakehouse (Bronze -> Silver)
Phu trach boi Module Leader P01 - IT4930
Cai dat quy trinh Record Linkage 2 lop:
- Lop 1: Doi khop chinh xac (Exact Matching) dua tren khoa ngoai quoc te imdb_id, tmdb_id va MovieLens links.
- Lop 2: Doi khop mo (Fuzzy Matching) dua tren do do khoang cach Jaro-Winkler (nguong >= 0.88)
         ket hop rang buoc nam phat hanh (|delta_year| <= 1).
- Xuat ban hai bang audit: silver_entity_match va silver_entity_unresolved.
"""

from pathlib import Path
from typing import Optional
import duckdb

try:
    from .config import (
        BRONZE_DIR,
        SILVER_DIR,
        JARO_WINKLER_THRESHOLD,
        MAX_YEAR_DIFF,
    )
except ImportError:
    from config import (
        BRONZE_DIR,
        SILVER_DIR,
        JARO_WINKLER_THRESHOLD,
        MAX_YEAR_DIFF,
    )


# [P01-ER-EXACT-FUZZY] Đối khớp thực thể 2 lớp: Exact ID (imdb_id/tmdb_id) + Fuzzy Jaro-Winkler >= 0.88 (|delta_year| <= 1)
class MovieEntityResolver:
    """Lop quan ly va thuc thi toan bo quy trinh Entity Resolution da nguon."""

    # Khởi tạo bộ đối khớp thực thể với kết nối DuckDB, đường dẫn tầng dữ liệu và ngưỡng Jaro-Winkler.
    def __init__(self, conn: Optional[duckdb.DuckDBPyConnection] = None):
        self.conn = conn or duckdb.connect()
        self.bronze_dir = Path(BRONZE_DIR)
        self.silver_dir = Path(SILVER_DIR)
        self.threshold = JARO_WINKLER_THRESHOLD
        self.max_year_diff = MAX_YEAR_DIFF

    # Tạo bảng tạm tập ứng viên gốc từ TMDB và MovieLens cùng hai bảng tạm lưu kết quả khớp và chưa khớp.
    def init_master_pool(self):
        """
        Xay dung be chua ung vien goc (Master Candidate Pool) tu TMDB va MovieLens Links:
        - TMDB: Cac phim thu thap tu TMDB (8,764+ phim)
        - MovieLens: Cac phim lich su tu MovieLens da duoc anh xa tmdb_id san co
        """
        # Pool tu TMDB
        self.conn.execute(f"""
            CREATE OR REPLACE TEMP TABLE temp_master_pool AS
            WITH tmdb_pool AS (
                SELECT 
                    m.tmdb_id,
                    e.imdb_id,
                    m.title,
                    lower(trim(m.title)) AS norm_title,
                    TRY_CAST(strftime(TRY_CAST(m.release_date AS DATE), '%Y') AS INT) AS release_year,
                    'tmdb' AS source_pool
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_movies.parquet' m
                LEFT JOIN '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_external_ids.parquet' e
                  ON m.tmdb_id = e.tmdb_id
                WHERE m.title IS NOT NULL
            ),
            movielens_pool AS (
                SELECT 
                    CAST(l.tmdb_id AS BIGINT) AS tmdb_id,
                    'tt' || lpad(CAST(l.imdb_id AS VARCHAR), 7, '0') AS imdb_id,
                    trim(regexp_replace(
                        regexp_replace(trim(m.movielens_title), '\\s*\\(\\d{{4}}\\).*$', ''),
                        '^(.*?),\\s*(The|A|An)$',
                        '\\2 \\1',
                        'i'
                    )) AS title,
                    lower(trim(regexp_replace(
                        regexp_replace(trim(m.movielens_title), '\\s*\\(\\d{{4}}\\).*$', ''),
                        '^(.*?),\\s*(The|A|An)$',
                        '\\2 \\1',
                        'i'
                    ))) AS norm_title,
                    TRY_CAST(regexp_extract(trim(m.movielens_title), '\\((\\d{{4}})\\)', 1) AS INT) AS release_year,
                    'movielens' AS source_pool
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_movielens_movies.parquet' m
                JOIN '{self.bronze_dir.as_posix()}/bronze_raw_movielens_links.parquet' l
                  ON m.movielens_movie_id = l.movielens_movie_id
                WHERE l.tmdb_id IS NOT NULL AND m.movielens_title IS NOT NULL
            )
            SELECT * FROM tmdb_pool
            UNION ALL
            SELECT * FROM movielens_pool
            WHERE tmdb_id NOT IN (SELECT tmdb_id FROM tmdb_pool WHERE tmdb_id IS NOT NULL)
        """)

        # Khoi tao cac bang tam chua ket qua match va unresolved
        self.conn.execute("""
            CREATE OR REPLACE TEMP TABLE temp_entity_match (
                source_name VARCHAR,
                source_record_id VARCHAR,
                source_title VARCHAR,
                source_year INT,
                tmdb_id BIGINT,
                matched_title VARCHAR,
                matched_year INT,
                match_method VARCHAR,
                similarity_score DOUBLE,
                year_diff INT,
                match_status VARCHAR
            );
            CREATE OR REPLACE TEMP TABLE temp_entity_unresolved (
                source_name VARCHAR,
                source_record_id VARCHAR,
                source_title VARCHAR,
                source_year INT,
                best_candidate_tmdb_id BIGINT,
                best_candidate_title VARCHAR,
                similarity_score DOUBLE,
                year_diff INT,
                unresolved_reason VARCHAR
            );
        """)

    # Đối khớp chính xác dữ liệu OMDb với tập ứng viên gốc qua mã imdb_id hoặc tmdb_id.
    def resolve_omdb(self):
        """
        Doi khop OMDb <-> TMDB bang Exact Matching:
        Uu tien doi khop qua imdb_id hoac tmdb_id san co.
        """
        self.conn.execute(f"""
            INSERT INTO temp_entity_match
            SELECT 
                'omdb' AS source_name,
                o.imdb_id AS source_record_id,
                o.omdb_title AS source_title,
                TRY_CAST(regexp_extract(o.year, '(\\d{{4}})', 1) AS INT) AS source_year,
                COALESCE(p.tmdb_id, o.tmdb_id) AS tmdb_id,
                COALESCE(p.title, o.omdb_title) AS matched_title,
                p.release_year AS matched_year,
                'exact_imdb_id' AS match_method,
                1.0 AS similarity_score,
                0 AS year_diff,
                'MATCHED' AS match_status
            FROM '{self.bronze_dir.as_posix()}/bronze_raw_omdb_movies.parquet' o
            LEFT JOIN temp_master_pool p
              ON (o.imdb_id = p.imdb_id OR o.tmdb_id = p.tmdb_id)
            WHERE COALESCE(p.tmdb_id, o.tmdb_id) IS NOT NULL;
        """)

    # Đối khớp chính xác dữ liệu MovieLens với TMDB dựa trên bảng ánh xạ bronze_raw_movielens_links.
    def resolve_movielens_links(self):
        """
        Doi khop MovieLens <-> TMDB bang Exact Matching tu links.parquet.
        """
        self.conn.execute(f"""
            INSERT INTO temp_entity_match
            SELECT 
                'movielens_links' AS source_name,
                CAST(l.movielens_movie_id AS VARCHAR) AS source_record_id,
                m.movielens_title AS source_title,
                TRY_CAST(regexp_extract(m.movielens_title, '\\((\\d{{4}})\\)$', 1) AS INT) AS source_year,
                CAST(l.tmdb_id AS BIGINT) AS tmdb_id,
                m.movielens_title AS matched_title,
                TRY_CAST(regexp_extract(m.movielens_title, '\\((\\d{{4}})\\)$', 1) AS INT) AS matched_year,
                'exact_movielens_link' AS match_method,
                1.0 AS similarity_score,
                0 AS year_diff,
                'MATCHED' AS match_status
            FROM '{self.bronze_dir.as_posix()}/bronze_raw_movielens_links.parquet' l
            JOIN '{self.bronze_dir.as_posix()}/bronze_raw_movielens_movies.parquet' m
              ON l.movielens_movie_id = m.movielens_movie_id
            WHERE l.tmdb_id IS NOT NULL;
        """)

    # Đối khớp mờ một bảng Wikipedia với tập ứng viên gốc bằng Jaro-Winkler kết hợp ràng buộc chênh lệch năm.
    def resolve_wikipedia_table(
        self,
        table_filename: str,
        source_name: str,
        id_col_expr: str,
        title_col: str = "title",
        year_col: str = "release_year",
    ):
        """
        Doi khop bang Wikipedia vao Master Pool bang Fuzzy Matching Jaro-Winkler:
        - similarity >= threshold (0.88)
        - abs(year_source - year_pool) <= max_year_diff (1)
        """
        query = f"""
            WITH src AS (
                SELECT 
                    {id_col_expr} AS rec_id,
                    {title_col} AS src_title,
                    lower(trim({title_col})) AS norm_title,
                    CAST({year_col} AS INT) AS src_year
                FROM '{self.bronze_dir.as_posix()}/{table_filename}'
                WHERE {title_col} IS NOT NULL
            ),
            scored_candidates AS (
                SELECT 
                    s.rec_id,
                    s.src_title,
                    s.src_year,
                    p.tmdb_id,
                    p.title AS matched_title,
                    p.release_year AS matched_year,
                    abs(s.src_year - p.release_year) AS year_diff,
                    jaro_winkler_similarity(s.norm_title, p.norm_title) AS sim
                FROM src s
                JOIN temp_master_pool p
                  ON abs(s.src_year - p.release_year) <= {self.max_year_diff}
                WHERE jaro_winkler_similarity(s.norm_title, p.norm_title) >= {self.threshold}
            ),
            best_matches AS (
                SELECT *
                FROM scored_candidates
                QUALIFY row_number() OVER (PARTITION BY rec_id ORDER BY sim DESC, year_diff ASC) = 1
            )
            -- 1. Insert cac ban ghi khop thanh cong vao temp_entity_match
            INSERT INTO temp_entity_match
            SELECT 
                '{source_name}' AS source_name,
                b.rec_id AS source_record_id,
                b.src_title AS source_title,
                b.src_year AS source_year,
                b.tmdb_id,
                b.matched_title,
                b.matched_year,
                'fuzzy_jaro_winkler' AS match_method,
                b.sim AS similarity_score,
                b.year_diff,
                'MATCHED' AS match_status
            FROM best_matches b;

            -- 2. Insert cac ban ghi chua khop vao temp_entity_unresolved
            WITH src AS (
                SELECT 
                    {id_col_expr} AS rec_id,
                    {title_col} AS src_title,
                    lower(trim({title_col})) AS norm_title,
                    CAST({year_col} AS INT) AS src_year
                FROM '{self.bronze_dir.as_posix()}/{table_filename}'
                WHERE {title_col} IS NOT NULL
            )
            INSERT INTO temp_entity_unresolved
            SELECT 
                '{source_name}' AS source_name,
                s.rec_id AS source_record_id,
                s.src_title AS source_title,
                s.src_year AS source_year,
                NULL::BIGINT AS best_candidate_tmdb_id,
                NULL::VARCHAR AS best_candidate_title,
                0.0 AS similarity_score,
                NULL::INT AS year_diff,
                'similarity_below_threshold_or_no_candidate' AS unresolved_reason
            FROM src s
            WHERE s.rec_id NOT IN (
                SELECT source_record_id FROM temp_entity_match WHERE source_name = '{source_name}'
            );
        """
        self.conn.execute(query)

    # Đối khớp mờ tập phim Kaggle với tập ứng viên gốc theo tên phim và năm phát hành.
    def resolve_kaggle(self):
        """
        Doi khop bo du lieu Kaggle (4,000 phim 1980-2001) vao Master Pool:
        - So sanh name va year
        - Thoa man similarity >= threshold (0.88) va abs(year - release_year) <= 1
        """
        query = f"""
            WITH src AS (
                SELECT 
                    CAST(row_number() OVER () AS VARCHAR) AS rec_id,
                    name AS src_title,
                    lower(trim(name)) AS norm_title,
                    CAST(year AS INT) AS src_year
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_kaggle_movies_dataset.parquet'
                WHERE name IS NOT NULL
            ),
            scored_candidates AS (
                SELECT 
                    s.rec_id,
                    s.src_title,
                    s.src_year,
                    p.tmdb_id,
                    p.title AS matched_title,
                    p.release_year AS matched_year,
                    abs(s.src_year - p.release_year) AS year_diff,
                    jaro_winkler_similarity(s.norm_title, p.norm_title) AS sim
                FROM src s
                JOIN temp_master_pool p
                  ON abs(s.src_year - p.release_year) <= {self.max_year_diff}
                WHERE jaro_winkler_similarity(s.norm_title, p.norm_title) >= {self.threshold}
            ),
            best_matches AS (
                SELECT *
                FROM scored_candidates
                QUALIFY row_number() OVER (PARTITION BY rec_id ORDER BY sim DESC, year_diff ASC) = 1
            )
            INSERT INTO temp_entity_match
            SELECT 
                'kaggle' AS source_name,
                b.rec_id AS source_record_id,
                b.src_title AS source_title,
                b.src_year AS source_year,
                b.tmdb_id,
                b.matched_title,
                b.matched_year,
                'fuzzy_jaro_winkler' AS match_method,
                b.sim AS similarity_score,
                b.year_diff,
                'MATCHED' AS match_status
            FROM best_matches b;

            -- Kaggle unresolved
            WITH src AS (
                SELECT 
                    CAST(row_number() OVER () AS VARCHAR) AS rec_id,
                    name AS src_title,
                    lower(trim(name)) AS norm_title,
                    CAST(year AS INT) AS src_year
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_kaggle_movies_dataset.parquet'
                WHERE name IS NOT NULL
            )
            INSERT INTO temp_entity_unresolved
            SELECT 
                'kaggle' AS source_name,
                s.rec_id AS source_record_id,
                s.src_title AS source_title,
                s.src_year AS source_year,
                NULL::BIGINT AS best_candidate_tmdb_id,
                NULL::VARCHAR AS best_candidate_title,
                0.0 AS similarity_score,
                NULL::INT AS year_diff,
                'similarity_below_threshold_or_no_candidate' AS unresolved_reason
            FROM src s
            WHERE s.rec_id NOT IN (
                SELECT source_record_id FROM temp_entity_match WHERE source_name = 'kaggle'
            );
        """
        self.conn.execute(query)

    # Điều phối toàn bộ quy trình đối khớp đa nguồn và xuất hai tệp kiểm toán silver_entity_match và silver_entity_unresolved.
    def run_all(self):
        """Thuc thi toan bo quy trinh doi khop tat ca 5 nguon du lieu."""
        print("[*] [Entity Resolution] Khoi tao Master Candidate Pool...")
        self.init_master_pool()

        print("[*] [Entity Resolution] Exact Matching OMDb...")
        self.resolve_omdb()

        print("[*] [Entity Resolution] Exact Matching MovieLens Links...")
        self.resolve_movielens_links()

        print("[*] [Entity Resolution] Fuzzy Matching Wikipedia Benchmarks...")
        self.resolve_wikipedia_table(
            "bronze_raw_wikipedia_highest_grossing.parquet",
            "wikipedia_highest_grossing",
            "CAST(rank AS VARCHAR)",
        )
        self.resolve_wikipedia_table(
            "bronze_raw_wikipedia_most_expensive.parquet",
            "wikipedia_most_expensive",
            "CAST(rank AS VARCHAR)",
        )
        self.resolve_wikipedia_table(
            "bronze_raw_wikipedia_afi_100.parquet",
            "wikipedia_afi_100",
            "CAST(rank AS VARCHAR)",
        )
        self.resolve_wikipedia_table(
            "bronze_raw_wikipedia_animated.parquet",
            "wikipedia_animated",
            "CAST(rank AS VARCHAR)",
        )
        self.resolve_wikipedia_table(
            "bronze_raw_wikipedia_franchise_movies.parquet",
            "wikipedia_franchise_movies",
            "franchise_name || '_' || title || '_' || CAST(release_year AS VARCHAR)",
        )
        self.resolve_wikipedia_table(
            "bronze_raw_wikipedia_oscars.parquet",
            "wikipedia_oscars",
            "title || '_' || CAST(CAST(release_year AS INT) AS VARCHAR)",
            year_col="CAST(release_year AS INT)",
        )

        print("[*] [Entity Resolution] Fuzzy Matching Kaggle Movies...")
        self.resolve_kaggle()

        # Xuat 2 bang audit Parquet
        match_out = self.silver_dir / "silver_entity_match.parquet"
        unres_out = self.silver_dir / "silver_entity_unresolved.parquet"

        self.conn.execute(f"""
            COPY (SELECT * FROM temp_entity_match) 
            TO '{match_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        self.conn.execute(f"""
            COPY (SELECT * FROM temp_entity_unresolved) 
            TO '{unres_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)

        total_matched = self.conn.execute("SELECT count(*) FROM temp_entity_match").fetchone()[0]
        total_unresolved = self.conn.execute("SELECT count(*) FROM temp_entity_unresolved").fetchone()[0]
        print(f"[OK] [Entity Resolution] Hoan tat: {total_matched:,} matches, {total_unresolved:,} unresolved.")
