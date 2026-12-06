from importlib import import_module
from unittest.mock import Mock

import pandas as pd
import pytest

api_mod = import_module("src.09_hybrid_recommender.api")
bridge = import_module("src.09_hybrid_recommender.corpus_bridge")


@pytest.fixture
def api(monkeypatch):
    catalog = bridge.UnifiedMovieCatalog()
    catalog.movies = {
        10: bridge.MovieMetadata(10, "Seed", 2000),
        20: bridge.MovieMetadata(20, "Candidate", 2005),
    }
    catalog.title_to_keys = {"seed": [10]}
    monkeypatch.setattr(api_mod.UnifiedMovieCatalog, "load", lambda: catalog)
    monkeypatch.setattr(api_mod.Stage2GBDTRanker, "train_or_load", Mock(return_value=Mock()))
    monkeypatch.setattr(api_mod, "DualTreeSHAPExplainer", Mock(return_value=Mock()))
    return api_mod.HybridMovieRecommenderAPI()


def test_empty_candidates_skip_ranking_and_explanation(api, monkeypatch):
    retrieve = Mock(return_value=[])
    monkeypatch.setattr(api.retriever, "retrieve", retrieve)

    result = api.recommend(seed_title_or_key="Seed", year_range=(2030, 2035))

    assert result["status"] == "empty"
    assert result["recommendations"] == []
    assert retrieve.call_args.kwargs["year_range"] == (2030, 2035)
    api.ranker.score_candidates.assert_not_called()
    api.explainer.explain_recommendation.assert_not_called()


@pytest.mark.parametrize("full_svd, expected_source", [(True, "p07_full"), (False, "p09_svd_fallback")])
def test_shap_disabled_keeps_ranking_and_svd_source(api, monkeypatch, full_svd, expected_source):
    monkeypatch.setattr(api.retriever, "retrieve", Mock(return_value=[20]))
    api.catalog.p07_full_loaded = full_svd
    api.ranker.score_candidates.return_value = pd.DataFrame({"gbdt_score": [0.625]}, index=[20])

    result = api.recommend(seed_title_or_key="Seed", top_k=1, include_shap=False, use_mmr=False)

    assert result["status"] == "success"
    assert result["svd_source"] == expected_source
    recommendation, = result["recommendations"]
    assert (recommendation["movie_key"], recommendation["rank"], recommendation["predicted_score"]) == (20, 1, 0.625)
    assert "shap_explanation" not in recommendation
    api.explainer.explain_recommendation.assert_not_called()
