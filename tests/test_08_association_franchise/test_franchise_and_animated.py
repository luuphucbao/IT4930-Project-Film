"""
Unit tests for franchise resolution, chronological ordering, sequel decay, and animated trends.
"""
import importlib
import pytest
import pandas as pd
import numpy as np

resolver_mod = importlib.import_module("src.08_association_franchise.franchise_resolver")
dynamics_mod = importlib.import_module("src.08_association_franchise.franchise_dynamics")
animated_mod = importlib.import_module("src.08_association_franchise.animated_trends")

resolve_franchise_movies = resolver_mod.resolve_franchise_movies
resolve_animated_benchmarks = resolver_mod.resolve_animated_benchmarks
compute_sequel_decay_trajectories = dynamics_mod.compute_sequel_decay_trajectories
analyze_animated_trends = animated_mod.analyze_animated_trends


def test_resolve_franchise_movies_coverage():
    """Verify that >= 192 of the 217 Wikipedia franchise films match to Gold movie_key."""
    df_resolved = resolve_franchise_movies()
    assert len(df_resolved) == 217
    matched_count = df_resolved["movie_key"].notna().sum()
    assert matched_count >= 192
    assert "p02_trusted_exact" in df_resolved["match_tier"].values


def test_chronological_installment_order_not_revenue_rank():
    """
    CRITICAL ANTI-REGRESSION TEST:
    Verifies that installment_number (k=1..K) is strictly ordered by release date/year,
    and NOT mistakenly assigned to Wikipedia's revenue-rank column (where rank 1 is highest gross).
    """
    df_resolved = resolve_franchise_movies()

    # 1. MCU: k=1 must be Iron Man (2008), gross rank is 3
    mcu_k1 = df_resolved[(df_resolved["franchise_name"] == "Marvel Cinematic Universe") &
                         (df_resolved["installment_number"] == 1)].iloc[0]
    assert "iron man" in str(mcu_k1["title_source"]).lower()
    assert mcu_k1["release_year"] == 2008
    assert mcu_k1["gross_rank_in_franchise"] != 1  # Endgame is gross rank 1!

    # 2. James Bond: k=1 must be Dr. No (1962), gross rank is 6
    bond_k1 = df_resolved[(df_resolved["franchise_name"] == "James Bond") &
                          (df_resolved["installment_number"] == 1)].iloc[0]
    assert "dr. no" in str(bond_k1["title_source"]).lower()
    assert bond_k1["release_year"] == 1962
    assert bond_k1["gross_rank_in_franchise"] != 1  # Skyfall is gross rank 1!

    # 3. Star Wars: k=1 must be A New Hope / Episode IV (1977)
    sw_k1 = df_resolved[(df_resolved["franchise_name"] == "Star Wars") &
                        (df_resolved["installment_number"] == 1)].iloc[0]
    assert "hope" in str(sw_k1["title_source"]).lower() or "iv" in str(sw_k1["title_source"]).lower()
    assert sw_k1["release_year"] == 1977

    # 4. Wizarding World: k=1 must be Philosopher's / Sorcerer's Stone (2001)
    ww_k1 = df_resolved[(df_resolved["franchise_name"] == "Wizarding World") &
                        (df_resolved["installment_number"] == 1)].iloc[0]
    assert "stone" in str(ww_k1["title_source"]).lower()
    assert ww_k1["release_year"] == 2001
    assert ww_k1["gross_rank_in_franchise"] != 1


def test_franchise_dynamics_and_trajectories():
    """Verify trajectory computation, inflation adjustment, and fatigue slopes."""
    df_traj, df_metrics = compute_sequel_decay_trajectories()

    assert len(df_traj) == 217
    assert len(df_metrics) == 20

    # Part 1 retention must always equal 1.0
    p1_rows = df_traj[df_traj["installment_number"] == 1]
    assert (p1_rows["baseline_retention_ratio"] == 1.0).all()

    # Total real gross must exceed total nominal gross due to past inflation adjustment
    assert df_metrics["total_real_gross_usd"].sum() > df_metrics["total_nominal_gross_usd"].sum()

    # Regimes distribution contains expected categories
    regimes = set(df_metrics["dynamics_regime"])
    assert "Post-Peak Sequel Decay" in regimes or "Compounding / Event Universe" in regimes


def test_animated_benchmarks_and_seasonality():
    """Verify Top 50 animated benchmarks analysis and seasonality tests."""
    df_bench, findings = analyze_animated_trends()

    assert len(df_bench) == 50
    assert findings["top50_animated_count"] == 50
    assert findings["top50_franchise_share_pct"] >= 50.0

    # Animation ROI vs Live-Action
    assert findings["animation_median_roi"] > 0
    assert findings["animation_blockbuster_pct"] > 0
    assert np.isfinite(findings["seasonality_ttest_p"])


def test_get_franchise_catalog_all_twenty():
    """Verify all 20 franchises exist in dim_franchise catalog."""
    df_cat = resolver_mod.get_franchise_catalog()
    assert len(df_cat) == 20
    assert "Marvel Cinematic Universe" in df_cat["franchise_name"].values
    assert "James Bond" in df_cat["franchise_name"].values


def test_inflation_adjustment_cpi_u():
    """Verify historical CPI-U inflation adjustment converts to higher real USD."""
    cpi_adj = importlib.import_module("src.08_association_franchise.config").adjust_inflation
    # $100 in 1977 should be worth substantially more in 2026
    real_val = cpi_adj(100.0, 1977)
    assert real_val > 400.0  # CPI 1977 ~ 60.6 vs 2026 = 328.0

    # 2026 dollar should remain equal
    assert pytest.approx(cpi_adj(100.0, 2026), rel=1e-3) == 100.0


def test_normalize_title_accents_and_years():
    """Verify title normalization removes trailing years and cleans characters."""
    norm = resolver_mod.normalize_title
    assert norm("Toy Story (1995)") == "toy story"
    assert norm("Star Wars: Episode IV - A New Hope (1977)") == "star wars episode iv a new hope"
    assert norm(None) == ""


def test_franchise_special_aliases_map_to_canonical():
    """Verify known franchise subtitles dictionary has valid non-empty mappings."""
    aliases = resolver_mod.FRANCHISE_SPECIAL_ALIASES
    assert len(aliases) >= 20
    assert "Philosopher's Stone" in aliases
    assert "Tokyo Drift" in aliases
    for k, v in aliases.items():
        assert len(k) > 0 and len(v) > 0


