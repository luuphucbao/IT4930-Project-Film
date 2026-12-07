# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/silver_builder.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Biến đổi và quan hệ hóa các tệp Parquet tầng Bronze thành các bảng chuẩn tầng Silver bằng DuckDB streaming COPY.
# ==============================================================================

"""
Module Xay dung Cac Bang Tang Silver cho Movie Intelligence Lakehouse (Bronze -> Silver)
Phu trach boi Module Leader P01 - IT4930
Chuyen doi va quan he hoa toan bo 18 tep Parquet thanh 18 bang Silver chuan theo Medallion Architecture.
Toi uu hoa bang DuckDB Vectorized Execution va Streaming COPY (khong tran RAM tren 32M ratings).
Tuan thu chat che: KHONG chong lan sang P02 (Khong chua Pandera contracts, Drift monitoring hay Feature Store).
"""

from pathlib import Path
from typing import Optional
import duckdb

try:
    from .config import BRONZE_DIR, SILVER_DIR, ensure_directories
except ImportError:
    from config import BRONZE_DIR, SILVER_DIR, ensure_directories


# [P01-BRONZE-TO-SILVER] Biến đổi 20 bảng Bronze -> Silver bằng DuckDB streaming COPY PARQUET & khử trùng lặp QUALIFY row_number()
class SilverLayerBuilder:
    """Lop xay dung toan bo cac quan he bang tang Silver vao data/02_silver/."""

    # Khởi tạo trình xây dựng tầng Silver với kết nối DuckDB và các đường dẫn thư mục Bronze, Silver.
    def __init__(self, conn: Optional[duckdb.DuckDBPyConnection] = None):
        ensure_directories()
        self.conn = conn or duckdb.connect()
        self.bronze_dir = Path(BRONZE_DIR)
        self.silver_dir = Path(SILVER_DIR)

    # Tạo bảng chủ silver_movie từ TMDB movies và details, khử trùng lặp tmdb_id và chuyển budget/revenue <= 0 về NULL.
    def build_silver_movie(self):
        """
        1. silver_movie.parquet:
        Bang Master Movie ket hop tu TMDB Movies va TMDB Details.
        - Khong trung lap tmdb_id.
        - budget <= 0 -> NULL, revenue <= 0 -> NULL theo Business Rules.
        - runtime, popularity, vote_average, vote_count hop le.
        """
        out_path = self.silver_dir / "silver_movie.parquet"
        self.conn.execute(f"""
            COPY (
                WITH m AS (
                    SELECT 
                        tmdb_id,
                        title AS movie_title,
                        original_title,
                        overview,
                        release_date,
                        TRY_CAST(strftime(TRY_CAST(release_date AS DATE), '%Y') AS INT) AS release_year,
                        popularity,
                        vote_average,
                        vote_count,
                        adult,
                        video,
                        original_language,
                        poster_path,
                        backdrop_path,
                        _ingested_at,
                        _source_file
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_movies.parquet'
                    QUALIFY row_number() OVER (PARTITION BY tmdb_id ORDER BY vote_count DESC) = 1
                ),
                d AS (
                    SELECT 
                        tmdb_id,
                        status,
                        runtime,
                        CASE WHEN budget > 0 THEN CAST(budget AS DOUBLE) ELSE NULL END AS budget,
                        CASE WHEN revenue > 0 THEN CAST(revenue AS DOUBLE) ELSE NULL END AS revenue,
                        homepage,
                        tagline,
                        imdb_id,
                        CASE 
                            WHEN belongs_to_collection IS NOT NULL 
                            THEN CAST(belongs_to_collection.id AS BIGINT) 
                            ELSE NULL 
                        END AS collection_id,
                        CASE 
                            WHEN belongs_to_collection IS NOT NULL 
                            THEN belongs_to_collection.name 
                            ELSE NULL 
                        END AS collection_name
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_details.parquet'
                    QUALIFY row_number() OVER (PARTITION BY tmdb_id ORDER BY _ingested_at DESC) = 1
                )
                SELECT 
                    m.tmdb_id,
                    d.imdb_id,
                    m.movie_title,
                    m.original_title,
                    m.overview,
                    m.release_date,
                    m.release_year,
                    m.original_language,
                    d.runtime,
                    d.budget,
                    d.revenue,
                    m.popularity,
                    m.vote_average,
                    m.vote_count,
                    m.adult,
                    d.status,
                    d.tagline,
                    d.homepage,
                    d.collection_id,
                    d.collection_name,
                    m.poster_path,
                    m.backdrop_path,
                    m._ingested_at,
                    m._source_file
                FROM m
                LEFT JOIN d ON m.tmdb_id = d.tmdb_id
                WHERE m.movie_title IS NOT NULL
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_movie: {count:,} ban ghi")

    # Tạo bảng ánh xạ mã định danh liên nguồn silver_movie_ids giữa TMDB, IMDb, Wikidata, MovieLens và mạng xã hội.
    def build_silver_movie_ids(self):
        """
        2. silver_movie_ids.parquet:
        Cau noi tat ca cac ma dinh danh da nguon (TMDB, IMDb, Wikidata, MovieLens, Socials).
        """
        out_path = self.silver_dir / "silver_movie_ids.parquet"
        self.conn.execute(f"""
            COPY (
                WITH ext AS (
                    SELECT 
                        tmdb_id,
                        imdb_id,
                        wikidata_id,
                        facebook_id,
                        instagram_id,
                        twitter_id
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_external_ids.parquet'
                    QUALIFY row_number() OVER (PARTITION BY tmdb_id ORDER BY _ingested_at DESC) = 1
                ),
                ml_links AS (
                    SELECT 
                        CAST(tmdb_id AS BIGINT) AS tmdb_id,
                        movielens_movie_id
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_movielens_links.parquet'
                    WHERE tmdb_id IS NOT NULL
                    QUALIFY row_number() OVER (PARTITION BY CAST(tmdb_id AS BIGINT) ORDER BY movielens_movie_id ASC) = 1
                )
                SELECT 
                    e.tmdb_id,
                    e.imdb_id,
                    e.wikidata_id,
                    l.movielens_movie_id,
                    e.facebook_id,
                    e.instagram_id,
                    e.twitter_id
                FROM ext e
                LEFT JOIN ml_links l ON e.tmdb_id = l.tmdb_id
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_movie_ids: {count:,} ban ghi")

    # Tách dữ liệu credits TMDB thành hai bảng quan hệ silver_person và silver_movie_person đã khử trùng lặp.
    def build_silver_credits_and_people(self):
        """
        3. silver_person.parquet & 4. silver_movie_person.parquet:
        Tach 239k dong credits thanh bang danh muc nguoi (person) va quan he phim-nguoi (movie_person).
        """
        person_out = self.silver_dir / "silver_person.parquet"
        movie_person_out = self.silver_dir / "silver_movie_person.parquet"

        # silver_person
        self.conn.execute(f"""
            COPY (
                SELECT 
                    person_id,
                    trim(person_name) AS person_name
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_credits.parquet'
                WHERE person_name IS NOT NULL AND trim(person_name) != ''
                GROUP BY person_id, trim(person_name)
                QUALIFY row_number() OVER (PARTITION BY person_id ORDER BY count(*) DESC) = 1
            ) TO '{person_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        p_count = self.conn.execute(f"SELECT count(*) FROM '{person_out.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_person: {p_count:,} ban ghi")

        # silver_movie_person
        self.conn.execute(f"""
            COPY (
                SELECT 
                    tmdb_id,
                    person_id,
                    credit_type,
                    job,
                    character,
                    department,
                    TRY_CAST(credit_order AS INT) AS credit_order
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_credits.parquet'
                WHERE person_id IS NOT NULL
                QUALIFY row_number() OVER (
                    PARTITION BY tmdb_id, person_id, credit_type, COALESCE(job, ''), COALESCE(character, '')
                    ORDER BY credit_order ASC NULLS LAST
                ) = 1
            ) TO '{movie_person_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        mp_count = self.conn.execute(f"SELECT count(*) FROM '{movie_person_out.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_movie_person: {mp_count:,} ban ghi")

    # Xây dựng danh mục thể loại silver_genre và bung mảng genre_ids thành bảng quan hệ silver_movie_genre.
    def build_silver_genres(self):
        """
        5. silver_genre.parquet & 6. silver_movie_genre.parquet:
        Danh muc 19 the loai chuan TMDB va quan he the loai phim.
        """
        genre_out = self.silver_dir / "silver_genre.parquet"
        movie_genre_out = self.silver_dir / "silver_movie_genre.parquet"

        # silver_genre
        self.conn.execute(f"""
            COPY (
                SELECT 
                    genre_id,
                    trim(genre_name) AS genre_name
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_genres.parquet'
                QUALIFY row_number() OVER (PARTITION BY genre_id ORDER BY _ingested_at DESC) = 1
            ) TO '{genre_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        g_count = self.conn.execute(f"SELECT count(*) FROM '{genre_out.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_genre: {g_count:,} ban ghi")

        # silver_movie_genre (unnest genre_ids list)
        self.conn.execute(f"""
            COPY (
                WITH unnested AS (
                    SELECT 
                        tmdb_id,
                        CAST(UNNEST(genre_ids) AS BIGINT) AS genre_id,
                        _ingested_at
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_movies.parquet'
                    WHERE genre_ids IS NOT NULL
                )
                SELECT 
                    tmdb_id,
                    genre_id
                FROM unnested
                QUALIFY row_number() OVER (PARTITION BY tmdb_id, genre_id ORDER BY _ingested_at DESC) = 1
            ) TO '{movie_genre_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        mg_count = self.conn.execute(f"SELECT count(*) FROM '{movie_genre_out.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_movie_genre: {mg_count:,} ban ghi")

    # Bung các mảng STRUCT lồng nhau từ TMDB details thành ba bảng silver_movie_company, silver_movie_country và silver_movie_language.
    def build_silver_nested_details(self):
        """
        7. silver_movie_company.parquet
        8. silver_movie_country.parquet
        9. silver_movie_language.parquet
        Explode cac truong STRUCT mang trong details sang cac bang quan he chuan.
        """
        comp_out = self.silver_dir / "silver_movie_company.parquet"
        ctry_out = self.silver_dir / "silver_movie_country.parquet"
        lang_out = self.silver_dir / "silver_movie_language.parquet"

        # Company
        self.conn.execute(f"""
            COPY (
                WITH exploded AS (
                    SELECT 
                        tmdb_id,
                        UNNEST(production_companies) AS comp
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_details.parquet'
                    WHERE production_companies IS NOT NULL
                )
                SELECT 
                    tmdb_id,
                    comp.id AS company_id,
                    trim(comp.name) AS company_name,
                    comp.origin_country AS origin_country
                FROM exploded
                WHERE comp.name IS NOT NULL
                QUALIFY row_number() OVER (PARTITION BY tmdb_id, comp.id ORDER BY comp.name) = 1
            ) TO '{comp_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        print(f"  [OK] silver_movie_company: {self.conn.execute(f'SELECT count(*) FROM \"{comp_out.as_posix()}\"').fetchone()[0]:,} ban ghi")

        # Country
        self.conn.execute(f"""
            COPY (
                WITH exploded AS (
                    SELECT 
                        tmdb_id,
                        UNNEST(production_countries) AS ctry
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_details.parquet'
                    WHERE production_countries IS NOT NULL
                )
                SELECT 
                    tmdb_id,
                    ctry.iso_3166_1 AS country_code,
                    trim(ctry.name) AS country_name
                FROM exploded
                WHERE ctry.iso_3166_1 IS NOT NULL
                QUALIFY row_number() OVER (PARTITION BY tmdb_id, ctry.iso_3166_1 ORDER BY ctry.name) = 1
            ) TO '{ctry_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        print(f"  [OK] silver_movie_country: {self.conn.execute(f'SELECT count(*) FROM \"{ctry_out.as_posix()}\"').fetchone()[0]:,} ban ghi")

        # Spoken language
        self.conn.execute(f"""
            COPY (
                WITH exploded AS (
                    SELECT 
                        tmdb_id,
                        UNNEST(spoken_languages) AS lang
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_tmdb_details.parquet'
                    WHERE spoken_languages IS NOT NULL
                )
                SELECT 
                    tmdb_id,
                    lang.iso_639_1 AS language_code,
                    trim(lang.english_name) AS language_name
                FROM exploded
                WHERE lang.iso_639_1 IS NOT NULL
                QUALIFY row_number() OVER (PARTITION BY tmdb_id, lang.iso_639_1 ORDER BY lang.english_name) = 1
            ) TO '{lang_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        print(f"  [OK] silver_movie_language: {self.conn.execute(f'SELECT count(*) FROM \"{lang_out.as_posix()}\"').fetchone()[0]:,} ban ghi")

    # Chuẩn hóa dữ liệu làm giàu từ OMDb thành silver_movie_enrichment, trích xuất điểm số, doanh thu và số giải thưởng/đề cử.
    def build_silver_movie_enrichment(self):
        """
        10. silver_movie_enrichment.parquet:
        Du lieu lam giau tu OMDb (Ratings, Metascore, BoxOffice, Awards wins & nominations).
        """
        out_path = self.silver_dir / "silver_movie_enrichment.parquet"
        self.conn.execute(f"""
            COPY (
                WITH omdb AS (
                    SELECT 
                        tmdb_id,
                        imdb_id,
                        omdb_title,
                        CASE WHEN rated IN ('N/A', '') THEN NULL ELSE rated END AS rated,
                        TRY_CAST(imdb_rating AS DOUBLE) AS imdb_rating,
                        TRY_CAST(regexp_replace(imdb_votes, '[,\\s]', '', 'g') AS BIGINT) AS imdb_votes,
                        TRY_CAST(metascore AS DOUBLE) AS metascore,
                        TRY_CAST(regexp_replace(box_office, '[$,\\s]', '', 'g') AS DOUBLE) AS box_office,
                        CASE WHEN director IN ('N/A', '') THEN NULL ELSE director END AS director_text,
                        CASE WHEN writer IN ('N/A', '') THEN NULL ELSE writer END AS writer_text,
                        CASE WHEN actors IN ('N/A', '') THEN NULL ELSE actors END AS actors_text,
                        CASE WHEN plot IN ('N/A', '') THEN NULL ELSE plot END AS plot,
                        CASE WHEN awards IN ('N/A', '') THEN NULL ELSE awards END AS awards_raw,
                        -- Regex extract wins
                        COALESCE(
                            TRY_CAST(regexp_extract(awards, 'Won\\s+(\\d+)\\s+Oscar', 1) AS INT), 0
                        ) + COALESCE(
                            TRY_CAST(regexp_extract(awards, '(\\d+)\\s+win', 1) AS INT), 0
                        ) AS awards_count,
                        -- Regex extract nominations
                        COALESCE(
                            TRY_CAST(regexp_extract(awards, 'Nominated\\s+for\\s+(\\d+)\\s+Oscar', 1) AS INT), 0
                        ) + COALESCE(
                            TRY_CAST(regexp_extract(awards, '(\\d+)\\s+nomination', 1) AS INT), 0
                        ) AS nominations_count
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_omdb_movies.parquet'
                    QUALIFY row_number() OVER (PARTITION BY imdb_id ORDER BY _ingested_at DESC) = 1
                )
                SELECT * FROM omdb
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_movie_enrichment: {count:,} ban ghi")

    # Streaming dữ liệu đánh giá MovieLens sang silver_ratings kèm ánh xạ tmdb_id, lọc điểm 0.5–5.0 và quy đổi ngày đánh giá.
    def build_silver_ratings(self, limit_rows: Optional[int] = None):
        """
        11. silver_ratings.parquet:
        Chuyen doi 32,000,204 danh gia MovieLens sang Silver bang streaming DuckDB COPY:
        - Anh xa tmdb_id qua links.parquet.
        - rating_date tu UNIX timestamp.
        - Khong load vao RAM qua Pandas, khong lam day bo nho.
        """
        out_path = self.silver_dir / "silver_ratings.parquet"
        limit_clause = f"LIMIT {limit_rows}" if limit_rows else ""
        self.conn.execute(f"""
            COPY (
                SELECT 
                    r.movielens_user_id,
                    r.movielens_movie_id,
                    CAST(l.tmdb_id AS BIGINT) AS tmdb_id,
                    CAST(r.rating AS DOUBLE) AS rating,
                    r.rating_timestamp,
                    TO_TIMESTAMP(r.rating_timestamp)::DATE AS rating_date
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_movielens_ratings.parquet' r
                LEFT JOIN '{self.bronze_dir.as_posix()}/bronze_raw_movielens_links.parquet' l
                  ON r.movielens_movie_id = l.movielens_movie_id
                WHERE r.rating >= 0.5 AND r.rating <= 5.0
                {limit_clause}
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_ratings: {count:,} ban ghi")

    # Làm sạch thẻ gắn tự do MovieLens sang silver_tags, loại bỏ thẻ rỗng, khử trùng lặp và ánh xạ tmdb_id.
    def build_silver_tags(self):
        """
        12. silver_tags.parquet:
        Chuyen doi 2,000,072 the nhan tu do MovieLens sang Silver:
        - Trim khoang trang, loai bo tag rong.
        - Anh xa tmdb_id qua links.parquet.
        - Giu nguyen thong tin ngu nghia (slang/tieng long) cho P05.
        """
        out_path = self.silver_dir / "silver_tags.parquet"
        self.conn.execute(f"""
            COPY (
                SELECT 
                    t.movielens_user_id,
                    t.movielens_movie_id,
                    CAST(l.tmdb_id AS BIGINT) AS tmdb_id,
                    trim(t.tag) AS tag,
                    t.tag_timestamp
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_movielens_tags.parquet' t
                LEFT JOIN '{self.bronze_dir.as_posix()}/bronze_raw_movielens_links.parquet' l
                  ON t.movielens_movie_id = l.movielens_movie_id
                WHERE t.tag IS NOT NULL AND trim(t.tag) != ''
                QUALIFY row_number() OVER (
                    PARTITION BY t.movielens_user_id, t.movielens_movie_id, trim(lower(t.tag)), t.tag_timestamp
                    ORDER BY t.tag_timestamp DESC
                ) = 1
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_tags: {count:,} ban ghi")

    # Tạo bảng danh mục thương hiệu silver_franchise và bảng phim thuộc thương hiệu silver_franchise_movie gắn tmdb_id từ Entity Resolution.
    def build_silver_franchises(self):
        """
        13. silver_franchise.parquet & 14. silver_franchise_movie.parquet:
        Danh muc 20 franchise va 217 phim franchise tu Wikipedia (gan tmdb_id da resolve).
        """
        f_out = self.silver_dir / "silver_franchise.parquet"
        fm_out = self.silver_dir / "silver_franchise_movie.parquet"

        # silver_franchise
        self.conn.execute(f"""
            COPY (
                SELECT 
                    franchise_name,
                    franchise_rank,
                    total_worldwide_gross_usd,
                    num_films,
                    average_film_gross,
                    highest_grossing_film
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_wikipedia_franchises.parquet'
                QUALIFY row_number() OVER (PARTITION BY franchise_name ORDER BY franchise_rank ASC) = 1
            ) TO '{f_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        print(f"  [OK] silver_franchise: {self.conn.execute(f'SELECT count(*) FROM \"{f_out.as_posix()}\"').fetchone()[0]:,} ban ghi")

        # silver_franchise_movie (gan tmdb_id tu silver_entity_match neu co)
        match_table = self.silver_dir / "silver_entity_match.parquet"
        match_expr = f"FROM '{match_table.as_posix()}'" if match_table.exists() else "FROM (SELECT NULL::VARCHAR AS source_record_id, NULL::BIGINT AS tmdb_id WHERE 1=0)"

        self.conn.execute(f"""
            COPY (
                WITH matches AS (
                    SELECT source_record_id, tmdb_id
                    {match_expr}
                    WHERE source_name = 'wikipedia_franchise_movies'
                )
                SELECT 
                    fm.franchise_name,
                    m.tmdb_id,
                    fm.title AS title_source,
                    fm.release_year,
                    fm.worldwide_gross_usd,
                    fm.movie_rank_in_franchise
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_wikipedia_franchise_movies.parquet' fm
                LEFT JOIN matches m
                  ON (fm.franchise_name || '_' || fm.title || '_' || CAST(fm.release_year AS VARCHAR)) = m.source_record_id
            ) TO '{fm_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        print(f"  [OK] silver_franchise_movie: {self.conn.execute(f'SELECT count(*) FROM \"{fm_out.as_posix()}\"').fetchone()[0]:,} ban ghi")

    # Hợp nhất 5 bảng chuẩn Wikipedia (highest_grossing, most_expensive, afi_100, animated, oscars) thành silver_wikipedia_benchmarks.
    def build_silver_wikipedia_benchmarks(self):
        """
        15. silver_wikipedia_benchmarks.parquet:
        Hop nhat 5 bo chi so chuan Wikipedia (AFI 100, Highest Grossing, Most Expensive, Animated, Oscars).
        """
        out_path = self.silver_dir / "silver_wikipedia_benchmarks.parquet"
        match_table = self.silver_dir / "silver_entity_match.parquet"
        match_expr = f"FROM '{match_table.as_posix()}'" if match_table.exists() else "FROM (SELECT NULL::VARCHAR AS source_name, NULL::VARCHAR AS source_record_id, NULL::BIGINT AS tmdb_id WHERE 1=0)"

        self.conn.execute(f"""
            COPY (
                WITH matches AS (
                    SELECT source_name, source_record_id, tmdb_id
                    {match_expr}
                ),
                hg AS (
                    SELECT 
                        'highest_grossing' AS benchmark_type,
                        m.tmdb_id,
                        b.title AS title_source,
                        CAST(b.release_year AS INT) AS release_year,
                        b.rank,
                        COALESCE(
                            TRY_CAST(
                                NULLIF(
                                    REPLACE(
                                        regexp_extract(CAST(b.worldwide_gross AS VARCHAR), '\\$\\s*([0-9,]+(?:\\.[0-9]+)?)', 1),
                                        ',',
                                        ''
                                    ),
                                    ''
                                ) AS DOUBLE
                            ),
                            b.worldwide_gross_usd
                        ) AS benchmark_metric_usd,
                        NULL::VARCHAR AS notes,
                        NULL::INT AS awards_count,
                        NULL::INT AS nominations_count
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_wikipedia_highest_grossing.parquet' b
                    LEFT JOIN matches m ON m.source_name = 'wikipedia_highest_grossing' AND m.source_record_id = CAST(b.rank AS VARCHAR)
                ),
                me AS (
                    SELECT 
                        'most_expensive' AS benchmark_type,
                        m.tmdb_id,
                        b.title AS title_source,
                        CAST(b.release_year AS INT) AS release_year,
                        b.rank,
                        b.cost_est_millions_usd * 1000000.0 AS benchmark_metric_usd,
                        b.cost_est_millions_raw AS notes,
                        NULL::INT AS awards_count,
                        NULL::INT AS nominations_count
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_wikipedia_most_expensive.parquet' b
                    LEFT JOIN matches m ON m.source_name = 'wikipedia_most_expensive' AND m.source_record_id = CAST(b.rank AS VARCHAR)
                ),
                afi AS (
                    SELECT 
                        'afi_100' AS benchmark_type,
                        m.tmdb_id,
                        b.title AS title_source,
                        CAST(b.release_year AS INT) AS release_year,
                        b.rank,
                        NULL::DOUBLE AS benchmark_metric_usd,
                        b.director AS notes,
                        NULL::INT AS awards_count,
                        NULL::INT AS nominations_count
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_wikipedia_afi_100.parquet' b
                    LEFT JOIN matches m ON m.source_name = 'wikipedia_afi_100' AND m.source_record_id = CAST(b.rank AS VARCHAR)
                ),
                anim AS (
                    SELECT 
                        'animated' AS benchmark_type,
                        m.tmdb_id,
                        b.title AS title_source,
                        CAST(b.release_year AS INT) AS release_year,
                        b.rank,
                        b.worldwide_gross_usd AS benchmark_metric_usd,
                        b.peak AS notes,
                        NULL::INT AS awards_count,
                        NULL::INT AS nominations_count
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_wikipedia_animated.parquet' b
                    LEFT JOIN matches m ON m.source_name = 'wikipedia_animated' AND m.source_record_id = CAST(b.rank AS VARCHAR)
                ),
                osc AS (
                    SELECT 
                        'oscars' AS benchmark_type,
                        m.tmdb_id,
                        b.title AS title_source,
                        CAST(b.release_year AS INT) AS release_year,
                        NULL::BIGINT AS rank,
                        NULL::DOUBLE AS benchmark_metric_usd,
                        NULL::VARCHAR AS notes,
                        CAST(b.awards AS INT) AS awards_count,
                        CAST(b.nominations AS INT) AS nominations_count
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_wikipedia_oscars.parquet' b
                    LEFT JOIN matches m 
                      ON m.source_name = 'wikipedia_oscars' 
                     AND m.source_record_id = (b.title || '_' || CAST(CAST(b.release_year AS INT) AS VARCHAR))
                )
                SELECT * FROM hg
                UNION ALL SELECT * FROM me
                UNION ALL SELECT * FROM afi
                UNION ALL SELECT * FROM anim
                UNION ALL SELECT * FROM osc
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_wikipedia_benchmarks: {count:,} ban ghi")

    # Làm sạch tập phim lịch sử Kaggle (kinh phí, doanh thu, thời lượng) và gắn tmdb_id từ kết quả Entity Resolution vào silver_kaggle_movie.
    def build_silver_kaggle_movie(self):
        """
        16. silver_kaggle_movie.parquet:
        Bo du lieu Kaggle 4,000 phim 1980-2001 sau khi lam sach va lien ket voi tmdb_id.
        """
        out_path = self.silver_dir / "silver_kaggle_movie.parquet"
        match_table = self.silver_dir / "silver_entity_match.parquet"
        match_expr = f"FROM '{match_table.as_posix()}'" if match_table.exists() else "FROM (SELECT NULL::VARCHAR AS source_record_id, NULL::BIGINT AS tmdb_id WHERE 1=0)"

        self.conn.execute(f"""
            COPY (
                WITH matches AS (
                    SELECT source_record_id, tmdb_id
                    {match_expr}
                    WHERE source_name = 'kaggle'
                ),
                raw_k AS (
                    SELECT 
                        CAST(row_number() OVER () AS VARCHAR) AS kaggle_key,
                        name,
                        rating,
                        genre,
                        CAST(year AS INT) AS year,
                        score,
                        votes,
                        director,
                        writer,
                        star,
                        country,
                        CASE WHEN budget > 0 THEN CAST(budget AS DOUBLE) ELSE NULL END AS budget,
                        CASE WHEN gross > 0 THEN CAST(gross AS DOUBLE) ELSE NULL END AS gross,
                        company,
                        TRY_CAST(regexp_replace("runtime,,", '[^0-9.]', '', 'g') AS DOUBLE)::INT AS runtime
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_kaggle_movies_dataset.parquet'
                    WHERE name IS NOT NULL
                )
                SELECT 
                    k.kaggle_key,
                    m.tmdb_id,
                    k.name,
                    k.year,
                    k.score,
                    k.votes,
                    k.budget,
                    k.gross,
                    k.runtime,
                    k.genre,
                    k.rating,
                    k.director,
                    k.writer,
                    k.star,
                    k.country,
                    k.company
                FROM raw_k k
                LEFT JOIN matches m ON k.kaggle_key = m.source_record_id
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_kaggle_movie: {count:,} ban ghi")

    # Xây dựng silver_imdb_title_basics (lọc bỏ tvEpisode) và silver_imdb_title_ratings từ bộ dữ liệu IMDb phi thương mại.
    def build_silver_imdb(self):
        """
        13. silver_imdb_title_basics.parquet & 14. silver_imdb_title_ratings.parquet:
        Chuan hoa va lam sach danh muc IMDb Non-Commercial Datasets:
        - silver_imdb_title_basics: Loc bo tap am truyen hinh (tvEpisode chiem 77.3%),
          chi giu lai phim dien anh ('movie', 'tvMovie') hoac cac tac pham co trong MovieLens links.
        - silver_imdb_title_ratings: Diem danh gia trung binh va so luot vote chinh chu tu IMDb.
        """
        basics_out = self.silver_dir / "silver_imdb_title_basics.parquet"
        ratings_out = self.silver_dir / "silver_imdb_title_ratings.parquet"

        # 1. silver_imdb_title_basics
        self.conn.execute(f"""
            COPY (
                SELECT 
                    tconst AS imdb_id,
                    title_type,
                    primary_title,
                    original_title,
                    is_adult,
                    TRY_CAST(start_year AS INT) AS start_year,
                    TRY_CAST(end_year AS INT) AS end_year,
                    TRY_CAST(runtime_minutes AS INT) AS runtime_minutes,
                    genres,
                    _ingested_at,
                    _source_file
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_imdb_title_basics.parquet'
                WHERE title_type IN ('movie', 'tvMovie')
                   OR tconst IN (
                       SELECT DISTINCT 'tt' || lpad(CAST(imdb_id AS VARCHAR), 7, '0') 
                       FROM '{self.bronze_dir.as_posix()}/bronze_raw_movielens_links.parquet'
                       WHERE imdb_id IS NOT NULL
                   )
            ) TO '{basics_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        b_count = self.conn.execute(f"SELECT count(*) FROM '{basics_out.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_imdb_title_basics: {b_count:,} ban ghi (da loc tap am tvEpisode)")

        # 2. silver_imdb_title_ratings
        self.conn.execute(f"""
            COPY (
                SELECT 
                    tconst AS imdb_id,
                    TRY_CAST(average_rating AS DOUBLE) AS average_rating,
                    TRY_CAST(num_votes AS BIGINT) AS num_votes,
                    _ingested_at,
                    _source_file
                FROM '{self.bronze_dir.as_posix()}/bronze_raw_imdb_title_ratings.parquet'
            ) TO '{ratings_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        r_count = self.conn.execute(f"SELECT count(*) FROM '{ratings_out.as_posix()}'").fetchone()[0]
        print(f"  [OK] silver_imdb_title_ratings: {r_count:,} ban ghi")

    # Điều phối xây dựng toàn bộ các bảng Parquet tầng Silver (hỗ trợ giới hạn 50.000 ratings khi chạy nhanh).
    def build_all(self, skip_large_ratings: bool = False):
        """Thuc thi toan bo qua trinh tao cac bang tang Silver."""
        print("[*] Bat dau xay dung tang Silver Lakehouse (data/02_silver/)...")
        self.build_silver_movie()
        self.build_silver_movie_ids()
        self.build_silver_credits_and_people()
        self.build_silver_genres()
        self.build_silver_nested_details()
        self.build_silver_movie_enrichment()
        self.build_silver_franchises()
        self.build_silver_wikipedia_benchmarks()
        self.build_silver_kaggle_movie()
        self.build_silver_imdb()
        self.build_silver_tags()

        if not skip_large_ratings:
            print("[*] Streaming 32M MovieLens ratings sang silver_ratings.parquet (DuckDB Vectorized)...")
            self.build_silver_ratings()
        else:
            print("[!] Bo qua streaming toan bo 32M ratings (sample 50,000 dong cho test mode)...")
            self.build_silver_ratings(limit_rows=50000)

        print("[OK] Hoan tat xay dung toan bo cac bang tang Silver.")
