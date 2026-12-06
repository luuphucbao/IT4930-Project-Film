import math
from importlib import import_module

import pytest

metrics = import_module("src.09_hybrid_recommender.evaluation")


def test_ranking_metrics_discount_and_cut_off_relevant_items():
    hits = [0, 1, 0, 1]
    second_rank_gain = 1 / math.log2(3)

    assert metrics.compute_dcg(hits, k=3) == pytest.approx(second_rank_gain)
    assert metrics.compute_ndcg(hits, k=3, ideal_len=2) == pytest.approx(second_rank_gain / (1 + second_rank_gain))
    assert metrics.compute_mrr(hits, k=3) == pytest.approx(0.5)
    assert metrics.compute_dcg(hits, k=1) == 0.0
    assert metrics.compute_mrr(hits, k=1) == 0.0


def test_empty_ranking_with_no_relevant_items():
    assert metrics.compute_dcg([], k=10) == 0.0
    assert metrics.compute_ndcg([], k=10, ideal_len=0) == 0.0
    assert metrics.compute_mrr([], k=10) == 0.0
