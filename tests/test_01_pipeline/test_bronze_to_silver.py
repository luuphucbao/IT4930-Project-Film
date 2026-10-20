"""
Unit tests cho Pipeline Bronze -> Silver (Module Leader P01 - IT4930)
Kiem tra tinh hop le cua cac ham lam sach, cac bang Silver Parquet va CSDL DuckDB.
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
cleaning_mod = importlib.import_module("src.01_data_pipeline.cleaning")
conn_mod = importlib.import_module("src.01_data_pipeline.connection")

SILVER_DIR = config_mod.SILVER_DIR
DUCKDB_PATH = config_mod.DUCKDB_PATH
MovieDataCleaner = cleaning_mod.MovieDataCleaner
DuckDBManager = conn_mod.DuckDBManager


class TestMovieDataCleaner:
    """Kiem tra cac ham lam sach va chuan hoa du lieu."""

    def test_normalize_nfc(self):
        raw = "  Avatar  \n"
        assert MovieDataCleaner.normalize_nfc(raw) == "Avatar"
        assert MovieDataCleaner.normalize_nfc("N/A") is None
        assert MovieDataCleaner.normalize_nfc("") is None
        assert MovieDataCleaner.normalize_nfc(None) is None

    def test_normalize_title_for_matching(self):
        assert MovieDataCleaner.normalize_title_for_matching("Shining, The (1980)") == "the shining"
        assert MovieDataCleaner.normalize_title_for_matching("Matrix, The") == "the matrix"
        assert MovieDataCleaner.normalize_title_for_matching("Toy Story (1995)") == "toy story"
        assert MovieDataCleaner.normalize_title_for_matching("Avatar: The Way of Water") == "avatar the way of water"

    def test_format_imdb_id(self):
        assert MovieDataCleaner.format_imdb_id(114709) == "tt0114709"
        assert MovieDataCleaner.format_imdb_id("114709") == "tt0114709"
        assert MovieDataCleaner.format_imdb_id("tt0114709") == "tt0114709"
        assert MovieDataCleaner.format_imdb_id(None) is None

    def test_clean_financial(self):
        assert MovieDataCleaner.clean_financial("$1,250,000.50") == 1250000.5
        assert MovieDataCleaner.clean_financial(0) is None
        assert MovieDataCleaner.clean_financial(-500) is None
        assert MovieDataCleaner.clean_financial("N/A") is None

    def test_clean_runtime(self):
        assert MovieDataCleaner.clean_runtime("142 min") == 142
        assert MovieDataCleaner.clean_runtime("146.0,") == 146
        assert MovieDataCleaner.clean_runtime(120) == 120
        assert MovieDataCleaner.clean_runtime("N/A") is None

    def test_parse_awards(self):
        wins, noms = MovieDataCleaner.parse_awards("Won 3 Oscars. Another 45 wins & 89 nominations.")
        assert wins == 48
        assert noms == 89

        wins2, noms2 = MovieDataCleaner.parse_awards("1 nomination total")
        assert wins2 == 0
        assert noms2 == 1

        wins3, noms3 = MovieDataCleaner.parse_awards("N/A")
        assert wins3 == 0
        assert noms3 == 0


class TestSilverLakehouseArtifacts:
    """Kiem tra cac file Parquet tang Silver va CSDL DuckDB."""

    EXPECTED_SILVER_FILES = [
        "silver_movie.parquet",
        "silver_movie_ids.parquet",
        "silver_person.parquet",
        "silver_movie_person.parquet",
        "silver_genre.parquet",
        "silver_movie_genre.parquet",
        "silver_movie_company.parquet",
        "silver_movie_country.parquet",
        "silver_movie_language.parquet",
        "silver_movie_enrichment.parquet",
        "silver_ratings.parquet",
        "silver_tags.parquet",
        "silver_franchise.parquet",
        "silver_franchise_movie.parquet",
        "silver_wikipedia_benchmarks.parquet",
        "silver_kaggle_movie.parquet",
        "silver_entity_match.parquet",
        "silver_entity_unresolved.parquet",
        "silver_imdb_title_basics.parquet",
        "silver_imdb_title_ratings.parquet",
    ]

    def test_all_silver_parquet_files_exist(self):
        silver_dir = Path(SILVER_DIR)
        for fname in self.EXPECTED_SILVER_FILES:
            fpath = silver_dir / fname
            assert fpath.exists(), f"Thieu file Silver: {fname}"
            assert fpath.stat().st_size > 0, f"File Silver rong: {fname}"

    def test_duckdb_views_queryable(self):
        db_path = Path(DUCKDB_PATH)
        assert db_path.exists(), "Chua tao file movie_lakehouse.duckdb"

        with DuckDBManager(db_path, read_only=True) as conn:
            # Kiem tra silver_movie co dung 11,757 dong (TMDB batch 2026 + Top 3000 MovieLens cohort)
            movie_count = conn.execute("SELECT count(*) FROM silver_movie").fetchone()[0]
            assert movie_count == 11757

            # Kiem tra silver_genre co 19 the loai chuan
            genre_count = conn.execute("SELECT count(*) FROM silver_genre").fetchone()[0]
            assert genre_count == 19

            # Kiem tra entity match
            match_count = conn.execute("SELECT count(*) FROM silver_entity_match").fetchone()[0]
            assert match_count > 80000

            # Kiem tra budget = 0 da duoc nullify
            zero_budget_count = conn.execute(
                "SELECT count(*) FROM silver_movie WHERE budget <= 0"
            ).fetchone()[0]
            assert zero_budget_count == 0

            # Kiem tra silver_imdb_title_basics va silver_imdb_title_ratings da duoc tao va loc tap am
            imdb_basics_count = conn.execute("SELECT count(*) FROM silver_imdb_title_basics").fetchone()[0]
            assert imdb_basics_count > 900000

            imdb_ratings_count = conn.execute("SELECT count(*) FROM silver_imdb_title_ratings").fetchone()[0]
            assert imdb_ratings_count > 1700000

