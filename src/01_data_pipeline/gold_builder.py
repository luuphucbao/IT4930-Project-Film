# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/gold_builder.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Xây dựng 10 bảng Star Schema tầng Gold (6 Dimension, 2 Fact, 2 Bridge) dạng Parquet từ dữ liệu tầng Silver và Bronze trên DuckDB.
# ==============================================================================

"""
Module Xay dung Cac Bang Tang Gold (Star Schema OLAP Marts) tren DuckDB
He thong Ho Du lieu Dien anh (Movie Intelligence Medallion Lakehouse)
Phu trach boi Module Leader P01 - IT4930

Kien truc Kimbal Star Schema bao gom:
- Fact Tables:
  1. fact_box_office_financials: Hop nhat tai chinh, phong ve, ROI, giai thuong, chi so danh gia
  2. fact_movie_ratings: 32 trieu luot rating nguoi dung o muc hat chi tiet (Atomic Grain)
- Dimension Tables:
  3. dim_movie: Danh muc phim chuan hoa (TMDB, IMDb, Wikidata, MovieLens IDs)
  4. dim_person: Dien vien, dao dien, doan lam phim (239k credits)
  5. dim_genre: 19 the loai phim chuan quoc te
  6. dim_franchise: 20 vu tru dien anh lon nhat the gioi
  7. dim_user: Ho so 200,948 nguoi dung danh gia MovieLens
  8. dim_date: Chieu thoi gian 47,800+ ngay tu 1900 den 2030
- Bridge Tables:
  9. bridge_movie_genre: Quan he n-n giua phim va the loai
  10. bridge_movie_person: Quan he n-n giua phim va nhan su credits

Tuan thu chat che: KHONG chong lan sang P02 (Khong chua Feature Store hay Drift Monitoring).
"""

from pathlib import Path
from typing import Optional
import duckdb

try:
    from .config import BRONZE_DIR, SILVER_DIR, GOLD_DIR, ensure_directories
except ImportError:
    from config import BRONZE_DIR, SILVER_DIR, GOLD_DIR, ensure_directories


# [P01-GOLD-STAR-SCHEMA] Xây dựng 10 bảng Gold Star Schema (dim_*, bridge_*, fact_box_office_financials, fact_movie_ratings)
class GoldLayerBuilder:
    """Lop xay dung toan bo cac bang Star Schema tang Gold vao data/03_gold/."""

    # Khởi tạo trình xây dựng tầng Gold với kết nối DuckDB và các đường dẫn thư mục Medallion.
    def __init__(self, conn: Optional[duckdb.DuckDBPyConnection] = None):
        ensure_directories()
        self.conn = conn or duckdb.connect()
        self.bronze_dir = Path(BRONZE_DIR)
        self.silver_dir = Path(SILVER_DIR)
        self.gold_dir = Path(GOLD_DIR)

    # Tạo bảng chiều thời gian dim_date từ 1900 đến 2030 kèm cờ cuối tuần, mùa phim hè và mùa lễ cuối năm.
    def build_dim_date(self):
        """
        1. dim_date.parquet:
        Bang chieu thoi gian chuan hoa sinh tu dong tu 1900-01-01 den 2030-12-31.
        Tich hop cac co nghiep vu dien anh: is_summer_season (mua phim he), is_holiday_season (cuoi nam).
        """
        out_path = self.gold_dir / "dim_date.parquet"
        self.conn.execute(f"""
            COPY (
                SELECT 
                    TRY_CAST(strftime(d, '%Y%m%d') AS INT) AS date_key,
                    d::DATE AS full_date,
                    EXTRACT(year FROM d)::INT AS year,
                    EXTRACT(quarter FROM d)::INT AS quarter,
                    EXTRACT(month FROM d)::INT AS month,
                    strftime(d, '%B') AS month_name,
                    EXTRACT(day FROM d)::INT AS day_of_month,
                    EXTRACT(isodow FROM d)::INT AS day_of_week,
                    strftime(d, '%A') AS day_name,
                    CASE WHEN EXTRACT(isodow FROM d) IN (6, 7) THEN TRUE ELSE FALSE END AS is_weekend,
                    CASE WHEN EXTRACT(month FROM d) IN (5, 6, 7) THEN TRUE ELSE FALSE END AS is_summer_season,
                    CASE WHEN EXTRACT(month FROM d) IN (11, 12) THEN TRUE ELSE FALSE END AS is_holiday_season
                FROM range(DATE '1900-01-01', DATE '2031-01-01', INTERVAL 1 DAY) tbl(d)
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] dim_date: {count:,} ngay")

    # Tạo bảng chiều phim dim_movie hợp nhất danh mục TMDB với kho lịch sử MovieLens và IMDb basics.
    def build_dim_movie(self):
        """
        2. dim_movie.parquet:
        Bang chieu thong tin phim chuan hoa gom cac khoa dinh danh lien nguon va sieu du lieu TMDB.
        Mo rong ket hop kho phim lich su MovieLens 32M (1874-2023) giup phu song 99.99% tap danh gia ratings.
        """
        out_path = self.gold_dir / "dim_movie.parquet"
        self.conn.execute(f"""
            COPY (
                WITH tmdb_movies AS (
                    SELECT 
                        m.tmdb_id AS movie_key,
                        m.imdb_id,
                        ids.wikidata_id,
                        ids.movielens_movie_id,
                        m.movie_title AS title,
                        m.original_title,
                        m.overview,
                        TRY_CAST(m.release_date AS DATE) AS release_date,
                        m.release_year,
                        m.original_language,
                        m.runtime,
                        m.status,
                        m.tagline,
                        m.collection_id,
                        m.collection_name,
                        m.poster_path,
                        m.backdrop_path,
                        COALESCE(m.adult, FALSE) AS is_adult,
                        'tmdb_2026' AS catalog_source
                    FROM '{self.silver_dir.as_posix()}/silver_movie.parquet' m
                    LEFT JOIN '{self.silver_dir.as_posix()}/silver_movie_ids.parquet' ids 
                      ON m.tmdb_id = ids.tmdb_id
                ),
                ml_supplemental AS (
                    SELECT 
                        CAST(l.tmdb_id AS BIGINT) AS movie_key,
                        'tt' || lpad(CAST(l.imdb_id AS VARCHAR), 7, '0') AS imdb_id,
                        NULL::VARCHAR AS wikidata_id,
                        l.movielens_movie_id,
                        COALESCE(ib.primary_title, trim(regexp_replace(
                            regexp_replace(trim(m.movielens_title), '\\s*\\(\\d{{4}}\\).*$', ''),
                            '^(.*?),\\s*(The|A|An)$',
                            '\\2 \\1',
                            'i'
                        ))) AS title,
                        COALESCE(ib.original_title, m.movielens_title) AS original_title,
                        NULL::VARCHAR AS overview,
                        TRY_CAST(COALESCE(ib.start_year, TRY_CAST(regexp_extract(trim(m.movielens_title), '\\((\\d{{4}})\\)', 1) AS INT)) || '-01-01' AS DATE) AS release_date,
                        COALESCE(ib.start_year, TRY_CAST(regexp_extract(trim(m.movielens_title), '\\((\\d{{4}})\\)', 1) AS INT)) AS release_year,
                        'en' AS original_language,
                        ib.runtime_minutes AS runtime,
                        'Released' AS status,
                        NULL::VARCHAR AS tagline,
                        NULL::BIGINT AS collection_id,
                        NULL::VARCHAR AS collection_name,
                        NULL::VARCHAR AS poster_path,
                        NULL::VARCHAR AS backdrop_path,
                        COALESCE(ib.is_adult = 1, FALSE) AS is_adult,
                        'movielens_archive' AS catalog_source
                    FROM '{self.bronze_dir.as_posix()}/bronze_raw_movielens_movies.parquet' m
                    JOIN '{self.bronze_dir.as_posix()}/bronze_raw_movielens_links.parquet' l 
                      ON m.movielens_movie_id = l.movielens_movie_id
                    LEFT JOIN '{self.silver_dir.as_posix()}/silver_imdb_title_basics.parquet' ib
                      ON ('tt' || lpad(CAST(l.imdb_id AS VARCHAR), 7, '0')) = ib.imdb_id
                    WHERE l.tmdb_id IS NOT NULL 
                      AND CAST(l.tmdb_id AS BIGINT) NOT IN (SELECT movie_key FROM tmdb_movies WHERE movie_key IS NOT NULL)
                    QUALIFY row_number() OVER (PARTITION BY CAST(l.tmdb_id AS BIGINT) ORDER BY l.movielens_movie_id ASC) = 1
                )
                SELECT * FROM tmdb_movies
                UNION ALL
                SELECT * FROM ml_supplemental
                ORDER BY movie_key
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] dim_movie: {count:,} ban ghi (TMDB + MovieLens historical archive)")

    # Tạo bảng chiều nhân sự dim_person xác định vai trò chính (Director/Actor/Producer/Writer/Crew) và tổng số credits.
    def build_dim_person(self):
        """
        3. dim_person.parquet:
        Bang chieu danh muc nhan su dien anh (dien vien, dao dien, nha san xuat, bien kich).
        """
        out_path = self.gold_dir / "dim_person.parquet"
        self.conn.execute(f"""
            COPY (
                WITH person_jobs AS (
                    SELECT 
                        person_id,
                        CASE 
                            WHEN bool_or(lower(COALESCE(job, '')) = 'director') THEN 'Director'
                            WHEN bool_or(credit_type = 'cast') THEN 'Actor'
                            WHEN bool_or(lower(COALESCE(job, '')) = 'producer') THEN 'Producer'
                            WHEN bool_or(lower(COALESCE(job, '')) IN ('screenplay', 'writer')) THEN 'Writer'
                            ELSE 'Crew'
                        END AS primary_role,
                        count(*)::INT AS total_credits
                    FROM '{self.silver_dir.as_posix()}/silver_movie_person.parquet'
                    GROUP BY person_id
                )
                SELECT 
                    p.person_id AS person_key,
                    p.person_name,
                    COALESCE(j.primary_role, 'Crew') AS primary_role,
                    COALESCE(j.total_credits, 1) AS total_credits
                FROM '{self.silver_dir.as_posix()}/silver_person.parquet' p
                LEFT JOIN person_jobs j ON p.person_id = j.person_id
                ORDER BY p.person_id
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] dim_person: {count:,} ban ghi")

    # Tạo bảng chiều thể loại dim_genre ánh xạ từ danh mục 19 thể loại chuẩn tầng Silver.
    def build_dim_genre(self):
        """
        4. dim_genre.parquet:
        Bang chieu 19 the loai phim chuan TMDB.
        """
        out_path = self.gold_dir / "dim_genre.parquet"
        self.conn.execute(f"""
            COPY (
                SELECT 
                    genre_id AS genre_key,
                    genre_name
                FROM '{self.silver_dir.as_posix()}/silver_genre.parquet'
                ORDER BY genre_id
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] dim_genre: {count:,} ban ghi")

    # Tạo bảng chiều thương hiệu điện ảnh dim_franchise kèm khóa thay thế xếp hạng doanh thu toàn cầu.
    def build_dim_franchise(self):
        """
        5. dim_franchise.parquet:
        Bang chieu 20 thuong hieu / vu tru dien anh hang dau the gioi tu Wikipedia.
        """
        out_path = self.gold_dir / "dim_franchise.parquet"
        self.conn.execute(f"""
            COPY (
                SELECT 
                    dense_rank() OVER (ORDER BY franchise_rank ASC, franchise_name ASC) AS franchise_key,
                    franchise_name,
                    franchise_rank,
                    total_worldwide_gross_usd,
                    num_films,
                    average_film_gross,
                    highest_grossing_film
                FROM '{self.silver_dir.as_posix()}/silver_franchise.parquet'
                ORDER BY franchise_rank
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] dim_franchise: {count:,} ban ghi")

    # Tạo bảng chiều người dùng dim_user tổng hợp số lượt, điểm trung bình và mốc thời gian đánh giá từ MovieLens.
    def build_dim_user(self):
        """
        6. dim_user.parquet:
        Bang chieu tong hop ho so 200,948 nguoi dung tu 32 trieu ratings MovieLens.
        """
        out_path = self.gold_dir / "dim_user.parquet"
        self.conn.execute(f"""
            COPY (
                SELECT 
                    movielens_user_id AS user_key,
                    count(*)::INT AS total_ratings,
                    round(avg(rating), 3)::DOUBLE AS avg_rating,
                    min(rating)::DOUBLE AS min_rating,
                    max(rating)::DOUBLE AS max_rating,
                    min(rating_date) AS first_rating_date,
                    max(rating_date) AS last_rating_date
                FROM '{self.silver_dir.as_posix()}/silver_ratings.parquet'
                GROUP BY movielens_user_id
                ORDER BY movielens_user_id
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] dim_user: {count:,} nguoi dung")

    # Xây dựng bảng sự kiện tài chính fact_box_office_financials hợp nhất TMDB, Kaggle, OMDb, IMDb, Wikipedia và tính profit, ROI, blockbuster.
    def build_fact_box_office_financials(self):
        """
        7. fact_box_office_financials.parquet:
        Bang su kien tai chinh phong ve toan cau, loi nhuan, ROI, diem so va co xep hang ky luc.
        Hop nhat du lieu tu TMDB (2026), Kaggle Movies Dataset (1980-2020), OMDb va Wikipedia Benchmarks.
        """
        out_path = self.gold_dir / "fact_box_office_financials.parquet"
        self.conn.execute(f"""
            COPY (
                WITH bench_flags AS (
                    SELECT 
                        tmdb_id,
                        bool_or(benchmark_type = 'highest_grossing') AS is_top_grossing,
                        bool_or(benchmark_type = 'most_expensive') AS is_most_expensive,
                        bool_or(benchmark_type = 'afi_100') AS is_afi_100,
                        bool_or(benchmark_type = 'oscars' AND awards_count > 0) AS is_oscar_winner,
                        bool_or(benchmark_type = 'animated') AS is_animated,
                        max(awards_count) AS oscar_awards,
                        max(nominations_count) AS oscar_nominations
                    FROM '{self.silver_dir.as_posix()}/silver_wikipedia_benchmarks.parquet'
                    WHERE tmdb_id IS NOT NULL
                    GROUP BY tmdb_id
                ),
                franchise_map AS (
                    SELECT 
                        fm.tmdb_id,
                        f.franchise_name,
                        dense_rank() OVER (ORDER BY f.franchise_name) AS franchise_key
                    FROM '{self.silver_dir.as_posix()}/silver_franchise_movie.parquet' fm
                    JOIN '{self.silver_dir.as_posix()}/silver_franchise.parquet' f 
                      ON fm.franchise_name = f.franchise_name
                    WHERE fm.tmdb_id IS NOT NULL
                    QUALIFY row_number() OVER (PARTITION BY fm.tmdb_id ORDER BY f.franchise_rank ASC) = 1
                ),
                kaggle_unique AS (
                    SELECT 
                        tmdb_id,
                        budget,
                        gross,
                        score,
                        votes,
                        year
                    FROM '{self.silver_dir.as_posix()}/silver_kaggle_movie.parquet'
                    WHERE tmdb_id IS NOT NULL
                    QUALIFY row_number() OVER (PARTITION BY tmdb_id ORDER BY gross DESC NULLS LAST) = 1
                ),
                combined_movies AS (
                    -- 1. Phim tu TMDB
                    SELECT 
                        m.tmdb_id AS movie_key,
                        TRY_CAST(strftime(TRY_CAST(m.release_date AS DATE), '%Y%m%d') AS INT) AS date_key,
                        fr.franchise_key,
                        COALESCE(NULLIF(m.budget, 0), k.budget) AS budget,
                        COALESCE(NULLIF(m.revenue, 0), k.gross) AS revenue,
                        e.box_office AS box_office_omdb,
                        m.popularity,
                        COALESCE(m.vote_average, k.score) AS vote_average,
                        COALESCE(m.vote_count, k.votes) AS vote_count,
                        e.metascore,
                        COALESCE(ir.average_rating, e.imdb_rating) AS imdb_rating,
                        COALESCE(ir.num_votes, e.imdb_votes) AS imdb_votes,
                        COALESCE(e.awards_count, bf.oscar_awards, 0) AS awards_count,
                        COALESCE(e.nominations_count, bf.oscar_nominations, 0) AS nominations_count,
                        COALESCE(bf.is_top_grossing, FALSE) AS is_top_grossing,
                        COALESCE(bf.is_most_expensive, FALSE) AS is_most_expensive,
                        COALESCE(bf.is_afi_100, FALSE) AS is_afi_100,
                        COALESCE(bf.is_oscar_winner, FALSE) AS is_oscar_winner,
                        COALESCE(bf.is_animated, FALSE) AS is_animated
                    FROM '{self.silver_dir.as_posix()}/silver_movie.parquet' m
                    LEFT JOIN '{self.silver_dir.as_posix()}/silver_movie_ids.parquet' ids 
                      ON m.tmdb_id = ids.tmdb_id
                    LEFT JOIN '{self.silver_dir.as_posix()}/silver_imdb_title_ratings.parquet' ir 
                      ON COALESCE(m.imdb_id, ids.imdb_id) = ir.imdb_id
                    LEFT JOIN kaggle_unique k ON m.tmdb_id = k.tmdb_id
                    LEFT JOIN '{self.silver_dir.as_posix()}/silver_movie_enrichment.parquet' e 
                      ON m.tmdb_id = e.tmdb_id
                    LEFT JOIN franchise_map fr 
                      ON m.tmdb_id = fr.tmdb_id
                    LEFT JOIN bench_flags bf 
                      ON m.tmdb_id = bf.tmdb_id

                    UNION ALL

                    -- 2. Phim lich su Kaggle da map tmdb_id nhung khong co trong dot crawl TMDB 2026
                    SELECT 
                        k.tmdb_id AS movie_key,
                        TRY_CAST(k.year || '0101' AS INT) AS date_key,
                        fr.franchise_key,
                        k.budget,
                        k.gross AS revenue,
                        NULL::DOUBLE AS box_office_omdb,
                        NULL::DOUBLE AS popularity,
                        k.score AS vote_average,
                        k.votes AS vote_count,
                        NULL::DOUBLE AS metascore,
                        ir.average_rating AS imdb_rating,
                        ir.num_votes AS imdb_votes,
                        COALESCE(bf.oscar_awards, 0) AS awards_count,
                        COALESCE(bf.oscar_nominations, 0) AS nominations_count,
                        COALESCE(bf.is_top_grossing, FALSE) AS is_top_grossing,
                        COALESCE(bf.is_most_expensive, FALSE) AS is_most_expensive,
                        COALESCE(bf.is_afi_100, FALSE) AS is_afi_100,
                        COALESCE(bf.is_oscar_winner, FALSE) AS is_oscar_winner,
                        COALESCE(bf.is_animated, FALSE) AS is_animated
                    FROM kaggle_unique k
                    LEFT JOIN '{self.silver_dir.as_posix()}/silver_movie_ids.parquet' ids 
                      ON k.tmdb_id = ids.tmdb_id
                    LEFT JOIN '{self.silver_dir.as_posix()}/silver_imdb_title_ratings.parquet' ir 
                      ON ids.imdb_id = ir.imdb_id
                    LEFT JOIN franchise_map fr ON k.tmdb_id = fr.tmdb_id
                    LEFT JOIN bench_flags bf ON k.tmdb_id = bf.tmdb_id
                    WHERE k.tmdb_id NOT IN (
                        SELECT tmdb_id FROM '{self.silver_dir.as_posix()}/silver_movie.parquet' WHERE tmdb_id IS NOT NULL
                    )
                )
                SELECT 
                    row_number() OVER () AS financial_key,
                    movie_key,
                    date_key,
                    franchise_key,
                    budget,
                    revenue,
                    box_office_omdb,
                    CASE 
                        WHEN revenue IS NOT NULL AND budget IS NOT NULL 
                        THEN revenue - budget 
                        ELSE NULL 
                    END AS profit,
                    CASE 
                        WHEN budget > 0 AND revenue IS NOT NULL 
                        THEN (revenue - budget) / budget 
                        ELSE NULL 
                    END AS roi,
                    CASE 
                        WHEN budget > 0 AND revenue IS NOT NULL AND ((revenue - budget) / budget) >= 2.5 
                        THEN TRUE
                        WHEN budget > 0 AND revenue IS NOT NULL 
                        THEN FALSE
                        ELSE NULL 
                    END AS is_blockbuster,
                    popularity,
                    vote_average,
                    vote_count,
                    metascore,
                    imdb_rating,
                    imdb_votes,
                    awards_count,
                    nominations_count,
                    is_top_grossing,
                    is_most_expensive,
                    is_afi_100,
                    is_oscar_winner,
                    is_animated
                FROM combined_movies
                ORDER BY movie_key
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] fact_box_office_financials: {count:,} ban ghi (TMDB + Kaggle Historical Box Office)")

    # Streaming bảng sự kiện fact_movie_ratings ở mức hạt chi tiết từng lượt đánh giá kèm khóa user_key, movie_key và date_key.
    def build_fact_movie_ratings(self, limit_rows: Optional[int] = None):
        """
        8. fact_movie_ratings.parquet:
        Bang su kien 32 trieu luot rating nguoi dung o muc hat chi tiet (Atomic Grain).
        Streaming truc tiep bang DuckDB COPY, lien ket ve user_key, movie_key va date_key.
        """
        out_path = self.gold_dir / "fact_movie_ratings.parquet"
        limit_clause = f"LIMIT {limit_rows}" if limit_rows else ""
        self.conn.execute(f"""
            COPY (
                SELECT 
                    row_number() OVER () AS rating_key,
                    movielens_user_id AS user_key,
                    tmdb_id AS movie_key,
                    movielens_movie_id,
                    TRY_CAST(strftime(rating_date, '%Y%m%d') AS INT) AS date_key,
                    rating,
                    rating_timestamp
                FROM '{self.silver_dir.as_posix()}/silver_ratings.parquet'
                {limit_clause}
            ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        count = self.conn.execute(f"SELECT count(*) FROM '{out_path.as_posix()}'").fetchone()[0]
        print(f"  [OK] fact_movie_ratings: {count:,} ban ghi")

    # Tạo hai bảng cầu nối quan hệ nhiều-nhiều bridge_movie_genre và bridge_movie_person cho Star Schema.
    def build_bridge_tables(self):
        """
        9. bridge_movie_genre.parquet & 10. bridge_movie_person.parquet:
        Hai bang cau noi quan he Many-to-Many trong Star Schema giua phim va the loai/nhan su.
        """
        b_genre_out = self.gold_dir / "bridge_movie_genre.parquet"
        b_person_out = self.gold_dir / "bridge_movie_person.parquet"

        # bridge_movie_genre
        self.conn.execute(f"""
            COPY (
                SELECT 
                    tmdb_id AS movie_key,
                    genre_id AS genre_key
                FROM '{self.silver_dir.as_posix()}/silver_movie_genre.parquet'
                ORDER BY tmdb_id, genre_id
            ) TO '{b_genre_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        print(f"  [OK] bridge_movie_genre: {self.conn.execute(f'SELECT count(*) FROM \"{b_genre_out.as_posix()}\"').fetchone()[0]:,} ban ghi")

        # bridge_movie_person
        self.conn.execute(f"""
            COPY (
                SELECT 
                    tmdb_id AS movie_key,
                    person_id AS person_key,
                    credit_type,
                    job,
                    character,
                    department,
                    credit_order
                FROM '{self.silver_dir.as_posix()}/silver_movie_person.parquet'
                ORDER BY tmdb_id, credit_order NULLS LAST
            ) TO '{b_person_out.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY);
        """)
        print(f"  [OK] bridge_movie_person: {self.conn.execute(f'SELECT count(*) FROM \"{b_person_out.as_posix()}\"').fetchone()[0]:,} ban ghi")

    # Điều phối xây dựng toàn bộ 10 bảng Star Schema tầng Gold (hỗ trợ giới hạn 50.000 ratings khi chạy nhanh).
    def build_all(self, skip_large_ratings: bool = False):
        """Thuc thi toan bo qua trinh xay dung Star Schema tang Gold."""
        print("[*] Bat dau xay dung cac bang Star Schema tang Gold (data/03_gold/)...")
        self.build_dim_date()
        self.build_dim_movie()
        self.build_dim_person()
        self.build_dim_genre()
        self.build_dim_franchise()
        self.build_dim_user()
        self.build_fact_box_office_financials()
        self.build_bridge_tables()

        if not skip_large_ratings:
            print("[*] Streaming toan bo 32M ratings vao fact_movie_ratings.parquet...")
            self.build_fact_movie_ratings()
        else:
            print("[!] Chay che do test sample (50,000 ratings)...")
            self.build_fact_movie_ratings(limit_rows=50000)

        print("[OK] Hoan tat xay dung toan bo 10 bang Star Schema tang Gold.")
