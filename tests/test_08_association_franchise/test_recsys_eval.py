"""Chấm điểm luật và metric xếp hạng của evaluate_recsys trên ví dụ tính tay."""
import importlib

import numpy as np
import pandas as pd
import pytest

ev = importlib.import_module("src.08_association_franchise.evaluate_recsys")


def toy_rules():
    return pd.DataFrame({
        "antecedent_keys": [[1], [1, 2], [3], [1]],
        "consequent_keys": [[10], [10], [20], [10, 20]],     # luật cuối có vế phải 2 phim: bị bỏ qua
        "lift": [2.0, 5.0, 3.0, 9.0],
    })


def test_rule_index_keeps_single_consequent_sorted_by_lift():
    index = ev.rule_index(toy_rules())
    assert set(index) == {10, 20}
    assert [lift for _, lift in index[10]] == [5.0, 2.0]


def test_rule_scores_use_best_rule_whose_antecedent_is_liked():
    index = ev.rule_index(toy_rules())
    candidates = [10, 20, 30]
    # Thích {1}: chỉ luật {1} => 10 (lift 2) áp dụng được; luật {1,2} => 10 cần cả phim 2
    assert list(ev.rule_scores(index, frozenset({1}), candidates)) == [2.0, 0.0, 0.0]
    # Thích {1, 2, 3}: luật {1,2} => 10 (lift 5) thắng; {3} => 20 cho lift 3
    assert list(ev.rule_scores(index, frozenset({1, 2, 3}), candidates)) == [5.0, 3.0, 0.0]


def test_pick_positive_takes_latest_and_smallest_id_on_tie():
    assert ev.pick_positive([(5, 100), (3, 200)]) == (3, [3])
    assert ev.pick_positive([(9, 200), (4, 200), (7, 100)]) == (4, [4, 9])


def test_rank_order_breaks_ties_with_second_key():
    primary = np.array([1.0, 0.0, 1.0, 0.0])
    tiebreak = np.array([0.1, 0.9, 0.8, 0.2])
    assert list(ev.rank_order(primary, tiebreak)) == [2, 0, 1, 3]


def test_rank_metrics_hand_computed():
    labels = np.array([True, False, False, False])          # phim liên quan ở chỉ số 0
    hit, ndcg, prec = ev.rank_metrics(np.array([0, 1, 2, 3]), labels, k=2)
    assert hit and ndcg == pytest.approx(1.0) and prec == pytest.approx(0.5)
    hit, ndcg, _ = ev.rank_metrics(np.array([1, 0, 2, 3]), labels, k=2)
    assert hit and ndcg == pytest.approx(1 / np.log2(3))     # hạng 2
    hit, ndcg, prec = ev.rank_metrics(np.array([1, 2, 0, 3]), labels, k=2)
    assert not hit and ndcg == 0.0 and prec == 0.0


def test_rrf_rewards_items_ranked_high_in_both_lists():
    fused = ev.rrf_scores([np.array([0, 1, 2]), np.array([0, 2, 1])], n=3, k=60)
    assert fused[0] == pytest.approx(2 / 61)
    assert fused[0] > fused[1] and fused[1] == pytest.approx(fused[2])


def test_bootstrap_mean_of_constant_has_zero_width():
    mean, lo, hi = ev.bootstrap_mean([1.0, 1.0, 1.0])
    assert mean == lo == hi == 1.0
