from importlib import import_module

import numpy as np
import pytest
from matplotlib import pyplot as plt

bridge = import_module("src.09_hybrid_recommender.corpus_bridge")
evaluation = import_module("src.09_hybrid_recommender.evaluation")
visualizations = import_module("src.09_hybrid_recommender.visualizations")


@pytest.fixture
def evaluator():
    catalog = bridge.UnifiedMovieCatalog()
    catalog.movies = {key: bridge.MovieMetadata(key, f"Movie {key}", 2000) for key in (1, 2, 3)}
    return evaluation.OfflineRecSysEvaluator(catalog, ranker=None)


@pytest.mark.parametrize("model_name", ["Single-Stage Content (Pure P06 SBERT)", "Single-Stage SVD (Pure P07)"])
def test_baseline_without_model_leaves_metrics_unavailable(evaluator, model_name):
    result = evaluator.evaluate_model(model_name, [{"seed_key": 1, "positives": {2}}])

    assert result["status"] == "unavailable"
    assert result["num_cases_scored"] == 0
    assert result["num_cases_skipped"] == 1
    assert result["hr_at_10"] is None
    assert result["ndcg_at_10"] is None
    assert result["catalog_coverage_pct"] is None


def test_content_baseline_scores_only_cases_with_embeddings(evaluator):
    evaluator.catalog.p06_embeddings = np.array([[1.0, 0.0], [0.0, 1.0]])
    evaluator.catalog.p06_key_to_row = {1: 0, 2: 1}
    evaluator.catalog.p06_row_to_key = {0: 1, 1: 2}
    cases = [{"seed_key": 1, "positives": {2}}, {"seed_key": 3, "positives": {1}}]

    result = evaluator.evaluate_model("Single-Stage Content (Pure P06 SBERT)", cases)

    assert result["status"] == "partial"
    assert result["num_cases_scored"] == 1
    assert result["num_cases_skipped"] == 1
    assert result["hr_at_10"] == 1.0


def test_benchmark_without_matching_cases_leaves_previous_report_intact(evaluator, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "P09_ARTIFACTS_DIR", tmp_path)
    output = tmp_path / "p09_evaluation_metrics.json"
    output.write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError, match="No curated P09 benchmark cases"):
        evaluator.run_full_benchmark()

    assert output.read_text(encoding="utf-8") == "{}"


def test_ablation_plot_labels_partial_coverage_and_omits_unavailable_bars(monkeypatch):
    def inspect_figure(figure, filename):
        try:
            assert filename == "fig01_two_stage_ablation_metrics"
            axis, = figure.axes
            assert "P06 SBERT" in axis.get_title()
            assert [bars.get_label() for bars in axis.containers] == ["Popularity", "P07 SVD (1/2 ca)"]
        finally:
            plt.close(figure)

    monkeypatch.setattr(visualizations, "export_figure", inspect_figure)
    scores = {"hr_at_10": 0.5, "ndcg_at_10": 0.5, "mrr_at_10": 0.5, "ild_at_10": 0.5}
    visualizations.plot_model_ablation_metrics({
        "num_test_cases": 2,
        "models_comparison": {
            "Popularity": scores,
            "Content": {"status": "unavailable"},
            "SVD": {**scores, "status": "partial", "num_cases_scored": 1},
        },
    })
