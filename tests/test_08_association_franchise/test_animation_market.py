"""Phần thử nghiệm TMDB + IMDb (fetch_tmdb.py, animation_market.py), chạy trên dữ liệu giả, không gọi API."""
import importlib

import numpy as np
import pandas as pd
import pytest

market = importlib.import_module("src.08_association_franchise.animation_market")
fetch = importlib.import_module("src.08_association_franchise.fetch_tmdb")


def test_studio_priority_ghibli_before_disney_and_pixar_before_disney():
    assert market.studio_of("Walt Disney Pictures|Studio Ghibli") == "Studio Ghibli"
    assert market.studio_of("Walt Disney Pictures|Pixar") == "Pixar"
    assert market.studio_of("DreamWorks Animation|Aardman") == "Aardman"
    assert market.studio_of("Walt Disney Animation Studios") == "Disney"


def test_studio_fallbacks():
    assert market.studio_of("Toei Animation", "ja") == market.JAPAN_OTHER
    assert market.studio_of("Toei Animation", "en") == market.OTHER_STUDIO
    assert market.studio_of(None) == market.OTHER_STUDIO
    assert market.studio_of("") == market.OTHER_STUDIO


def test_period_boundaries():
    assert market.period_of(1995) == "1995–1999"
    assert market.period_of(1999) == "1995–1999"
    assert market.period_of(2000) == "2000–2004"
    assert market.period_of(2020) == "2020–2025"
    assert market.period_of(2025) == "2020–2025"
    assert market.period_of(1994) is None
    assert market.period_of(2026) is None


def test_ols_bootstrap_recovers_known_coefficients():
    rng = np.random.default_rng(0)
    n = 400
    x1 = rng.normal(size=n)
    x2 = rng.integers(0, 2, n).astype(float)
    y = 1.5 + 2.0 * x1 - 0.7 * x2 + rng.normal(scale=0.1, size=n)
    x = np.column_stack([np.ones(n), x1, x2])
    out = market.ols_bootstrap(x, y, ["const", "x1", "x2"], n_boot=200)
    assert out["coefs"]["x1"]["coef"] == pytest.approx(2.0, abs=0.03)
    assert out["coefs"]["x2"]["coef"] == pytest.approx(-0.7, abs=0.05)
    low, high = out["coefs"]["x1"]["ci95"]
    assert low < 2.0 < high
    assert out["r2"] > 0.99


def test_design_uses_reference_studio_as_baseline():
    df = pd.DataFrame({"v": [1, 2, 3, 4], "studio": ["Pixar", "Khác", "Disney", "Pixar"]})
    x, names = market.design(df, ["v"], "studio")
    assert names == ["const", "v", "Disney", "Pixar"]
    assert x.shape == (4, 4)


def test_kruskal_epsilon2_matches_formula():
    groups = [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]]
    out = market.kruskal_epsilon2(groups)
    assert out["k"] == 3 and out["n"] == 12
    assert out["epsilon2"] == pytest.approx((out["H"] - 3 + 1) / (12 - 3))
    assert out["p"] < 0.01
    same = market.kruskal_epsilon2([[1, 2, 3], [1, 2, 3]])
    assert same["epsilon2"] <= 0


def test_period_summary_counts_and_loss_share():
    films = pd.DataFrame({
        "group": ["animation"] * 3 + ["live_action"],
        "period": ["1995–1999"] * 4,
        "revenue_real": [10, 30, 50, 5], "budget_real": [20, 10, 10, 10],
        "ratio": [0.5, 3.0, 5.0, 0.5],
    })
    s = market.period_summary(films).set_index("group")
    assert s.loc["animation", "n_films"] == 3
    assert s.loc["animation", "median_ratio"] == 3.0
    assert s.loc["animation", "share_revenue_below_budget"] == pytest.approx(1 / 3)
    assert s.loc["live_action", "share_revenue_below_budget"] == 1.0


def test_mark_sequels_only_later_films_of_a_collection():
    films = pd.DataFrame({
        "collection_id": [1.0, 1.0, np.nan, 2.0],
        "release_date": pd.to_datetime(["2001-05-01", "2004-05-01", "2003-01-01", "2010-01-01"]),
    })
    assert market.mark_sequels(films).tolist() == [False, True, False, False]


def test_detail_record_flattens_lists():
    detail = {"id": 7, "title": "A", "budget": 10, "revenue": 0, "imdb_id": "",
              "production_companies": [{"id": 3, "name": "Pixar"}, {"id": 2, "name": "Walt Disney Pictures"}],
              "genres": [{"id": 16, "name": "Animation"}],
              "belongs_to_collection": {"id": 99, "name": "A Collection"}}
    rec = fetch.detail_record(detail, "animation", 2001, 1)
    assert rec["production_companies"] == "Pixar|Walt Disney Pictures"
    assert rec["collection_id"] == 99
    assert rec["imdb_id"] is None and rec["revenue"] == 0


def test_read_token_fails_clearly_without_token(tmp_path, monkeypatch):
    monkeypatch.delenv("TMDB_API_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="TMDB_API_TOKEN"):
        fetch.read_token(tmp_path / ".env")


def test_era_boundaries():
    assert market.era_of(2014) == "1995–2014"
    assert market.era_of(2015) == "2015–2019"
    assert market.era_of(2020) == market.era_of(2021) == "2020–2021"
    assert market.era_of(2022) == market.era_of(2025) == "2022–2025"
    assert market.era_of(1994) is None


def test_recovery_ratio_of_medians():
    out, logs = market.recovery([2.0, 2.0, 2.0], [4.0, 4.0, 4.0], n_boot=50)
    assert out["recovery"] == pytest.approx(0.5)
    assert out["ci95"] == pytest.approx([0.5, 0.5])
    assert len(logs) == 50


def test_select_live_action_is_reproducible_subset_in_order():
    cands = list(range(300))
    a = fetch.select_live_action(cands, 2010, n=80)
    assert a == fetch.select_live_action(cands, 2010, n=80)
    assert len(a) == 80 and a == sorted(a) and set(a) <= set(cands)
    assert a != fetch.select_live_action(cands, 2011, n=80)
    assert fetch.select_live_action(cands[:5], 2010, n=80) == cands[:5]


def test_rating_group_merges_mpa_ratings():
    assert market.rating_group("G") == market.rating_group("PG") == "G/PG"
    assert market.rating_group("PG-13") == "PG-13"
    assert market.rating_group("R") == market.rating_group("NC-17") == "R"
    assert market.rating_group(None) is None and market.rating_group("NR") is None


def test_us_certification_prefers_theatrical_and_ignores_other_countries():
    results = [
        {"iso_3166_1": "GB", "release_dates": [{"type": 3, "certification": "12A"}]},
        {"iso_3166_1": "US", "release_dates": [{"type": 4, "certification": "PG-13"},
                                               {"type": 3, "certification": "PG"},
                                               {"type": 1, "certification": ""}]},
    ]
    assert fetch.us_certification(results) == "PG"
    assert fetch.us_certification([{"iso_3166_1": "US", "release_dates": [{"type": 3, "certification": "NR"}]}]) is None
    assert fetch.us_certification(results[:1]) is None


def test_theatrical_countries_counts_only_type_2_or_3():
    results = [
        {"iso_3166_1": "US", "release_dates": [{"type": 3}]},
        {"iso_3166_1": "FR", "release_dates": [{"type": 2}, {"type": 4}]},
        {"iso_3166_1": "DE", "release_dates": [{"type": 4}, {"type": 5}]},
    ]
    assert fetch.theatrical_countries(results) == ["FR", "US"]
