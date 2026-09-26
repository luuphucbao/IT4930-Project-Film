"""
Unit test kiem tra tinh toan ven du lieu tang Bronze (Bronze Layer Integrity Tests)
Kiem tra su ton tai cua cac tap Parquet da nguon (TMDB, MovieLens, Wikipedia, Kaggle),
2 cot metadata bat buoc (_ingested_at, _source_file) va chat luong du lieu.
Phu trach boi Module Leader P1 - IT4930
"""

import sys
import unittest
from pathlib import Path
import pandas as pd

# Them goc repo vao sys.path de import cac module
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import importlib
config_mod = importlib.import_module("src.01_data_pipeline.config")
ingestion_mod = importlib.import_module("src.01_data_pipeline.ingestion")

BRONZE_DIR = config_mod.BRONZE_DIR
MovieDataIngestionPipeline = ingestion_mod.MovieDataIngestionPipeline


class TestBronzeLakehouseIngestion(unittest.TestCase):
    """Kiem tra toan ven tang Bronze Lakehouse."""

    def test_kaggle_bronze_parquet(self):
        """Kiem tra tap du lieu Kaggle Movies Dataset tu dong duoc tai va luu sang Parquet."""
        kaggle_file = BRONZE_DIR / "bronze_raw_kaggle_movies_dataset.parquet"
        self.assertTrue(kaggle_file.exists(), f"Khong tim thay {kaggle_file}")
        self.assertGreater(kaggle_file.stat().st_size, 0)

        df = pd.read_parquet(kaggle_file)
        self.assertEqual(len(df), 4000, f"So luong dong Kaggle phai la 4000, nhan duoc: {len(df)}")
        self.assertIn("_ingested_at", df.columns)
        self.assertIn("_source_file", df.columns)
        self.assertIn("name", df.columns)
        self.assertIn("score", df.columns)
        self.assertIn("gross", df.columns)
        self.assertEqual(df["_ingested_at"].isnull().sum(), 0)

    def test_tmdb_genres_bronze(self):
        """Kiem tra tap du lieu TMDB Genres (19 the loai chuan theo TMDB API)."""
        genres_file = BRONZE_DIR / "bronze_raw_tmdb_genres.parquet"
        if genres_file.exists():
            df = pd.read_parquet(genres_file)
            self.assertEqual(len(df), 19, f"TMDB Genres phai co dung 19 the loai chuan, nhan duoc {len(df)}")
            self.assertIn("genre_id", df.columns)
            self.assertIn("genre_name", df.columns)
            self.assertIn("_ingested_at", df.columns)
            self.assertIn("_source_file", df.columns)

    def test_metadata_columns_format(self):
        """Kiem tra tat ca cac file Parquet hien co trong Bronze deu co 2 cot metadata."""
        parquet_files = list(BRONZE_DIR.glob("*.parquet"))
        self.assertGreater(len(parquet_files), 0, "Thu muc Bronze khong duoc rong")

        for p_file in parquet_files:
            df = pd.read_parquet(p_file)
            self.assertIn("_ingested_at", df.columns, f"{p_file.name} thieu _ingested_at")
            self.assertIn("_source_file", df.columns, f"{p_file.name} thieu _source_file")
            self.assertEqual(df["_ingested_at"].isnull().sum(), 0, f"{p_file.name} chua Null o _ingested_at")
            self.assertEqual(df["_source_file"].isnull().sum(), 0, f"{p_file.name} chua Null o _source_file")

    def test_wikipedia_oscars_and_animated_bronze(self):
        """Kiem tra tap du lieu Wikipedia Oscars va Animated Films."""
        oscars_file = BRONZE_DIR / "bronze_raw_wikipedia_oscars.parquet"
        if oscars_file.exists():
            df_oscars = pd.read_parquet(oscars_file)
            self.assertGreater(len(df_oscars), 1000, "Wikipedia Oscars phai co hon 1,000 phim")
            self.assertIn("awards", df_oscars.columns)
            self.assertIn("nominations", df_oscars.columns)
            self.assertIn("title", df_oscars.columns)

        anim_file = BRONZE_DIR / "bronze_raw_wikipedia_animated.parquet"
        if anim_file.exists():
            df_anim = pd.read_parquet(anim_file)
            self.assertGreaterEqual(len(df_anim), 50, "Wikipedia Animated phai co it nhat 50 phim")
            self.assertIn("worldwide_gross_usd", df_anim.columns)
            self.assertIn("title", df_anim.columns)

    def test_pipeline_instantiation(self):
        """Kiem tra khoi tao pipeline MovieDataIngestionPipeline."""
        pipeline = MovieDataIngestionPipeline(bronze_dir=BRONZE_DIR)
        self.assertEqual(pipeline.KAGGLE_DATASET_HANDLE, "ashishkumarjayswal/movies-updated-data")
        self.assertEqual(pipeline.KAGGLE_BRONZE_TABLE, "bronze_raw_kaggle_movies_dataset")
        self.assertTrue(hasattr(pipeline, "WIKI_OSCARS_URL"))
        self.assertTrue(hasattr(pipeline, "WIKI_ANIMATED_URL"))


if __name__ == "__main__":
    unittest.main()
