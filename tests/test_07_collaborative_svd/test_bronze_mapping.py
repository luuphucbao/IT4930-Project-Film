"""Tests Bronze -> canonical movie_key mapping using Gold's resolved ID bridge."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import duckdb
import pytest

open_rating_source = importlib.import_module("src.07_collaborative_svd.data").open_rating_source


def _write_parquet(con: duckdb.DuckDBPyConnection, table: str, path: Path) -> None:
    safe_path = str(path).replace("'", "''")
    con.execute(f"COPY {table} TO '{safe_path}' (FORMAT PARQUET)")


def _make_fixture(root: Path, conflicting: bool = False) -> Path:
    bronze_dir = root / "data/01_bronze"
    gold_dir = root / "data/03_gold"
    bronze_dir.mkdir(parents=True)
    gold_dir.mkdir(parents=True)
    ratings_path = bronze_dir / "bronze_raw_movielens_ratings.parquet"
    con = duckdb.connect()
    con.execute("""
        CREATE TABLE ratings AS SELECT * FROM (VALUES
          (1::BIGINT, 4470::BIGINT, 4.5::DOUBLE, 1600000000::BIGINT),
          (2::BIGINT, 18::BIGINT, 3.0::DOUBLE, 1600000001::BIGINT),
          (3::BIGINT, 9999::BIGINT, 5.0::DOUBLE, 1600000002::BIGINT)
        ) t(movielens_user_id, movielens_movie_id, rating, rating_timestamp)
    """)
    con.execute("""
        CREATE TABLE dim AS SELECT * FROM (VALUES
          (2::BIGINT, 4470::BIGINT, 987654::BIGINT),
          (5::BIGINT, 18::BIGINT, 123456::BIGINT)
        ) t(movie_key, movielens_movie_id, tmdb_external_id)
    """)
    if conflicting:
        con.execute("""
            CREATE TABLE fact_map AS SELECT * FROM (VALUES
              (4470::BIGINT, 2::BIGINT),
              (4470::BIGINT, 999::BIGINT),
              (18::BIGINT, 5::BIGINT),
              (9999::BIGINT, 7::BIGINT)
            ) t(movielens_movie_id, movie_key)
        """)
    else:
        # 9999 maps through Gold's resolved bridge despite being absent from dim_movie.
        con.execute("""
            CREATE TABLE fact_map AS SELECT * FROM (VALUES
              (4470::BIGINT, 2::BIGINT),
              (18::BIGINT, 5::BIGINT),
              (9999::BIGINT, 7::BIGINT)
            ) t(movielens_movie_id, movie_key)
        """)
    _write_parquet(con, "ratings", ratings_path)
    _write_parquet(con, "dim", gold_dir / "dim_movie.parquet")
    _write_parquet(con, "fact_map", gold_dir / "fact_movie_ratings.parquet")
    con.close()
    return ratings_path


def test_bronze_source_uses_gold_canonical_bridge(tmp_path: Path) -> None:
    ratings_path = _make_fixture(tmp_path)
    with open_rating_source(ratings_path, project_root=tmp_path, memory_limit="512MB", threads=1) as source:
        assert source.count() == 3  # includes 9999, mapped through Gold but absent from dim_movie
        rows = source.connection.execute(
            f"SELECT user_id, movie_id FROM ({source.base_query}) ORDER BY user_id"
        ).fetchall()
        assert rows == [(1, 2), (2, 5), (3, 7)]  # movie_key, never TMDB/external IDs
        assert "Gold fact_movie_ratings" in source.source_description


def test_bronze_source_rejects_conflicting_gold_bridge(tmp_path: Path) -> None:
    ratings_path = _make_fixture(tmp_path, conflicting=True)
    with pytest.raises(ValueError, match="fact_movie_ratings.*nhiều movie_key"):
        open_rating_source(ratings_path, project_root=tmp_path, memory_limit="512MB", threads=1)
