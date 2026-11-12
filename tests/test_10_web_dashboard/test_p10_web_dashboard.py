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


# ---------------------------------------------------------------------------
# 5. Subsystem 2 Tests (Tag Radar & Prestige Paradox)
# ---------------------------------------------------------------------------
def test_subsystem2_aspect_sentiment_profile(gateway):
    """Verify sentiment profile synthesis for Avatar (2009)."""
    avatar_key = gateway.resolve_movie("Avatar") or 19995
    profile = sub2.get_movie_aspect_sentiment_profile(gateway, avatar_key)
    assert isinstance(profile, dict)
    assert "aspects" in profile
    assert profile["vfx_pos_pct"] >= 90.0
    assert profile["has_evidence"] is True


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
        director_power=0.90,
        star_power=0.85,
        release_month=7,
        is_franchise=True,
    )
    assert "predicted_revenue_usd" in sim
    assert sim["predicted_revenue_usd"] > 150_000_000
    assert sim["roi_pct"] > 0
    assert 0.0 <= sim["blockbuster_prob"] <= 1.0
    assert len(sim["shap_breakdown"]) == 7


def test_subsystem3_blockbuster_gauge():
    """Verify blockbuster probability Plotly gauge indicator."""
    fig = sub3.build_blockbuster_gauge(0.85)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) > 0


def test_subsystem3_box_office_waterfall(gateway):
    """Verify box office TreeSHAP waterfall figure."""
    sim = gateway.simulate_box_office(150_000_000, "Sci-Fi", 0.90, 0.85, 7, True)
    fig = sub3.build_box_office_waterfall(
        shap_breakdown=sim["shap_breakdown"],
        base_log=sim["base_value_log"],
        pred_log=sim["pred_log_rev"],
    )
    assert isinstance(fig, go.Figure)


def test_subsystem3_budget_roi_curve():
    """Verify 2D budget vs ROI sensitivity response curve."""
    fig = sub3.build_budget_roi_curve(150_000_000, "Science Fiction")
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 2


# ---------------------------------------------------------------------------
# 7. Subsystem 4 Tests (Franchises & Benchmarks)
# ---------------------------------------------------------------------------
def test_subsystem4_top_grossing_bar(gateway):
    """Verify top grossing benchmark bar chart."""
    df_top = gateway.query_top_grossing(10)
    fig = sub4.build_top_grossing_bar(df_top, limit=10)
    assert isinstance(fig, go.Figure)


def test_subsystem4_franchise_bubbles(gateway):
    """Verify 20 major franchises bubble chart."""
    fig = sub4.build_franchise_bubbles_figure(gateway.franchise_df)
    assert isinstance(fig, go.Figure)


def test_subsystem4_sequel_decay_curve():
    """Verify franchise fatigue / sequel decay trajectory curve."""
    fig = sub4.build_sequel_decay_figure()
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 2


# ---------------------------------------------------------------------------
# 8. Storytelling Mode Tests
# ---------------------------------------------------------------------------
def test_storytelling_lorenz_curve():
    """Verify Pareto 80/20 Lorenz curve."""
    fig = story.build_pareto_lorenz_curve()
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 2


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
