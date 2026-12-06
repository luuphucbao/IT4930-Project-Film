"""
Integration tests for P08 handoff contracts to P09 (RecSys) and P10 (Streamlit Web Platform).
"""
import importlib
import json
from pathlib import Path
from PIL import Image
import pytest
import pandas as pd

engine_mod = importlib.import_module("src.08_association_franchise.engine")
config_mod = importlib.import_module("src.08_association_franchise.config")

CowatchFranchiseEngine = engine_mod.CowatchFranchiseEngine
OUTPUT_RULES_PARQUET = config_mod.OUTPUT_RULES_PARQUET
OUTPUT_KEY_FINDINGS_JSON = config_mod.OUTPUT_KEY_FINDINGS_JSON
OUTPUT_NETWORK_HTML = config_mod.OUTPUT_NETWORK_HTML
FIGURES_DIR = config_mod.FIGURES_DIR


def test_engine_load_and_recommendation():
    """Verify CowatchFranchiseEngine loads precomputed deliverables and outputs recommendations."""
    engine = CowatchFranchiseEngine.load()
    assert not engine.rules_df.empty

    # Pick an antecedent key that exists in rules
    first_ant_key = engine.rules_df.iloc[0]["antecedent_keys"]
    if isinstance(first_ant_key, str):
        seed_key = int(first_ant_key.split(",")[0])
    else:
        seed_key = int(list(first_ant_key)[0])

    recs = engine.recommend_cowatched(seed_movie_keys=[seed_key], top_k=10)
    assert not recs.empty
    assert "cowatch_score" in recs.columns
    assert "max_lift" in recs.columns
    assert "zhang_metric" in recs.columns
    assert (recs["cowatch_score"] > 0).all()


def test_p09_hybrid_recsys_contract():
    """Verify API score_candidate_pairs_for_p09 matches the P09 hybrid integration schema."""
    engine = CowatchFranchiseEngine.load()

    # Sample user history and candidate pool
    user_history = [155, 272]  # The Dark Knight, Batman Begins
    candidates = [155, 49026, 671, 999999]  # Dark Knight, Dark Knight Rises, Harry Potter 1, unknown

    scored = engine.score_candidate_pairs_for_p09(user_history, candidates)
    assert len(scored) == len(candidates)
    assert "movie_key" in scored.columns
    assert "cowatch_lift_max" in scored.columns
    assert "cowatch_conf_mean" in scored.columns
    assert "same_franchise_bonus" in scored.columns
    assert "p08_cowatch_score" in scored.columns

    # Unknown film should have 0 score safely without crashing
    unknown_row = scored[scored["movie_key"] == 999999].iloc[0]
    assert unknown_row["cowatch_lift_max"] == 0.0
    assert unknown_row["p08_cowatch_score"] == 0.0


def test_p10_franchise_summary_contract():
    """Verify API get_franchise_summary_for_p10 returns complete 20 franchises."""
    engine = CowatchFranchiseEngine.load()
    df_fran = engine.get_franchise_summary_for_p10()
    assert len(df_fran) == 20
    assert "total_real_gross_usd" in df_fran.columns
    assert "fatigue_slope_beta" in df_fran.columns
    assert "dynamics_regime" in df_fran.columns


def test_master_key_findings_json_structure():
    """Verify p08_key_findings.json schema and required sections."""
    assert OUTPUT_KEY_FINDINGS_JSON.exists()
    with open(OUTPUT_KEY_FINDINGS_JSON, "r", encoding="utf-8") as f:
        findings = json.load(f)

    assert "metadata" in findings
    assert "association_mining" in findings
    assert "algorithm_benchmark" in findings
    assert "franchise_dynamics" in findings
    assert "animated_trends" in findings

    assert findings["association_mining"]["num_association_rules"] >= 250
    assert findings["association_mining"]["mean_lift"] >= 2.0
    assert findings["franchise_dynamics"]["num_cinematic_universes"] == 20


def test_interactive_network_html_exists():
    """Verify franchise_cowatch_network.html interactive graph exists for P10."""
    assert OUTPUT_NETWORK_HTML.exists()
    assert OUTPUT_NETWORK_HTML.stat().st_size > 10000


def test_all_figures_exist_and_are_300_dpi():
    """Verify all 6 publication figures exist in docs/08_p08/figures/ with >= 300 DPI."""
    expected_figures = [
        "01_fpgrowth_vs_apriori_benchmark.png",
        "02_association_rules_support_conf_lift.png",
        "03_franchise_cowatch_network.png",
        "04_franchise_sequel_decay_trajectories.png",
        "05_top20_franchises_efficiency_matrix.png",
        "06_animated_box_office_dynamics.png",
    ]

    for fname in expected_figures:
        fpath = FIGURES_DIR / fname
        assert fpath.exists(), f"Missing figure: {fname}"
        with Image.open(fpath) as im:
            dpi = im.info.get("dpi")
        assert dpi is not None, f"Figure {fname} missing DPI metadata"
        assert dpi[0] >= 299.0 and dpi[1] >= 299.0, f"Figure {fname} DPI is {dpi}, expected >= 300"


def test_deliverable_parquet_readable_by_duckdb():
    """Verify DuckDB can query all P08 output Parquet files with zero errors."""
    import duckdb
    con = duckdb.connect()
    for fname in ["p08_association_rules.parquet", "p08_franchise_metrics.parquet",
                  "p08_sequel_trajectories.parquet", "p08_animated_benchmarks.parquet"]:
        p = config_mod.OUTPUT_DIR / fname
        count = con.execute(f"SELECT COUNT(*) FROM '{p}'").fetchone()[0]
        assert count > 0, f"{fname} is empty"
    con.close()


def test_cowatch_score_ranking_order():
    """Verify recommendation output is strictly sorted descending by cowatch_score."""
    engine = CowatchFranchiseEngine.load()
    first_ant_key = int(engine.rules_df.iloc[0]["antecedent_keys"].split(",")[0])
    recs = engine.recommend_cowatched([first_ant_key], top_k=15)
    if len(recs) > 1:
        scores = recs["cowatch_score"].values
        assert (scores[:-1] >= scores[1:]).all()


def test_intra_franchise_filter_option():
    """Verify include_intra_franchise=False filters out same-franchise recommendations."""
    engine = CowatchFranchiseEngine.load()
    first_ant_key = int(engine.rules_df.iloc[0]["antecedent_keys"].split(",")[0])
    recs = engine.recommend_cowatched([first_ant_key], top_k=20, include_intra_franchise=False)
    if not recs.empty:
        assert (recs["is_same_franchise"] == False).all()

