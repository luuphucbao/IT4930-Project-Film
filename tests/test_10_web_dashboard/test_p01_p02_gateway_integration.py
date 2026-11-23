"""Unit and Integration Tests for P01 Lakehouse Enrichment & P02 Feature Store on Web Gateway.

Covers:
1. P02 delivery ZIP SHA-256 verification, COMPLETED.json check, and atomic extraction.
2. Rejection of corrupted ZIP via SHA-256 mismatch error.
3. Mapping of 29 P02 Feature Store features (54 columns) into gateway.movie_meta.
4. Strict preservation of NULL != 0 semantics for unobserved features.
5. Preservation of WARN and NOT_AVAILABLE governance labels in P02 summary.
6. Registration and uniqueness of P02 trusted_franchise_membership (74 pairs).
7. Mapping of P01 Gold fact_box_office_financials into gateway.movie_meta.
8. Gold bridge_movie_person + dim_person director and top cast coverage (>= 11,500 films).
9. Offline enrichment of movielens_archive with Silver IMDb genres (>= 95%) & ratings (>= 85%).
10. Transparent overview_display and overview_source separation for movielens_archive.
11. Recovery of missing tmdb_2026 overviews from silver_movie_enrichment OMDb plots.
12. Bug-free fallback in query_top_grossing() when df_benchmarks is empty.
13. SVG poster renderer handling of IMDb genre names and missing rating ("N/A", no fake "7.5").
14. Live Lakehouse telemetry contract and honest Storytelling Mode Act 1 data representation.
15. SLA latency (< 100 ms) for resolve_movie and search_movies after gateway initialization.
"""

from __future__ import annotations

import base64
import importlib
import json
import time
from pathlib import Path

import pandas as pd
import pytest

data_gateway = importlib.import_module("src.10_web_dashboard.data_gateway")
poster_renderer = importlib.import_module("src.10_web_dashboard.poster_renderer")
storytelling_mode = importlib.import_module("src.10_web_dashboard.storytelling_mode")


@pytest.fixture(scope="module")
def gateway():
    """Shared singleton gateway instance for P01 & P02 integration tests."""
    return data_gateway.get_gateway()


# ---------------------------------------------------------------------------
# 1. P02 Feature Store & Data Contracts Integration Tests
# ---------------------------------------------------------------------------
def test_p02_delivery_auto_extraction_and_checksum_validation(gateway):
    """Verify P02 delivery bundle is validated, extracted, and loaded with (96187, 54) shape."""
    assert gateway.p02_run_dir is not None
    assert gateway.p02_run_dir.exists()
    assert (gateway.p02_run_dir / "COMPLETED.json").exists()
    assert gateway.df_features.shape == (96187, 54)
    assert gateway.features_df is gateway.df_features

    # Verify SHA-256 validator passes on real P02 ZIP
    meta = gateway._verify_p02_zip_checksum()
    assert meta.get("delivery_run_id") == "delivery-656d7637f5714ca081ff"
    assert len(meta.get("sha256", "")) == 64


def test_p02_checksum_mismatch_raises_error(tmp_path):
    """Verify corrupted P02 ZIP is rejected by SHA-256 verification."""
    bad_zip = tmp_path / "corrupted.zip"
    bad_zip.write_bytes(b"corrupted-zip-payload")
    checksum_file = tmp_path / "corrupted.zip.sha256.json"
    checksum_file.write_text(
        json.dumps(
            {
                "delivery_run_id": "delivery-test",
                "sha256": "0" * 64,
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="SHA-256 checksum mismatch"):
        data_gateway.PlatformDataGateway._verify_p02_zip_checksum(
            zip_path=bad_zip,
            checksum_file=checksum_file,
        )


def test_p02_features_mapped_into_movie_meta_for_known_film(gateway):
    """Verify known film (Inception) has P02 Feature Store fields mapped into movie_meta."""
    inc_key = gateway.resolve_movie("Inception (2010)") or gateway.resolve_movie("Inception")
    assert inc_key is not None
    meta = gateway.movie_meta[inc_key]

    assert meta["feature_version"] == "1.1.0"
    assert meta["source_snapshot_id"] is not None and len(meta["source_snapshot_id"]) == 64
    assert meta["star_power_snapshot"] is not None and meta["star_power_snapshot"] > 0
    assert meta["director_power_snapshot"] is not None and meta["director_power_snapshot"] > 0
    assert meta["rating_bayesian_snapshot"] is not None and meta["rating_bayesian_snapshot"] > 3.5
    assert meta["rating_count_snapshot"] is not None and meta["rating_count_snapshot"] > 1000
    assert meta["budget_log1p"] is not None and meta["budget_log1p"] > 10.0
    assert meta["finance_covered"] is True
    assert meta["credits_covered"] is True
    assert meta["ratings_covered"] is True


def test_p02_null_semantics_preserved_not_coerced_to_zero(gateway):
    """Verify unobserved features remain None in movie_meta and are never coerced to 0.0."""
    null_star_power = sum(1 for m in gateway.movie_meta.values() if m["star_power_snapshot"] is None)
    null_dir_power = sum(1 for m in gateway.movie_meta.values() if m["director_power_snapshot"] is None)
    null_metascore = sum(1 for m in gateway.movie_meta.values() if m["metascore"] is None)
    null_fran_mom = sum(1 for m in gateway.movie_meta.values() if m["franchise_momentum_snapshot"] is None)

    # Out of 96,187 movies, only 5,573 have star_power_snapshot and 2,626 have director_power_snapshot
    assert null_star_power > 85_000
    assert null_dir_power > 90_000
    assert null_metascore > 95_000
    assert null_fran_mom > 96_000


def test_p02_governance_preserves_warn_and_not_available(gateway):
    """Verify P02 governance summary preserves WARN and NOT_AVAILABLE labels honestly."""
    gov = gateway.get_p02_governance_summary()
    assert gov["total_checks"] == 239
    assert gov["passed_checks"] == 202
    assert gov["warning_checks"] == 37
    assert gov["fatal_failures"] == 0
    assert gov["quality_status"] == "WARN"
    assert gov["asof_status"] == "NOT_AVAILABLE"
    assert gov["predictive_status"] == "NOT_AVAILABLE"
    assert gov["candidate_status"] == "CANDIDATE_UNVERIFIED"
    assert gov["meaningful_feature_count"] == 29
    assert gov["total_columns"] == 54
    assert 0.0 < gov["rating_drift_ks_d"] < 0.05
    assert 0.0 < gov["rating_drift_psi"] < 0.05


def test_p02_trusted_franchise_membership_registered(gateway):
    """Verify P02 trusted_franchise_membership (74 pairs) is loaded and queryable in DuckDB."""
    df_tf = gateway.trusted_franchise_df
    assert len(df_tf) == 74
    assert set(["movie_key", "franchise_name"]).issubset(df_tf.columns)
    assert len(df_tf.drop_duplicates(subset=["movie_key", "franchise_name"])) == 74

    cnt = gateway.con.execute("SELECT COUNT(*) FROM p02_trusted_franchise_membership").fetchone()[0]
    assert cnt == 74


# ---------------------------------------------------------------------------
# 2. P01 Lakehouse & movielens_archive Offline Enrichment Tests
# ---------------------------------------------------------------------------
def test_p01_gold_financials_mapped_into_movie_meta(gateway):
    """Verify Gold fact_box_office_financials fields are mapped into movie_meta."""
    avatar_key = gateway.resolve_movie("Avatar (2009)") or gateway.resolve_movie("Avatar")
    assert avatar_key is not None
    meta = gateway.movie_meta[avatar_key]

    assert meta["budget"] is not None and meta["budget"] >= 200_000_000
    assert meta["revenue"] is not None and meta["revenue"] >= 2_000_000_000
    assert meta["roi"] is not None and meta["roi"] > 1.0
    assert meta["imdb_rating"] is not None and meta["imdb_rating"] >= 7.0
    assert meta["is_oscar_winner"] is True
    assert meta["awards_count"] is not None and meta["awards_count"] >= 1


def test_p01_gold_directors_and_cast_coverage(gateway):
    """Verify Gold bridge_movie_person + dim_person (+ Silver fallback) provides >= 11,500 directors."""
    directors_count = sum(
        1 for m in gateway.movie_meta.values() if m.get("director") and m["director"] != "Unknown"
    )
    cast_count = sum(1 for m in gateway.movie_meta.values() if m.get("top_cast"))
    assert directors_count >= 11_500
    assert cast_count >= 11_000


def test_p01_movielens_archive_enriched_with_imdb_genres_and_ratings(gateway):
    """Verify offline Silver IMDb enrichment lifts genres coverage >= 95% and IMDb rating >= 85%."""
    total = len(gateway.movie_meta)
    assert total == 96_187

    genres_count = sum(1 for m in gateway.movie_meta.values() if m.get("genres"))
    imdb_count = sum(1 for m in gateway.movie_meta.values() if m.get("imdb_rating") is not None)

    assert genres_count / total >= 0.95
    assert imdb_count / total >= 0.85


def test_p01_movielens_archive_overview_display_and_source_transparency(gateway):
    """Verify movielens_archive films keep overview='' while providing transparent overview_display."""
    archive_films = [
        m for m in gateway.movie_meta.values() if m.get("catalog_source") == "movielens_archive"
    ]
    assert len(archive_films) == 84_430

    sample = archive_films[0]
    assert sample["overview"] == ""
    assert sample["has_real_overview"] is False
    assert sample["overview_source"] == "archive_context_summary"
    assert "Hồ sơ lưu trữ MovieLens/IMDb" in sample["overview_display"]


def test_p01_tmdb_missing_overview_recovered_from_omdb_plot(gateway):
    """Verify tmdb_2026 films with missing TMDB overview but valid OMDb plot are recovered."""
    omdb_recovered = [
        m for m in gateway.movie_meta.values() if m.get("overview_source") == "omdb"
    ]
    assert len(omdb_recovered) >= 40
    for film in omdb_recovered[:5]:
        assert film["has_real_overview"] is True
        assert len(film["overview"]) > 15
        assert film["overview"] == film["overview_display"]


def test_query_top_grossing_fallback_without_benchmarks_no_keyerror(gateway, monkeypatch):
    """Verify query_top_grossing() works cleanly when df_benchmarks is empty (no KeyError)."""
    monkeypatch.setattr(gateway, "df_benchmarks", pd.DataFrame())
    top_df = gateway.query_top_grossing(limit=10)
    assert isinstance(top_df, pd.DataFrame)
    assert len(top_df) == 10
    assert "movie_key" in top_df.columns

    # Also test second fallback when df_financials is empty
    monkeypatch.setattr(gateway, "df_financials", pd.DataFrame())
    top_df2 = gateway.query_top_grossing(limit=5)
    assert isinstance(top_df2, pd.DataFrame)
    assert len(top_df2) == 5


# ---------------------------------------------------------------------------
# 3. Poster SVG, Telemetry & SLA Tests
# ---------------------------------------------------------------------------
def test_poster_renderer_handles_imdb_genres_and_missing_rating():
    """Verify SVG poster renderer supports IMDb genre names and displays 'N/A' when rating is None."""
    uri = poster_renderer.generate_svg_poster_base64(
        title="Classic Film-Noir Archive",
        release_year=1946,
        genres={"Film-Noir", "Sci-Fi"},
        rating=None,
        director="Unknown",
    )
    b64_data = uri.split(",")[1]
    svg_text = base64.b64decode(b64_data).decode("utf-8")
    assert "★ N/A" in svg_text
    assert "7.5" not in svg_text
    assert "Đạo diễn: Unknown" not in svg_text


def test_lakehouse_telemetry_contract_and_storytelling_honesty(gateway):
    """Verify get_lakehouse_telemetry() contract and Storytelling DAG chart labels."""
    tel = gateway.get_lakehouse_telemetry()
    assert tel["total_movies"] == 96_187
    assert tel["tmdb_movies"] == 11_757
    assert tel["archive_movies"] == 84_430
    assert tel["tmdb_movies"] + tel["archive_movies"] == tel["total_movies"]
    assert tel["genres_coverage_pct"] >= 95.0
    assert tel["imdb_rating_coverage_pct"] >= 85.0
    assert tel["p02_governance"]["quality_status"] == "WARN"
    assert tel["p02_governance"]["asof_status"] == "NOT_AVAILABLE"

    fig = storytelling_mode.build_pipeline_dag_performance_chart(gateway)
    y_labels = " | ".join(str(x) for x in fig.data[0].y)
    assert "202 PASS" in y_labels
    assert "37 WARN" in y_labels


def test_gateway_lookup_latency_under_sla(gateway):
    """Verify resolve_movie and search_movies respond well under 100 ms SLA."""
    t0 = time.perf_counter()
    key = gateway.resolve_movie("Interstellar (2014)")
    dt_resolve = (time.perf_counter() - t0) * 1000.0
    assert key is not None
    assert dt_resolve < 100.0

    t1 = time.perf_counter()
    results = gateway.search_movies("Godfather", limit=10)
    dt_search = (time.perf_counter() - t1) * 1000.0
    assert len(results) > 0
    assert dt_search < 100.0
