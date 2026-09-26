"""
Unit tests cho Pipeline Silver -> Gold & Star Schema (Module Leader P01 - IT4930)
Kiem tra tinh hop le cua cac bang Dimension, Fact, Bridge va tinh toan ven tham chieu khoa ngoai.
"""

import sys
from pathlib import Path
import pytest
import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import importlib
config_mod = importlib.import_module("src.01_data_pipeline.config")
conn_mod = importlib.import_module("src.01_data_pipeline.connection")

GOLD_DIR = config_mod.GOLD_DIR
DUCKDB_PATH = config_mod.DUCKDB_PATH
DuckDBManager = conn_mod.DuckDBManager


class TestGoldStarSchema:
    """Kiem tra cac file Parquet tang Gold va mo hinh Star Schema tren DuckDB."""

    EXPECTED_GOLD_FILES = [
        "dim_date.parquet",
        "dim_movie.parquet",
        "dim_person.parquet",
        "dim_genre.parquet",
        "dim_franchise.parquet",
        "dim_user.parquet",
        "fact_box_office_financials.parquet",
        "fact_movie_ratings.parquet",
        "bridge_movie_genre.parquet",
        "bridge_movie_person.parquet",
    ]

    def test_all_10_gold_parquet_files_exist(self):
        gold_dir = Path(GOLD_DIR)
        for fname in self.EXPECTED_GOLD_FILES:
            fpath = gold_dir / fname
            assert fpath.exists(), f"Thieu file Gold: {fname}"
            assert fpath.stat().st_size > 0, f"File Gold rong: {fname}"

    def test_dim_date_coverage(self):
        with DuckDBManager(DUCKDB_PATH, read_only=True) as conn:
            date_count = conn.execute("SELECT count(*) FROM dim_date").fetchone()[0]
            assert date_count >= 47800

            min_year, max_year = conn.execute("SELECT min(year), max(year) FROM dim_date").fetchone()
            assert min_year == 1900
            assert max_year == 2030

    def test_dim_movie_and_genres(self):
        with DuckDBManager(DUCKDB_PATH, read_only=True) as conn:
            movie_count = conn.execute("SELECT count(*) FROM dim_movie").fetchone()[0]
            assert movie_count >= 96000, f"dim_movie thieu ban ghi: {movie_count}"

            genre_count = conn.execute("SELECT count(*) FROM dim_genre").fetchone()[0]
            assert genre_count == 19

            franchise_count = conn.execute("SELECT count(*) FROM dim_franchise").fetchone()[0]
            assert franchise_count == 20

    def test_fact_financials_measures(self):
        with DuckDBManager(DUCKDB_PATH, read_only=True) as conn:
            fin_count = conn.execute("SELECT count(*) FROM fact_box_office_financials").fetchone()[0]
            assert fin_count >= 12000, f"fact_box_office_financials thieu ban ghi: {fin_count}"

            # Kiem tra logic tinh profit = revenue - budget
            diff_count = conn.execute("""
                SELECT count(*) 
                FROM fact_box_office_financials 
                WHERE budget IS NOT NULL AND revenue IS NOT NULL 
                  AND abs(profit - (revenue - budget)) > 0.01
            """).fetchone()[0]
            assert diff_count == 0

    def test_referential_integrity(self):
        """Kiem tra khong ton tai khoa ngoai mo coi giua Fact/Bridge ve Dimension."""
        with DuckDBManager(DUCKDB_PATH, read_only=True) as conn:
            # fact_box_office_financials -> dim_movie
            orphan_movie = conn.execute("""
                SELECT count(*) 
                FROM fact_box_office_financials f
                LEFT JOIN dim_movie d ON f.movie_key = d.movie_key
                WHERE d.movie_key IS NULL
            """).fetchone()[0]
            assert orphan_movie == 0

            # bridge_movie_genre -> dim_genre
            orphan_genre = conn.execute("""
                SELECT count(*) 
                FROM bridge_movie_genre b
                LEFT JOIN dim_genre g ON b.genre_key = g.genre_key
                WHERE g.genre_key IS NULL
            """).fetchone()[0]
            assert orphan_genre == 0

            # bridge_movie_person -> dim_person
            orphan_person = conn.execute("""
                SELECT count(*) 
                FROM bridge_movie_person b
                LEFT JOIN dim_person p ON b.person_key = p.person_key
                WHERE p.person_key IS NULL
            """).fetchone()[0]
            assert orphan_person == 0

    def test_ratings_match_rate(self):
        """Kiem tra ty le khop khoa giua fact_movie_ratings va dim_movie dat tren 99.9%."""
        with DuckDBManager(DUCKDB_PATH, read_only=True) as conn:
            match_stats = conn.execute("""
                SELECT 
                    count(r.rating) AS total_ratings,
                    count(d.movie_key) AS matched_ratings
                FROM fact_movie_ratings r
                LEFT JOIN dim_movie d ON r.movie_key = d.movie_key
            """).fetchone()
            total_r, matched_r = match_stats
            match_pct = (matched_r / total_r) * 100.0
            assert total_r == 32000204
            assert match_pct >= 99.9, f"Ty le khop ratings qua thap: {match_pct:.2f}%"
