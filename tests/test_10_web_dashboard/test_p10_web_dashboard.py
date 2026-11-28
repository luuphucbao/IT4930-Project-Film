"""Comprehensive Unit and Integration Test Suite for Module 10 (Web Platform & DSS).

Validates:
- SOICT cinema design tokens & Plotly themes (Wilke & Knaflic compliant).
- Dynamic offline SVG poster generation & Base64 encoding.
- DuckDB In-Memory Lakehouse gateway (zero hardcoded paths, offline safety).
- Subsystem 1: Smart Discovery & TreeSHAP Recommender.
- Subsystem 2: Tag Semantics, 5-Axis Aspect Sentiment Radar & Prestige Paradox.
- Subsystem 3: Box Office Predictor & Studio Simulator (GBDT + TreeSHAP).
- Subsystem 4: Cinematic Benchmarks & 20 Franchises Network / Sequel Decay.
- Storytelling Mode: 3-Act Defense Visualizations.
- Academic figure export verification (05 figures in PNG & PDF).
- Platform audit artifact JSON compliance and SLA latency guarantees (<1.0s).
"""

from __future__ import annotations

import base64
import importlib
import json
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

# Dynamic module loaders to bypass Python digit-prefix package syntax restriction
theme_config = importlib.import_module("src.10_web_dashboard.theme_config")
poster_renderer = importlib.import_module("src.10_web_dashboard.poster_renderer")
data_gateway = importlib.import_module("src.10_web_dashboard.data_gateway")
sub1 = importlib.import_module("src.10_web_dashboard.subsystem1_recommender")
sub2 = importlib.import_module("src.10_web_dashboard.subsystem2_tag_prestige")
sub3 = importlib.import_module("src.10_web_dashboard.subsystem3_box_office_simulator")
sub4 = importlib.import_module("src.10_web_dashboard.subsystem4_benchmarks_franchise")
story = importlib.import_module("src.10_web_dashboard.storytelling_mode")
viz = importlib.import_module("src.10_web_dashboard.visualizations")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def gateway():
    """Shared singleton gateway instance for testing."""
    return data_gateway.get_gateway()


# ---------------------------------------------------------------------------
# 1. Theme & Design Tokens Tests
# ---------------------------------------------------------------------------
def test_theme_color_constants():
    """Verify SOICT cinema palette constants are valid hex codes."""
    assert theme_config.COLOR_SOICT_NAVY.startswith("#")
    assert theme_config.COLOR_SOICT_NAVY == "#102C57"
    assert theme_config.COLOR_OSCAR_GOLD == "#D4AF37"
    assert theme_config.COLOR_RUBY_RED == "#B42828"
    assert theme_config.COLOR_EMERALD == "#1E8449"
    assert theme_config.COLOR_SLATE == "#5D6D7E"


def test_theme_custom_css_generation():
    """Verify custom CSS string injects core class names."""
    css = theme_config.apply_soict_cinema_theme()
    assert isinstance(css, str)
    assert "<style>" in css
    assert ".stApp" in css
    assert ".cinema-header" in css
    assert ".metric-pill" in css
    assert theme_config.COLOR_SOICT_NAVY in css


def test_theme_plotly_layout_helper():
    """Verify Plotly layout helper sets clean Wilke & Knaflic canvas configuration."""
    layout = theme_config.get_soict_plotly_layout("Test Plot", height=350, xaxis_title="X Axis", yaxis_title="Y Axis")
    assert isinstance(layout, dict)
    assert layout["height"] == 350
    assert layout["paper_bgcolor"] == "#FFFFFF"
    assert "<b>Test Plot</b>" in layout["title"]["text"]
    assert layout["xaxis"]["title"] == "X Axis"
    assert layout["yaxis"]["title"] == "Y Axis"


# ---------------------------------------------------------------------------
# 2. Poster Renderer Tests
# ---------------------------------------------------------------------------
def test_poster_renderer_svg_data_uri():
    """Verify dynamic SVG poster generates a valid Base64 Data URI."""
    uri = poster_renderer.generate_svg_poster_base64(
        title="Inception",
        release_year=2010,
        genres=["Science Fiction", "Action"],
        rating=8.8,
        director="Christopher Nolan",
    )
    assert uri.startswith("data:image/svg+xml;base64,")


def test_poster_renderer_decoded_svg_content():
    """Verify decoded SVG contains movie metadata and valid SVG tags."""
    uri = poster_renderer.generate_svg_poster_base64(
        title="Avatar",
        release_year=2009,
        genres=["Action"],
        rating=7.9,
        director="James Cameron",
    )
    b64_data = uri.split(",")[1]
    svg_text = base64.b64decode(b64_data).decode("utf-8")
    assert "<svg" in svg_text
    assert "</svg>" in svg_text
    assert "Avatar" in svg_text
    assert "2009" in svg_text
    assert "James Cameron" in svg_text
    assert "7.9" in svg_text


def test_poster_renderer_long_title_wrapping():
    """Verify long title wraps without truncation."""
    long_title = "The Lord of the Rings: The Fellowship of the Ring"
    uri = poster_renderer.generate_svg_poster_base64(title=long_title)
    b64_data = uri.split(",")[1]
    svg_text = base64.b64decode(b64_data).decode("utf-8")
    assert "The Lord of the Rings" in svg_text


def test_poster_renderer_html_card():
    """Verify HTML poster card wrapper structure."""
    card_html = poster_renderer.render_poster_card_html("Interstellar", 2014, ["Sci-Fi"], 8.6)
    assert "<img" in card_html
    assert 'alt="Interstellar"' in card_html
    assert "data:image/svg+xml;base64," in card_html


# ---------------------------------------------------------------------------
# 3. Data Gateway Tests
# ---------------------------------------------------------------------------
def test_gateway_singleton_and_in_memory_duckdb(gateway):
    """Verify gateway uses in-memory DuckDB connection."""
    assert gateway is not None
    assert gateway.con is not None
    # Check tables registered in duckdb
    tables = [r[0] for r in gateway.con.execute("SHOW TABLES").fetchall()]
    assert "dim_movie" in tables


def test_gateway_core_catalogs_loaded(gateway):
    """Verify core movie catalogs are indexed in memory."""
    assert len(gateway.df_movies) > 0
    assert len(gateway.movie_meta) > 0
    assert len(gateway.title_to_keys) > 0


def test_gateway_resolve_movie(gateway):
    """Verify movie resolution by title or fuzzy name."""
    inc_key = gateway.resolve_movie("Inception")
    assert inc_key is not None
    assert isinstance(inc_key, int)
    meta = gateway.movie_meta[inc_key]
    assert "Inception" in meta["title"]


def test_gateway_search_movies(gateway):
    """Verify movie keyword search returns ranked candidates."""
    res = gateway.search_movies("Matrix", limit=5)
    assert len(res) > 0
    assert any("Matrix" in m["title"] for m in res)


def test_gateway_properties_aliases(gateway):
    """Verify property aliases match dataframe fields."""
    assert gateway.movies_df is gateway.df_movies
    assert gateway.franchise_df is gateway.df_franchises
    assert gateway.benchmarks_df is gateway.df_benchmarks
    assert gateway.prestige_df is gateway.df_prestige


# ---------------------------------------------------------------------------
# 4. Subsystem 1 Tests (Recommender & TreeSHAP)
# ---------------------------------------------------------------------------
def test_subsystem1_recommender_fallback(gateway):
    """Verify fallback 2-stage recommendation returns top candidates with explanations."""
    res = sub1.compute_fallback_recommendations(gateway, "Inception", top_k=5)
    assert res["status"] in ["success", "empty"]
    recs = res["recommendations"]
    assert len(recs) == 5
    top1 = recs[0]
    assert "title" in top1
    assert "predicted_score" in top1
    assert "feature_breakdown" in top1
    assert len(top1["feature_breakdown"]) >= 5


def test_subsystem1_waterfall_figure(gateway):
    """Verify Subsystem 1 generates a valid TreeSHAP Waterfall Chart."""
    res = sub1.compute_fallback_recommendations(gateway, "Inception", top_k=1)
    top1 = res["recommendations"][0]
    fig = sub1.build_recsys_waterfall_figure(
        candidate_title=top1["title"],
        base_val=top1["base_value"],
        pred_val=top1["predicted_score"],
        feature_breakdown=top1["feature_breakdown"],
    )
    assert isinstance(fig, go.Figure)
    assert len(fig.data) > 0


def test_subsystem1_group_contribution_figure(gateway):
    """Verify Subsystem 1 6-group contribution bar chart."""
    res = sub1.compute_fallback_recommendations(gateway, "Inception", top_k=1)
    top1 = res["recommendations"][0]
    fig = sub1.build_group_contribution_figure(top1["group_percentages"])
    assert isinstance(fig, go.Figure)
    assert len(fig.data) > 0


def test_subsystem1_p09_api_contract(gateway):
    """Verify P09 API returns TreeSHAP feature_breakdown, base_value, and poster_path when available."""
    if gateway.p09_api is None:
        pytest.skip("P09 API not available in current environment")
    res = gateway.p09_api.recommend(seed_title_or_key="Inception", top_k=3, include_shap=True)
    assert res["status"] == "success"
    assert len(res["recommendations"]) >= 1
    top1 = res["recommendations"][0]
    assert "feature_breakdown" in top1
    assert "base_value" in top1
    assert "poster_path" in top1
    fig = sub1.build_recsys_waterfall_figure(
        candidate_title=top1["title"],
        base_val=top1["base_value"],
        pred_val=top1["predicted_score"],
        feature_breakdown=top1["feature_breakdown"],
    )
    assert isinstance(fig, go.Figure)


# ---------------------------------------------------------------------------
# 5. Subsystem 2 Tests (Tag Radar & Prestige Paradox)
# ---------------------------------------------------------------------------
def test_subsystem2_aspect_sentiment_profile(gateway):
    """Verify sentiment profile uses real P05/Lakehouse tags & awards for demo and arbitrary movies."""
    avatar_key = gateway.resolve_movie("Avatar") or 19995
    profile = sub2.get_movie_aspect_sentiment_profile(gateway, avatar_key)
    assert isinstance(profile, dict)
    assert "aspects" in profile
    assert len(profile["top_tags"]) > 0
    assert profile["oscar_wins"] >= 3
    assert profile["has_evidence"] is True

    # Verify non-demo movie also gets real Lakehouse/P05 profile without crashing
    dk_key = gateway.resolve_movie("The Dark Knight")
    if dk_key is not None:
        dk_prof = sub2.get_movie_aspect_sentiment_profile(gateway, dk_key)
        assert dk_prof["imdb_scaled"] >= 80.0
        assert len(dk_prof["aspects"]) == 5


def test_subsystem2_polar_radar_figure():
    """Verify 5-axis polar radar chart creation."""
    aspects = {
        "Kịch bản & Chiều sâu": 48.0,
        "Kỹ xảo & Hình ảnh": 96.0,
        "Diễn xuất & Đạo diễn": 75.0,
        "Âm nhạc & Không khí": 85.0,
        "Tính Giải trí": 92.0,
    }
    fig = sub2.build_aspect_sentiment_radar("Avatar", aspects)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 2


def test_subsystem2_prestige_paradox_figure():
    """Verify prestige paradox grouped comparison bar chart."""
    fig = sub2.build_prestige_paradox_comparison("Avatar", 79.0, 83.0, 88.0, 3, True)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) > 0


# ---------------------------------------------------------------------------
# 6. Subsystem 3 Tests (Box Office Studio Simulator)
# ---------------------------------------------------------------------------
def test_subsystem3_box_office_simulation_gbdt(gateway):
    """Verify Box Office GBDT simulator returns calibrated revenue and SHAP."""
    sim = gateway.simulate_box_office(
        budget_usd=150_000_000,
        primary_genre="Science Fiction",
        year=2009,
        release_month=7,
    )
    assert "predicted_revenue_usd" in sim
    assert sim["predicted_revenue_usd"] >= 0
    assert np.isfinite(sim["roi_pct"])
    assert 0.0 <= sim["blockbuster_prob"] <= 1.0
    _, matrix, _ = gateway.box_office_predictor.get_tree_explainer_bundle()
    assert len(sim["shap_breakdown"]) == matrix.shape[1]


def test_subsystem3_blockbuster_gauge():
    """Verify blockbuster probability Plotly gauge indicator."""
    fig = sub3.build_blockbuster_gauge(0.85)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) > 0


def test_subsystem3_box_office_waterfall(gateway):
    """Verify box office TreeSHAP waterfall figure."""
    sim = gateway.simulate_box_office(150_000_000, "Sci-Fi", 7, year=2009)
    fig = sub3.build_box_office_waterfall(
        shap_breakdown=sim["shap_breakdown"],
        base_log=sim["base_value_log"],
        pred_log=sim["pred_log_rev"],
    )
    assert isinstance(fig, go.Figure)


def test_subsystem3_budget_roi_curve(gateway):
    """Verify 2D budget vs ROI sensitivity response curve."""
    fig = sub3.build_budget_roi_curve(
        150_000_000, "Science Fiction", gateway=gateway,
        movie={"year": 2009, "release_month": 7, "genre": "Science Fiction"},
    )
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 2


# ---------------------------------------------------------------------------
# 7. Subsystem 4 Tests (Franchises & Benchmarks)
# ---------------------------------------------------------------------------
def test_subsystem4_top_grossing_bar(gateway):
    """Verify top grossing benchmark bar chart uses real silver_wikipedia_benchmarks."""
    df_top = gateway.query_top_grossing(50)
    fig = sub4.build_top_grossing_bar(df_top, limit=10)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 1
    assert len(fig.data[0].x) == 10


def test_subsystem4_franchise_bubbles(gateway):
    """Verify 20 major franchises bubble chart uses real P08 franchise metrics."""
    src_df = gateway.df_p08_franchises if not gateway.df_p08_franchises.empty else gateway.df_franchises
    fig = sub4.build_franchise_bubbles_figure(src_df)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 1
    total_points = sum(len(trace.x) for trace in fig.data)
    assert total_points >= 15


def test_subsystem4_sequel_decay_curve(gateway):
    """Verify franchise fatigue / sequel decay trajectory curve uses P08 trajectories."""
    fig = sub4.build_sequel_decay_figure(gateway.df_p08_sequels if not gateway.df_p08_sequels.empty else None)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 2
    assert len(fig.data[0].x) >= 4


# ---------------------------------------------------------------------------
# 8. Storytelling Mode Tests
# ---------------------------------------------------------------------------
def test_storytelling_lorenz_curve():
    """Verify Pareto 80/20 Lorenz curve matches empirical P03 data and key findings."""
    fig = story.build_pareto_lorenz_curve()
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 3
    lorenz_trace = fig.data[1]
    x_vals = np.asarray(lorenz_trace.x, dtype=float)
    y_vals = np.asarray(lorenz_trace.y, dtype=float)
    assert x_vals[0] == pytest.approx(0.0)
    assert x_vals[-1] == pytest.approx(100.0)
    assert y_vals[0] == pytest.approx(0.0)
    assert y_vals[-1] == pytest.approx(100.0)
    assert np.all(np.diff(y_vals) >= -1e-9)
    findings_path = Path(__file__).resolve().parent.parent.parent / "src" / "03_eda_analytics" / "outputs" / "p03_key_findings.json"
    if findings_path.exists():
        findings = json.loads(findings_path.read_text(encoding="utf-8"))
        gini_expected = findings["08_pareto"]["gini_revenue_real"]
        area_under_lorenz = float(np.trapezoid(y_vals / 100.0, x_vals / 100.0)) if hasattr(np, "trapezoid") else float(np.trapz(y_vals / 100.0, x_vals / 100.0))
        gini_from_curve = 1.0 - 2.0 * area_under_lorenz
        assert gini_from_curve == pytest.approx(gini_expected, abs=0.01)
        assert f"α={findings['11_powerlaw']['revenue_real']['alpha']:.2f}" in fig.layout.title.text


def test_storytelling_pipeline_dag_chart():
    """Verify 10-module pipeline DAG score summary chart."""
    fig = story.build_pipeline_dag_performance_chart()
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 1


# ---------------------------------------------------------------------------
# 9. Figures & Artifacts Verification Tests
# ---------------------------------------------------------------------------
def test_visualizations_export_5_figures():
    """Verify all 5 publication figures exist in docs/10_p10/figures/ in both PNG and PDF formats."""
    figures_dir = viz.get_output_dir()
    expected_figures = [
        "fig01_platform_4_subsystems_architecture",
        "fig02_storytelling_3_act_insights_synthesis",
        "fig03_tag_sentiment_radar_prestige_paradox",
        "fig04_studio_simulator_response_surface",
        "fig05_franchise_network_and_benchmarks",
    ]

    for f_base in expected_figures:
        png_f = figures_dir / f"{f_base}.png"
        pdf_f = figures_dir / f"{f_base}.pdf"
        assert png_f.exists(), f"Missing PNG figure: {png_f}"
        assert pdf_f.exists(), f"Missing PDF figure: {pdf_f}"
        assert png_f.stat().st_size > 10_000, f"PNG figure too small: {png_f}"
        assert pdf_f.stat().st_size > 5_000, f"PDF figure too small: {pdf_f}"


def test_platform_audit_json_contract():
    """Verify p10_platform_audit.json artifact contract and SLA latency (<1.0s)."""
    audit_file = Path(__file__).resolve().parent.parent.parent / "src" / "10_web_dashboard" / "artifacts" / "p10_platform_audit.json"
    assert audit_file.exists(), f"Audit file not found: {audit_file}"

    with open(audit_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["status"] == "HEALTHY_AND_READY"
    assert data["offline_first_guarantee"] is True
    assert data["lakehouse_metrics"]["total_movies_indexed"] >= 80_000
    assert data["query_latency_ms"]["sla_passed"] is True
    assert data["query_latency_ms"]["max_subsystem_latency_ms"] < 1000.0
    assert len(data["subsystems_audit"]) >= 4


@pytest.fixture(scope="module")
def p04_gateway():
    # Isolate P04 inference from unrelated P05/P06/P09 engines and source datasets.
    gw = data_gateway.PlatformDataGateway.__new__(data_gateway.PlatformDataGateway)
    gw._init_box_office_simulator()
    assert gw.box_office_error is None
    return gw


@pytest.mark.parametrize("budget,genre,month", [(15e6, "Horror", 10), (150e6, "Science Fiction", 7),
                                               (120e6, "Animation", 11)])
def test_p04_gateway_matches_published_predictor(p04_gateway, budget, genre, month):
    sim = p04_gateway.simulate_box_office(budget, genre, month, year=2009, director="Steven Spielberg")
    direct = p04_gateway.box_office_predictor.predict_one_raw(sim["raw_movie"])["prediction"]
    for key in ("revenue_usd", "revenue_usd_p10", "revenue_usd_p90", "expected_roi_pct",
                "prob_breakeven", "high_roi_score", "prob_blockbuster"):
        assert sim[key] == pytest.approx(direct[key])
    assert sim["model_version"] == direct["model_version"]
    assert sim["breakeven_prob"] == sim["prob_breakeven"]
    assert sim["blockbuster_prob"] == sim["prob_blockbuster"]
    assert sim["base_value_log"] + sum(item["shap_value"] for item in sim["shap_breakdown"]) == pytest.approx(sim["tree_output_log"])
    fig = sub3.build_box_office_waterfall(sim["shap_breakdown"], sim["base_value_log"], sim["tree_output_log"])
    # Base plus six visible effects plus the grouped remainder reconstruct the actual tree output.
    assert sum(fig.data[0].x[:-1]) == pytest.approx(sim["tree_output_log"])
    assert fig.data[0].measure[0] == "absolute"


def test_p04_budget_curve_matches_same_scenario(p04_gateway):
    with pytest.raises(ValueError, match="metadata"):
        sub3.build_budget_roi_curve(25e6, "Drama", gateway=p04_gateway)
    sim = p04_gateway.simulate_box_office(25e6, "Drama", 2, year=2005, runtime_minutes=110)
    fig = sub3.build_budget_roi_curve(25e6, "Drama", gateway=p04_gateway, movie=sim["raw_movie"])
    frame = pd.DataFrame([{**sim["raw_movie"], "budget_usd": float(x) * 1e6} for x in fig.data[2].x])
    direct = p04_gateway.box_office_predictor.predict_raw(frame)
    np.testing.assert_allclose(fig.data[2].y, direct.revenue_usd / 1e6)
    np.testing.assert_allclose(fig.data[0].y, direct.revenue_usd_p90 / 1e6)
    np.testing.assert_allclose(fig.data[3].y, direct.expected_roi_pct)
    assert fig.data[4].y[0] == pytest.approx(sim["revenue_usd"] / 1e6)


def test_p04_gateway_rejects_invalid_year_and_metadata(p04_gateway):
    with pytest.raises(ValueError):
        p04_gateway.simulate_box_office(25e6, "Drama", 13, year=2009)
    with pytest.raises(ValueError):
        p04_gateway.simulate_box_office(25e6, "Drama", 2, year=2099)
    # An explicit, user-supplied CPI factor enables a year outside the saved table.
    sim = p04_gateway.simulate_box_office(25e6, "Drama", 2, year=2099, cpi_multiplier=0.5)
    assert np.isfinite(sim["revenue_usd"])


def test_p04_load_failure_is_visible_without_surrogate(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("P04 delivery missing")
    monkeypatch.setattr(data_gateway, "import_module", missing)
    gw = data_gateway.PlatformDataGateway.__new__(data_gateway.PlatformDataGateway)
    gw._init_box_office_simulator()
    assert gw.box_office_predictor is None
    with pytest.raises(RuntimeError, match="P04 delivery missing"):
        gw.simulate_box_office(25e6, "Drama", 2, year=2009)


def test_p04_streamlit_form_and_prediction(p04_gateway):
    from streamlit.testing.v1 import AppTest
    # Exercise the actual renderer without starting unrelated recommender engines.
    app = AppTest.from_string("""
import importlib
import streamlit as st
module = importlib.import_module('src.10_web_dashboard.data_gateway')
view = importlib.import_module('src.10_web_dashboard.subsystem3_box_office_simulator')
if 'gateway' not in st.session_state:
    gw = module.PlatformDataGateway.__new__(module.PlatformDataGateway)
    gw._init_box_office_simulator()
    st.session_state.gateway = gw
view.render_subsystem3_view(st.session_state.gateway)
""", default_timeout=60)
    app.run()
    assert not app.exception
    app.radio[0].set_value("Nhập phim / kịch bản mới").run()
    assert not app.exception
    app.button[-1].click().run()
    assert not app.exception
    assert not app.error
    assert len(app.metric) == 4
    profile = app.session_state['p04_result']['input_profile']
    assert app.session_state['p04_result']['model_version'] == p04_gateway.get_box_office_predictor(profile).bundle['model_version']
    first = app.session_state['p04_result']['revenue_usd']
    app.slider(key='p04_budget').set_value(25_000_000)
    app.button[-1].click().run()
    assert not app.exception
    assert app.session_state['p04_result']['raw_movie']['budget_usd'] == 25_000_000
    assert app.session_state['p04_result']['revenue_usd'] != first
    # Unavailable CPI must display an error and clear the preceding successful prediction.
    app.number_input[0].set_value(2099)
    app.button[-1].click().run()
    assert not app.exception
    assert app.error
    assert 'p04_result' not in app.session_state


def test_p04_catalog_has_no_targets_and_correct_franchise(p04_gateway, monkeypatch):
    real_read = pd.read_parquet
    reads = []
    def inspect_read(path, *args, **kwargs):
        if str(path).endswith("p03_analysis_table.parquet"):
            columns = kwargs.get("columns")
            assert columns is not None
            assert not set(columns) & {"revenue", "revenue_real", "roi", "profit", "is_blockbuster", "imdb_votes", "vote_count"}
            reads.append(columns)
        return real_read(path, *args, **kwargs)
    monkeypatch.setattr(pd, "read_parquet", inspect_read)
    module = importlib.import_module("src.04_box_office_prediction.data")
    metadata, records, provenance = module.load_inference_catalog()
    assert reads
    assert not set(records) & {"revenue", "revenue_real", "roi", "profit", "is_blockbuster"}
    p04_gateway._p04_catalog = (metadata, records, provenance)
    # Verify the real known incident without fixing any prediction to a target amount.
    key = metadata.loc[metadata.title.eq("The Dark Knight") & metadata.year.eq(2008), "movie_key"].iloc[0]
    row = records.loc[records.movie_key.eq(key)].iloc[0]
    assert "franchise:star wars" not in row.franchise_entities
    assert "franchise:batman" in row.franchise_entities
    assert len(row.genres_gold) > 1
    assert row.cast_count > 0
    actual = p04_gateway.simulate_box_office_record(row.to_dict())
    expected = p04_gateway.box_office_predictor.predict_raw(records.loc[records.movie_key.eq(key)]).iloc[0]
    assert actual["revenue_usd"] == pytest.approx(expected.revenue_usd)
    assert "actual_revenue_usd" not in actual


def test_p04_catalog_streamlit_prediction(p04_gateway):
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string("""
import importlib
import streamlit as st
module = importlib.import_module('src.10_web_dashboard.data_gateway')
view = importlib.import_module('src.10_web_dashboard.subsystem3_box_office_simulator')
if 'gateway' not in st.session_state:
    gw = module.PlatformDataGateway.__new__(module.PlatformDataGateway)
    gw._init_box_office_simulator()
    st.session_state.gateway = gw
view.render_subsystem3_view(st.session_state.gateway)
""", default_timeout=90)
    app.run()
    assert not app.exception
    app.selectbox[0].select(155).run()
    app.button[-1].click().run()
    assert not app.exception
    assert not app.error
    result = app.session_state['p04_result']
    assert result['catalog_movie_key'] == 155
    assert result['actual_revenue_usd'] > 0
    assert 'revenue' not in result['raw_movie']
    assert 'actual_revenue_usd' not in result['raw_movie']
    assert len(app.metric) == 4


def test_p04_sparse_profile_matches_api_and_curve(p04_gateway):
    sim = p04_gateway.simulate_box_office(185e6, "Action", 7, year=2008,
                                        runtime_minutes=152, input_profile="sparse", franchise_known=0)
    p = p04_gateway.box_office_predictor.for_input_profile("sparse")
    expected = p.predict_one_raw(sim["raw_movie"])["prediction"]
    assert sim["input_profile"] == "sparse"
    assert sim["revenue_usd"] == pytest.approx(expected["revenue_usd"])
    assert sim["base_value_log"] + sum(x["shap_value"] for x in sim["shap_breakdown"]) == pytest.approx(sim["tree_output_log"])
    curve = sub3.build_budget_roi_curve(185e6, "Action", gateway=p04_gateway,
                                      movie=sim["raw_movie"], input_profile="sparse")
    assert curve.data[4].y[0] == pytest.approx(sim["revenue_usd"] / 1e6)
    assert sim["input_feature_count"] < len(p.feature_columns)
    assert "cast_count" not in sim["missing_used_features"]
    assert "cast_count" not in p.bundle["preprocessor"].transformers_[0][2]


def test_p04_sparse_cache_rejects_modified_payload(tmp_path, monkeypatch):
    models = importlib.import_module("src.04_box_office_prediction.models")
    delivery = importlib.import_module("src.04_box_office_prediction.delivery")
    import joblib
    calls = []
    class Reference:
        bundle = {"data": {"training_movie_keys": {"scheme": "test", "hashes": ["one"]}}}
    def train(output, **kwargs):
        calls.append(output)
        output.mkdir(parents=True)
        payload = {"marker": len(calls)}
        metrics = {"candidate": {"rmse_log": 1., "mae_usd": 1., "mdape_pct": 1.},
                   "reference": {"rmse_log": 2., "mae_usd": 2., "mdape_pct": 2.}}
        report = {"validation": {"basic": metrics, "minimal": metrics}}
        joblib.dump(payload, output / "training_plan.joblib")
        (output / "model_selection.json").write_text(json.dumps(report), encoding="utf-8")
        return payload, report
    monkeypatch.setattr(models, "train_sparse_input_profile", train)
    monkeypatch.setattr(models, "sparse_input_source_fingerprints", lambda: {"source": "stable"})
    first, _ = models.ensure_sparse_input_profile(Reference(), tmp_path)
    second, _ = models.ensure_sparse_input_profile(Reference(), tmp_path)
    assert first == second
    assert len(calls) == 1
    manifest = json.loads((tmp_path / "sparse_profile_cache.json").read_text())
    (tmp_path / manifest["relative_model_path"]).write_bytes(b"corrupt")
    third, _ = models.ensure_sparse_input_profile(Reference(), tmp_path)
    assert len(calls) == 2
    assert third != first
