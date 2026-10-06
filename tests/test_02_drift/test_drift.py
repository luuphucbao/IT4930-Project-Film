import importlib

import numpy as np
import pytest
import duckdb

drift = importlib.import_module("src.02_data_quality.drift")


def test_identical_distributions():
    values = np.arange(200, dtype=float)
    result = drift.compare_numeric(values, values)
    assert result["ks_D"] == 0
    assert result["wasserstein_raw"] == 0
    assert result["psi"]["value"] == 0


def test_shift_and_outer_tail_bins():
    ref = np.arange(200, dtype=float)
    current = ref + 10000
    result = drift.compare_numeric(ref, current)
    assert result["wasserstein_raw"] == pytest.approx(10000)
    assert result["ks_D"] == 1
    assert result["psi"]["current_counts"][-1] == 200
    assert np.isfinite(result["psi"]["value"])


def test_constant_reference_is_explicitly_unavailable():
    result = drift.compare_numeric(np.ones(200), np.ones(200) * 2)
    assert result["psi"]["status"] == "NOT_AVAILABLE"
    assert result["wasserstein_reference_IQR"] is None


def test_insufficient_missing_values_not_run():
    result = drift.compare_numeric([np.nan] * 100 + [1], [1] * 101)
    assert result["status"] == "NOT_RUN"
    assert result["reference_missing_or_nonfinite"] == 100


def test_bh_adjust_independent_hand_calculation():
    assert drift.bh_adjust([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.04, 0.04])
    with pytest.raises(ValueError):
        drift.bh_adjust([np.nan])


def cohort_connection(rows=200):
    con = duckdb.connect(":memory:")
    con.execute("CREATE TABLE dim_movie(movie_key BIGINT, release_year INTEGER, catalog_source VARCHAR)")
    con.execute("INSERT INTO dim_movie SELECT i, CASE WHEN i<100 THEN 1985 ELSE 1995 END, 'movielens_archive' FROM range(?) t(i)", [rows])
    con.execute("CREATE TABLE _p02_trusted_kaggle AS SELECT movie_key AS tmdb_id, release_year AS year, 1000.0+movie_key AS budget, 2000.0+movie_key AS gross, 90+movie_key%10 AS runtime, 6.0+movie_key%3 AS score FROM dim_movie")
    return con


def test_evidently_real_api_on_explicit_synthetic_fixture(tmp_path):
    pytest.importorskip("evidently")
    try:
        drift.importlib.metadata.version("evidently")
    except drift.importlib.metadata.PackageNotFoundError:
        pytest.skip("Evidently distribution metadata unavailable")
    with cohort_connection() as con:
        result = drift.MovieDriftMonitor(con, tmp_path, "synthetic-fixture").run()
    assert result["evidently_status"] == "PASS"
    assert result["eligible_features"] == 6
    assert (tmp_path / "drift/evidently_report.html").stat().st_size > 0
    assert "Evidently report" in (tmp_path / "drift/report.html").read_text(encoding="utf-8")


def test_no_broken_evidently_link_when_cohort_too_small(tmp_path):
    with cohort_connection(10) as con:
        result = drift.MovieDriftMonitor(con, tmp_path, "synthetic-fixture").run()
    assert result["evidently_status"] == "NOT_RUN"
    assert "href='evidently_report.html'" not in (tmp_path / "drift/report.html").read_text(encoding="utf-8")


def test_missing_evidently_metadata_keeps_core_metrics(tmp_path, monkeypatch):
    def missing(name):
        raise drift.importlib.metadata.PackageNotFoundError(name)
    monkeypatch.setattr(drift.importlib.metadata, "version", missing)
    with cohort_connection() as con:
        result = drift.MovieDriftMonitor(con, tmp_path, "fixture").run()
    assert result["eligible_features"] == 6
    assert result["evidently_status"] == "NOT_RUN"
    assert (tmp_path / "drift/summary.json").exists()
