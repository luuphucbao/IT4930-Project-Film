"""
Unit tests for association metrics, FP-Growth mining, and Apriori benchmarking.
"""
import importlib
import pytest
import pandas as pd
import numpy as np

metrics_mod = importlib.import_module("src.08_association_franchise.association_metrics")
miner_mod = importlib.import_module("src.08_association_franchise.miner")
loader_mod = importlib.import_module("src.08_association_franchise.data_loader")

compute_zhang_metric = metrics_mod.compute_zhang_metric
compute_leverage = metrics_mod.compute_leverage
compute_conviction = metrics_mod.compute_conviction
enrich_association_rules = metrics_mod.enrich_association_rules
MovieFranchiseMiner = miner_mod.MovieFranchiseMiner
baskets_to_binary_matrix = loader_mod.baskets_to_binary_matrix


def test_zhang_metric_properties():
    """Verify Zhang's metric mathematical bounds [-1, 1] and polarity."""
    # 1. Perfect positive dependency
    z_pos = compute_zhang_metric(0.1, 0.1, 0.09)
    assert 0.8 < z_pos <= 1.0

    # 2. Perfect independence
    z_ind = compute_zhang_metric(0.2, 0.2, 0.04)
    assert abs(z_ind) < 1e-6

    # 3. Negative correlation
    z_neg = compute_zhang_metric(0.2, 0.2, 0.005)
    assert -1.0 <= z_neg < -0.5

    # 4. Edge cases
    assert compute_zhang_metric(0.0, 0.2, 0.0) == 0.0
    assert compute_zhang_metric(0.2, 0.0, 0.0) == 0.0
    assert compute_zhang_metric(1.0, 0.5, 0.5) == 0.0


def test_leverage_and_conviction_properties():
    """Verify Leverage and Conviction calculation and infinity clamping."""
    # Leverage = P(AB) - P(A)P(B)
    lev = compute_leverage(0.2, 0.3, 0.1)
    assert pytest.approx(lev, rel=1e-5) == 0.04

    # Conviction with normal confidence
    conv = compute_conviction(0.8, 0.5)
    assert pytest.approx(conv, rel=1e-5) == 2.5

    # Conviction clamping when confidence approaches 1.0
    conv_inf = compute_conviction(1.0, 0.3)
    assert conv_inf == 100.0


def test_enrich_association_rules():
    """Verify rule enrichment with metadata and category classification."""
    raw_rules = pd.DataFrame([
        {
            "antecedents": frozenset([101]),
            "consequents": frozenset([102]),
            "antecedent support": 0.10,
            "consequent support": 0.10,
            "support": 0.05,
            "confidence": 0.50,
            "lift": 5.0,
            "leverage": 0.04,
            "conviction": 1.8,
        },
        {
            "antecedents": frozenset([201]),
            "consequents": frozenset([301]),
            "antecedent support": 0.10,
            "consequent support": 0.10,
            "support": 0.025,
            "confidence": 0.25,
            "lift": 2.5,
            "leverage": 0.015,
            "conviction": 1.2,
        }
    ])

    metadata = {
        101: {"title": "Iron Man", "franchise_name": "Marvel Cinematic Universe"},
        102: {"title": "The Avengers", "franchise_name": "Marvel Cinematic Universe"},
        201: {"title": "The Matrix", "franchise_name": None},
        301: {"title": "Fight Club", "franchise_name": None},
    }

    enriched = enrich_association_rules(raw_rules, metadata)
    assert len(enriched) == 2
    assert "zhang_metric" in enriched.columns
    assert "rule_category" in enriched.columns

    # First rule is intra_franchise
    assert bool(enriched.iloc[0]["is_same_franchise"]) is True
    assert enriched.iloc[0]["rule_category"] == "intra_franchise"
    assert enriched.iloc[0]["antecedent_title"] == "Iron Man"

    # Second rule is cross_genre_cult
    assert bool(enriched.iloc[1]["is_same_franchise"]) is False
    assert enriched.iloc[1]["rule_category"] == "cross_genre_cult"


def test_miner_fpgrowth_and_apriori_equivalence():
    """Verify that FP-Growth produces identical frequent itemsets to Apriori."""
    synthetic_baskets = [
        [1, 2, 3],
        [1, 2],
        [2, 3, 4],
        [1, 2, 3, 5],
        [2, 3, 5],
        [1, 3, 4],
        [1, 2, 3, 4],
        [2, 4, 5],
        [1, 2, 5],
        [1, 2, 3, 4, 5],
    ] * 20  # 200 baskets

    miner = MovieFranchiseMiner(min_support=0.10, min_confidence=0.3, min_lift=1.2, max_len=3)
    bench_df = miner.benchmark_vs_apriori(synthetic_baskets, support_grid=[0.20, 0.15])

    assert len(bench_df) == 2
    # Verify equivalence
    assert bool(bench_df["equivalent"].all()) is True
    # Verify itemsets count non-zero
    assert bench_df["itemsets_count"].iloc[0] > 0
    assert bench_df["speedup_ratio"].iloc[0] > 0


def test_miner_fit_and_rule_extraction():
    """Test full miner fit_fpgrowth workflow on synthetic basket data."""
    synthetic_baskets = [
        [10, 20, 30],
        [10, 20],
        [10, 20, 30, 40],
        [20, 30, 40],
        [10, 20, 30],
        [10, 30, 40],
        [10, 20],
        [20, 30],
    ] * 15

    meta = {
        10: {"title": "Film A", "franchise_name": "Series 1"},
        20: {"title": "Film B", "franchise_name": "Series 1"},
        30: {"title": "Film C", "franchise_name": "Series 2"},
        40: {"title": "Film D", "franchise_name": None},
    }

    miner = MovieFranchiseMiner(min_support=0.15, min_confidence=0.3, min_lift=1.1, max_len=3)
    rules = miner.fit_fpgrowth(synthetic_baskets, meta)

    assert not rules.empty
    assert (rules["lift"] >= 1.1).all()
    assert (rules["confidence"] >= 0.3).all()
    assert "zhang_metric" in rules.columns


def test_conviction_monotonicity():
    """Verify conviction strictly increases with confidence for fixed consequent support."""
    c1 = compute_conviction(0.5, 0.4)
    c2 = compute_conviction(0.8, 0.4)
    assert c2 > c1


def test_leverage_zero_on_independence():
    """Verify leverage is 0 when antecedent and consequent are independent."""
    s_a = 0.25
    s_b = 0.20
    s_ab = s_a * s_b  # Exact independence
    assert pytest.approx(compute_leverage(s_a, s_b, s_ab), abs=1e-7) == 0.0


def test_baskets_to_binary_matrix_dtype_and_columns():
    """Verify boolean matrix has string columns and boolean dtype."""
    baskets = [[101, 102], [102, 103]]
    df_bin = baskets_to_binary_matrix(baskets)
    assert df_bin.shape == (2, 3)
    assert all(isinstance(c, str) for c in df_bin.columns)
    assert df_bin.dtypes.iloc[0] == bool

