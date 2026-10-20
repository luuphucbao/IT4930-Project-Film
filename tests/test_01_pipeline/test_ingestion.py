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
        self.assertTrue(hasattr(pipeline, "crawl_tmdb_for_movielens_cohort"))

    def test_fetch_tmdb_movies_params(self):
        """Kiem tra fetch_tmdb_movies nhan cac tham so start_year, end_year, pages_per_year (Goi 1)."""
        import inspect
        pipeline = MovieDataIngestionPipeline(bronze_dir=BRONZE_DIR)
        sig = inspect.signature(pipeline.fetch_tmdb_movies)
        self.assertIn("start_year", sig.parameters)
        self.assertIn("end_year", sig.parameters)
        self.assertIn("pages_per_year", sig.parameters)

    def test_crawl_movielens_cohort_mock(self):
        """Kiem tra phuong thuc crawl_tmdb_for_movielens_cohort xu ly hop le voi mocked API (Goi 1)."""
        from unittest.mock import MagicMock
        pipeline = MovieDataIngestionPipeline(bronze_dir=BRONZE_DIR, resume=False)
        pipeline._tmdb_get = MagicMock(return_value={
            "id": 278,
            "title": "The Shawshank Redemption",
            "original_title": "The Shawshank Redemption",
            "overview": "Imprisoned in the 1940s...",
            "release_date": "1994-09-23",
            "popularity": 140.5,
            "vote_average": 8.7,
            "vote_count": 26000,
            "adult": False,
            "video": False,
            "original_language": "en",
            "genres": [{"id": 18, "name": "Drama"}, {"id": 80, "name": "Crime"}],
            "status": "Released",
            "runtime": 142,
            "budget": 25000000,
            "revenue": 28341469,
            "imdb_id": "tt0111161",
            "credits": {
                "cast": [{"id": 504, "name": "Tim Robbins", "character": "Andy Dufresne", "order": 0}],
                "crew": [{"id": 4027, "name": "Frank Darabont", "job": "Director", "department": "Directing"}]
            },
            "external_ids": {"imdb_id": "tt0111161", "wikidata_id": "Q172241"}
        })

        import tempfile
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            # Tao gia lap links
            links_df = pd.DataFrame([
                {"movielens_movie_id": 318, "imdb_id": 111161, "tmdb_id": 278.0, "_ingested_at": "2026-01-01", "_source_file": "links.parquet"}
            ])
            links_df.to_parquet(tmp_path / "bronze_raw_movielens_links.parquet", index=False)

            test_pipe = MovieDataIngestionPipeline(bronze_dir=tmp_path, resume=False)
            test_pipe._tmdb_get = pipeline._tmdb_get

            res = test_pipe.crawl_tmdb_for_movielens_cohort(top_n=1)
            self.assertIn("bronze_raw_tmdb_movies", res)
            self.assertIn("bronze_raw_tmdb_details", res)
            self.assertIn("bronze_raw_tmdb_credits", res)
            self.assertIn("bronze_raw_tmdb_external_ids", res)

            # Kiem tra file Parquet sinh ra trong Bronze
            self.assertTrue((tmp_path / "bronze_raw_tmdb_movies.parquet").exists())
            self.assertTrue((tmp_path / "bronze_raw_tmdb_details.parquet").exists())
            df_m = pd.read_parquet(tmp_path / "bronze_raw_tmdb_movies.parquet")
            self.assertEqual(len(df_m), 1)
            self.assertEqual(df_m.iloc[0]["tmdb_id"], 278)
            self.assertEqual(df_m.iloc[0]["_source_file"], "bronze_raw_tmdb_movies.parquet")


if __name__ == "__main__":
    unittest.main()

