import math
from importlib import import_module
from unittest.mock import Mock

import pandas as pd
import pytest

bridge = import_module("src.09_hybrid_recommender.corpus_bridge")
evaluation = import_module("src.09_hybrid_recommender.evaluation")


def test_cowatch_and_franchise_duplicates_do_not_fill_ranking_slots(monkeypatch):
    catalog = bridge.UnifiedMovieCatalog()
    catalog.movies = {
        key: bridge.MovieMetadata(key, f"Movie {key}", 2000, franchise_name="Series" if key <= 6 else "")
        for key in range(1, 9)
    }
    catalog.all_movie_keys = list(catalog.movies)
    franchise_members = pd.DataFrame({"movie_key": range(1, 7), "franchise_name": "Series"})
    pairs = {(1, key): (1.0, float(12 - key)) for key in range(2, 7)}
    pairs[1, 7] = (0.8, 4.0)
    catalog.cowatch_bridge = bridge.CoWatchFranchiseBridge(franchise_members, pairs)
    diversity = Mock(return_value=0.5)
    monkeypatch.setattr(evaluation, "compute_intra_list_diversity", diversity)
    evaluator = evaluation.OfflineRecSysEvaluator(catalog, ranker=None)

    result = evaluator.evaluate_model("Single-Stage Co-Watch & Franchise (Pure P08)", [
        {"seed_key": 1, "positives": {2, 7}},
    ])

    diversity.assert_called_once_with(catalog, [2, 3, 4, 5, 6, 7, 8], 10)
    assert result["recall_at_10"] == 1.0
    assert result["precision_at_10"] == 0.2
    expected_ndcg = (1 + 1 / math.log2(7)) / (1 + 1 / math.log2(3))
    assert result["ndcg_at_10"] == pytest.approx(expected_ndcg, abs=0.00005)
