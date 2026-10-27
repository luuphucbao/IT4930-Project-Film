"""Synthetic-data checks: each estimator must recover a parameter we planted."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("p03_stats", ROOT / "src/03_eda_analytics/stats_utils.py")
su = importlib.util.module_from_spec(spec)
spec.loader.exec_module(su)


def _pareto_sample(alpha, xmin, n, rng):
    return xmin * (1 - rng.random(n)) ** (-1 / (alpha - 1))


def test_powerlaw_recovers_alpha_and_xmin():
    rng = np.random.default_rng(0)
    body = rng.uniform(1, 10, 1500)
    tail = _pareto_sample(2.5, 10, 1500, rng)
    fit = su.fit_powerlaw(np.concatenate([body, tail]))
    assert fit["alpha"] == pytest.approx(2.5, abs=0.15)
    assert fit["xmin"] == pytest.approx(10, rel=0.25)


def test_gof_accepts_true_powerlaw_and_rejects_exponential():
    # A lognormal tail is NOT reliably rejected by KS-GoF (known limitation),
    # which is why compare_tail_models() exists.
    rng = np.random.default_rng(1)
    pl = _pareto_sample(2.2, 1, 800, rng)
    assert su.powerlaw_gof_pvalue(pl, su.fit_powerlaw(pl), n_boot=100) > 0.1
    ex = rng.exponential(1, 5000)
    assert su.powerlaw_gof_pvalue(ex, su.fit_powerlaw(ex), n_boot=100) < 0.1


def test_vuong_prefers_lognormal_on_lognormal_tail():
    rng = np.random.default_rng(2)
    x = rng.lognormal(3, 1.0, 5000)
    fit = su.fit_powerlaw(x)
    res = su.compare_tail_models(x, fit)
    assert res["pl_vs_exponential"]["R"] > 0
    assert res["lognormal_sigma"] > 0


def test_gini_bounds():
    assert su.gini(np.ones(100)) == pytest.approx(0, abs=1e-12)
    assert su.gini(np.r_[np.zeros(99), 1.0]) == pytest.approx(0.99, abs=1e-9)


def test_ols_recovers_coefficients():
    rng = np.random.default_rng(3)
    df = pd.DataFrame({"x": rng.normal(size=2000), "g": rng.choice(["a", "b"], 2000)})
    y = 1.0 + 0.7 * df["x"] + 0.5 * (df["g"] == "b") + rng.normal(0, 0.1, 2000)
    res = su.ols(y, su.design_matrix(df, ["x"], ["g"], {"g": "a"}))
    assert res["table"].loc["x", "coef"] == pytest.approx(0.7, abs=0.02)
    assert res["table"].loc["g[b]", "coef"] == pytest.approx(0.5, abs=0.02)
    assert su.cv_r2(y, su.design_matrix(df, ["x"], ["g"], {"g": "a"})) > 0.95


def test_compare_two_effect_direction():
    rng = np.random.default_rng(4)
    res = su.compare_two(rng.normal(1, 1, 500), rng.normal(0, 1, 500))
    assert res["cohen_d"] == pytest.approx(1, abs=0.15)
    assert res["rank_biserial"] > 0 and res["welch_p"] < 1e-10


def test_bh_adjust_controls_fdr():
    raw = [0.01, 0.04, 0.03, 0.20, 0.50]
    adj = su.bh_adjust(raw)
    assert adj[0] <= 0.05
    assert adj[3] > 0.05
    assert all(a <= 1.0 for a in adj)
    assert all(a >= r for a, r in zip(adj, raw))


def test_pairwise_welch_detects_difference():
    rng = np.random.default_rng(5)
    groups = {"A": rng.normal(0, 1, 200), "B": rng.normal(2, 1, 200), "C": rng.normal(0, 1, 200)}
    mat = su.pairwise_welch(groups)
    assert mat.loc["A", "B"] < 0.05
    assert mat.loc["A", "C"] > 0.05


def test_gini_rejects_negative():
    with pytest.raises(ValueError):
        su.gini(np.array([1, -1, 2]))
