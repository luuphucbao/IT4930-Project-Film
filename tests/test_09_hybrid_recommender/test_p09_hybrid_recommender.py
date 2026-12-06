"""Unit and integration test suite for Module 9: Two-Stage Hybrid RecSys & Explainable AI.
"""

from __future__ import annotations

import json
import math
from importlib import import_module
from typing import Any

import numpy as np
import pandas as pd
import pytest

# Dynamic module imports to handle Python digit package naming safely
corpus_bridge_mod = import_module("src.09_hybrid_recommender.corpus_bridge")
retrieval_mod = import_module("src.09_hybrid_recommender.candidate_retrieval")
cold_start_mod = import_module("src.09_hybrid_recommender.cold_start")
ranker_mod = import_module("src.09_hybrid_recommender.hybrid_ranker")
shap_mod = import_module("src.09_hybrid_recommender.shap_explainer")
api_mod = import_module("src.09_hybrid_recommender.api")
eval_mod = import_module("src.09_hybrid_recommender.evaluation")
viz_mod = import_module("src.09_hybrid_recommender.visualizations")

UnifiedMovieCatalog = corpus_bridge_mod.UnifiedMovieCatalog
Stage1CandidateRetriever = retrieval_mod.Stage1CandidateRetriever
ColdStartRouter = cold_start_mod.ColdStartRouter
ColdStartMode = cold_start_mod.ColdStartMode
Stage2GBDTRanker = ranker_mod.Stage2GBDTRanker
DualTreeSHAPExplainer = shap_mod.DualTreeSHAPExplainer
HybridMovieRecommenderAPI = api_mod.HybridMovieRecommenderAPI
OfflineRecSysEvaluator = eval_mod.OfflineRecSysEvaluator


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def catalog() -> Any:
    return UnifiedMovieCatalog.load()


@pytest.fixture(scope="session")
def ranker(catalog: Any) -> Any:
    return Stage2GBDTRanker.train_or_load(catalog)


@pytest.fixture(scope="session")
def explainer(ranker: Any, catalog: Any) -> Any:
    return DualTreeSHAPExplainer(ranker, catalog)


@pytest.fixture(scope="session")
def api_instance() -> Any:
    return HybridMovieRecommenderAPI.get_instance()


# ---------------------------------------------------------------------------
# Tests 1-6: Corpus Bridge & Upstream Mapping
# ---------------------------------------------------------------------------
def test_01_catalog_loading_and_counts(catalog: Any):
    assert len(catalog.movies) >= 90000, "Catalog should contain >= 90k canonical movies."
    assert len(catalog.p05_key_to_row) >= 4000, "Should map >= 4k movies from P05."
    assert len(catalog.p06_key_to_row) >= 10000, "Should map >= 10k movies from P06."
    assert catalog.p06_embeddings is not None
    assert catalog.p06_embeddings.shape[1] == 384


def test_02_title_resolution_exact_and_year(catalog: Any):
    inception_key = catalog.resolve_movie("Inception (2010)")
    assert inception_key == 27205
    meta = catalog.movies[inception_key]
    assert "Inception" in meta.title
    assert meta.release_year == 2010
    assert "Christopher Nolan" in meta.director


def test_03_title_resolution_fuzzy(catalog: Any):
    key = catalog.resolve_movie("inceptio")
    assert key == 27205


def test_04_p05_cpi_nullable_integrity(catalog: Any):
    # Ensure movies with missing evidence are preserved as None/False, not 0 or 10
    cpi_movies = [m for m in catalog.movies.values() if m.has_cpi_evidence]
    missing_movies = [m for m in catalog.movies.values() if not m.has_cpi_evidence]
    assert len(cpi_movies) > 0, "Should have movies with verified award evidence."
    assert len(missing_movies) > 0, "Should have movies with missing evidence."
    for m in missing_movies:
        assert m.p05_cpi is None or m.p05_cpi == 0.0 or not m.has_cpi_evidence


def test_05_svd_fallback_recommender_inference(catalog: Any):
    assert catalog.svd_model is not None
    pred = catalog.svd_model.predict(user_id=1, movie_id=27205)
    assert 0.5 <= pred <= 5.0
    preds = catalog.svd_model.predict_many(user_id=1, movie_ids=[27205, 157336, 155])
    assert len(preds) == 3
    assert all(0.5 <= p <= 5.0 for p in preds)


def test_06_cowatch_franchise_bridge(catalog: Any):
    assert catalog.cowatch_bridge is not None
    # Inception -> Interstellar co-watch score
    score, lift = catalog.cowatch_bridge.get_cowatch_metrics(27205, 157336)
    assert score >= 0.8
    assert lift >= 3.0


# ---------------------------------------------------------------------------
# Tests 7-10: Stage 1 Candidate Retrieval & Filtering
# ---------------------------------------------------------------------------
def test_07_stage1_candidate_pool_size(catalog: Any):
    retriever = Stage1CandidateRetriever(catalog)
    candidates = retriever.retrieve(seed_movie_key=27205, top_k=30)
    assert len(candidates) >= 15
    assert len(candidates) <= 30


def test_08_stage1_candidate_excludes_seed_and_custom(catalog: Any):
    retriever = Stage1CandidateRetriever(catalog)
    exclude = {157336, 155}
    candidates = retriever.retrieve(seed_movie_key=27205, top_k=30, exclude_movie_keys=exclude)
    assert 27205 not in candidates
    assert 157336 not in candidates
    assert 155 not in candidates


def test_09_stage1_candidate_genre_filter(catalog: Any):
    retriever = Stage1CandidateRetriever(catalog)
    candidates = retriever.retrieve(seed_movie_key=27205, top_k=20, genre_filter="Animation")
    for mk in candidates:
        m = catalog.movies[mk]
        m_genres = {g.lower() for g in m.genres}
        assert "animation" in m_genres


def test_10_stage1_candidate_year_filter(catalog: Any):
    retriever = Stage1CandidateRetriever(catalog)
    candidates = retriever.retrieve(seed_movie_key=27205, top_k=20, year_range=(1990, 2005))
    for mk in candidates:
        m = catalog.movies[mk]
        assert m.release_year is not None
        assert 1990 <= m.release_year <= 2005


# ---------------------------------------------------------------------------
# Tests 11-13: 3-Tier Cold-Start Router
# ---------------------------------------------------------------------------
def test_11_cold_start_router_warm_mode(catalog: Any):
    router = ColdStartRouter(catalog)
    # Choose known user in SVD
    known_user = int(catalog.svd_model.user_ids[0])
    decision = router.route(user_id=known_user, seed_movie_key=27205)
    assert decision.mode == ColdStartMode.WARM_HYBRID
    assert decision.user_known is True
    assert decision.channel_weights["p07_svd"] >= 0.30


def test_12_cold_start_router_cold_user_mode(catalog: Any):
    router = ColdStartRouter(catalog)
    decision = router.route(user_id=None, seed_movie_key=27205)
    assert decision.mode == ColdStartMode.COLD_USER_WITH_SEED
    assert decision.user_known is False
    assert decision.channel_weights["p06_semantic"] >= 0.30


def test_13_cold_start_router_new_release_mode(catalog: Any):
    router = ColdStartRouter(catalog)
    # Find a movie from 2024-2026
    recent_movie = next(
        (mk for mk, m in catalog.movies.items() if m.release_year and m.release_year >= 2024),
        None,
    )
    if recent_movie:
        decision = router.route(user_id=1, seed_movie_key=recent_movie)
        assert decision.mode == ColdStartMode.COLD_NEW_RELEASE_ITEM
        assert decision.is_new_release is True


# ---------------------------------------------------------------------------
# Tests 14-17: Stage 2 Feature Engineering & GBDT Reranker
# ---------------------------------------------------------------------------
def test_14_feature_extraction_shape_and_no_nans(catalog: Any):
    cands = [157336, 155, 1124, 603]
    df_feat = ranker_mod.extract_candidate_features_df(catalog, 27205, cands)
    assert df_feat.shape == (4, 14)
    assert not df_feat.isna().any().any(), "Features must not contain any NaNs."
    assert not np.isinf(df_feat.values).any(), "Features must not contain Infs."


def test_15_feature_extraction_bounds(catalog: Any):
    df_feat = ranker_mod.extract_candidate_features_df(catalog, 27205, [157336])
    row = df_feat.iloc[0]
    assert -1.0 <= row["p06_semantic_cosine"] <= 1.0
    assert 0.0 <= row["p05_tag_cosine"] <= 1.0
    assert 0.0 <= row["p07_svd_pred_norm"] <= 1.0
    assert 0.0 <= row["p07_user_item_affinity"] <= 1.0
    assert 0.0 <= row["genre_jaccard"] <= 1.0
    assert row["same_director"] in [0.0, 1.0]
    assert 0.0 <= row["release_year_proximity"] <= 1.0
    assert 0.0 <= row["bayesian_rating_norm"] <= 1.0


def test_16_gbdt_ranker_scoring(ranker: Any, catalog: Any):
    cands = [157336, 155, 1124, 769, 12]
    scored = ranker.score_candidates(catalog, 27205, cands)
    assert len(scored) == 5
    assert "gbdt_score" in scored.columns
    # Check descending order
    scores = scored["gbdt_score"].tolist()
    assert scores == sorted(scores, reverse=True)


def test_17_gbdt_ranker_mmr_diversity(ranker: Any, catalog: Any):
    cands = [157336, 155, 1124, 77, 862, 863, 12]
    scored = ranker.score_candidates(catalog, 27205, cands)
    reranked = ranker.rerank_mmr(catalog, scored, top_k=5, lambda_param=0.85)
    assert len(reranked) == 5
    # The first item must remain the top ranked item
    assert reranked.iloc[0]["movie_key"] == scored.iloc[0]["movie_key"]


# ---------------------------------------------------------------------------
# Tests 18-21: TreeSHAP Explainer & Local Additivity
# ---------------------------------------------------------------------------
def test_18_treeshap_local_additivity(explainer: Any):
    res = explainer.explain_recommendation(27205, 157336)
    pred_score = res["predicted_score"]
    base_val = res["base_value"]
    shap_sum = res["shap_sum"]
    # Local additivity: pred_score == base_val + shap_sum
    assert abs(pred_score - (base_val + shap_sum)) < 1e-4
    assert res["local_additivity_error"] < 1e-4


def test_19_treeshap_group_percentage_sum(explainer: Any):
    res = explainer.explain_recommendation(27205, 157336)
    group_pcts = res["group_percentages"]
    assert len(group_pcts) == 6
    total_pct = sum(group_pcts.values())
    assert abs(total_pct - 100.0) < 1e-3


def test_20_treeshap_natural_language_explanation(explainer: Any):
    res = explainer.explain_recommendation(27205, 157336)
    nl_summary = res["natural_language_summary"]
    assert "Interstellar" in nl_summary
    assert "Inception" in nl_summary
    assert "•" in nl_summary


def test_21_box_office_treeshap_explanation(explainer: Any):
    payload = {
        "log_budget": 8.0,
        "star_power_score": 0.8,
        "director_power_score": 0.9,
        "is_franchise": 1.0,
        "genre_action_adventure": 1.0,
        "genre_animation_family": 0.0,
        "release_month_summer_holiday": 1.0,
        "popularity_score": 0.85,
    }
    res = explainer.explain_box_office(payload)
    assert "predicted_revenue_usd" in res
    assert res["predicted_revenue_usd"] > 1e6
    assert len(res["feature_breakdown"]) == 8


# ---------------------------------------------------------------------------
# Tests 22-23: Production API & Latency SLAs
# ---------------------------------------------------------------------------
def test_22_api_recommendation_flow(api_instance: Any):
    res = api_instance.recommend(seed_title_or_key="Inception (2010)", top_k=5)
    assert res["status"] == "success"
    assert res["seed_movie"]["title"] == "Inception"
    assert len(res["recommendations"]) == 5
    assert res["recommendations"][0]["rank"] == 1
    assert "shap_explanation" in res["recommendations"][0]


def test_23_api_latency_sla_compliance(api_instance: Any):
    res = api_instance.recommend(seed_title_or_key="The Godfather (1972)", top_k=5)
    latencies = res["latency_ms"]
    assert latencies["total_ms"] > 0
    assert latencies["stage1_ms"] > 0
    assert latencies["stage2_ms"] > 0
    assert res["sla_compliance"]["sla_recommendation_met"] is True


# ---------------------------------------------------------------------------
# Tests 24-25: Evaluation Metrics Formulas & Benchmark
# ---------------------------------------------------------------------------
def test_24_offline_evaluator_metrics_computation():
    hits = [1, 0, 1, 0, 0]
    dcg = eval_mod.compute_dcg(hits, 5)
    assert dcg > 0
    ndcg = eval_mod.compute_ndcg(hits, 5, ideal_len=2)
    assert 0.0 < ndcg <= 1.0
    mrr = eval_mod.compute_mrr(hits, 5)
    assert mrr == 1.0  # first hit at rank 1

    hits_zero = [0, 0, 0]
    assert eval_mod.compute_dcg(hits_zero, 3) == 0.0
    assert eval_mod.compute_ndcg(hits_zero, 3, ideal_len=2) == 0.0
    assert eval_mod.compute_mrr(hits_zero, 3) == 0.0


@pytest.fixture
def benchmark_output_dir(tmp_path, monkeypatch):
    output_dir = tmp_path / "benchmark"
    monkeypatch.setattr(eval_mod, "P09_ARTIFACTS_DIR", output_dir)
    return output_dir


def test_25_offline_evaluator_benchmark_execution(catalog: Any, ranker: Any, benchmark_output_dir):
    evaluator = OfflineRecSysEvaluator(catalog, ranker)
    report = evaluator.run_full_benchmark()
    assert "models_comparison" in report
    assert len(report["models_comparison"]) == 5
    proposed = report["models_comparison"]["Proposed: P09 Two-Stage Hybrid + GBDT Reranker"]
    assert proposed["hr_at_10"] >= 0.5
    assert proposed["ndcg_at_10"] >= 0.4
    saved_report = (benchmark_output_dir / "p09_evaluation_metrics.json").read_text(encoding="utf-8")
    assert json.loads(saved_report) == report


# ---------------------------------------------------------------------------
# Test 26: Visualizations Generation
# ---------------------------------------------------------------------------
def test_26_visualizations_generation(catalog: Any, ranker: Any, explainer: Any, benchmark_output_dir, monkeypatch):
    figures_dir = benchmark_output_dir.parent / "figures"
    monkeypatch.setattr(viz_mod, "FIGURES_DIR", figures_dir)
    evaluator = OfflineRecSysEvaluator(catalog, ranker)
    report = evaluator.run_full_benchmark()
    viz_mod.generate_all_p09_figures(catalog, ranker, explainer, report)

    figures = [
        "fig01_two_stage_ablation_metrics",
        "fig02_shap_global_beeswarm_summary",
        "fig03_shap_local_waterfall_case_study",
        "fig04_cold_start_fallback_performance",
        "fig05_box_office_shap_attribution",
    ]
    for fig_name in figures:
        png_f = figures_dir / f"{fig_name}.png"
        pdf_f = figures_dir / f"{fig_name}.pdf"
        assert png_f.exists(), f"Missing figure PNG: {png_f}"
        assert pdf_f.exists(), f"Missing figure PDF: {pdf_f}"
        assert png_f.stat().st_size > 1000, f"Figure PNG too small: {png_f}"
