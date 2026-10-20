"""Small synthetic tests for P07; no 32M source dataset is required."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import duckdb
import numpy as np
import pytest

module_config = importlib.import_module("src.07_collaborative_svd.config")
module_data = importlib.import_module("src.07_collaborative_svd.data")
module_model = importlib.import_module("src.07_collaborative_svd.model")
SVDConfig = module_config.SVDConfig
open_rating_source = module_data.open_rating_source
SVDMovieRecommender = module_model.SVDMovieRecommender


def _create_test_database(path: Path) -> None:
    conn = duckdb.connect(str(path))
    rows = []
    # IDs intentionally non-contiguous to verify compact internal mappings.
    for user_i in range(1, 31):
        user_id = 1000 + user_i * 7
        for movie_i in range(1, 21):
            movie_id = 5000 + movie_i * 13
            rating = 0.5 + ((user_i * 3 + movie_i * 2) % 10) * 0.5
            timestamp = 1_500_000_000 + user_i * 10_000 + movie_i
            rows.append((len(rows) + 1, user_id, movie_id, rating, timestamp))
    conn.execute(
        "CREATE TABLE fact_movie_ratings (rating_key BIGINT, user_key BIGINT, movie_key BIGINT, rating DOUBLE, rating_timestamp BIGINT)"
    )
    conn.executemany("INSERT INTO fact_movie_ratings VALUES (?, ?, ?, ?, ?)", rows)
    conn.close()


def test_fit_predict_save_and_load(tmp_path: Path) -> None:
    db_path = tmp_path / "ratings.duckdb"
    _create_test_database(db_path)
    cfg = SVDConfig(
        factors=4,
        epochs=2,
        learning_rate=0.01,
        regularization=0.02,
        test_percent=20,
        split_strategy="temporal_timestamp",
        seed=7,
        batch_size=73,
        top_k=5,
        rank_user_hash_mod=2,
    )
    with open_rating_source(db_path, memory_limit="512MB", threads=1) as source:
        model = SVDMovieRecommender(cfg).fit(source)
        metrics = model.evaluate(source)
        assert model.training_summary["train_rows"] + model.training_summary["test_rows"] == 600
        assert metrics["rating_metrics"]["test_rows"] > 0
        assert np.isfinite(metrics["rating_metrics"]["rmse"])
        assert 0.5 <= model.predict(1007, 5013) <= 5.0
        # Unknown users/items must safely fall back to the learned mean/biases.
        assert np.isfinite(model.predict(99999999, 5013))
        assert np.isfinite(model.predict(1007, 99999999))
        assert model.recommend_for_user(1007, candidate_movie_ids=[], top_k=3) == []
        recommendations = model.recommend_for_user(
            1007, candidate_movie_ids=[5013, 5026, 5039, 5013], top_k=3, exclude_movie_ids=[5013]
        )
        assert len(recommendations) == 2
        assert all(item["movie_id"] != 5013 for item in recommendations)
        assert recommendations[0]["predicted_rating"] >= recommendations[-1]["predicted_rating"]

        model_path = tmp_path / "svd_model.npz"
        model.save(model_path)

    loaded = SVDMovieRecommender.load(model_path)
    assert loaded.predict(1007, 5013) == pytest.approx(model.predict(1007, 5013))
    assert loaded.training_summary["epochs"][-1]["epoch"] == 2


def test_schema_errors_are_clear(tmp_path: Path) -> None:
    db_path = tmp_path / "wrong.duckdb"
    con = duckdb.connect(str(db_path))
    con.execute("CREATE TABLE unrelated (x INTEGER)")
    con.close()
    with pytest.raises(ValueError, match="fact_movie_ratings"):
        open_rating_source(db_path)


def test_config_validation() -> None:
    with pytest.raises(ValueError, match="factors"):
        SVDConfig(factors=0)
