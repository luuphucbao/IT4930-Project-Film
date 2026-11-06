"""Kiểm tra phương án huấn luyện hồi cứu bằng dữ liệu giả."""

import importlib

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, f1_score


experiments = importlib.import_module("src.04_box_office_prediction.experiments")


def make_study_data():
    rng = np.random.default_rng(12)
    years = np.repeat(np.arange(1987, 2010), 8)
    index = pd.RangeIndex(len(years))
    budget = rng.uniform(11, 16, len(years))
    X = pd.DataFrame({
        "budget_log1p": budget,
        "runtime_minutes": rng.uniform(80, 150, len(years)),
        "competition_density_snapshot": rng.uniform(0, 10, len(years)),
        "cast_count": rng.integers(0, 30, len(years)),
        "director_count": rng.integers(1, 4, len(years)),
        "lead_cast_count": rng.integers(0, 5, len(years)),
    }, index=index)
    y_reg = pd.Series(budget + rng.normal(1.3, 0.9, len(years)), index=index)
    y_class = pd.Series((y_reg >= np.log1p(3.5 * np.expm1(budget))).astype(int), index=index)
    metadata = pd.DataFrame({"year": years, "movie_key": index}, index=index)
    train, valid = years <= 2001, years >= 2002
    return (X.loc[train], y_reg.loc[train], y_class.loc[train], metadata.loc[train],
            X.loc[valid], y_reg.loc[valid], y_class.loc[valid], metadata.loc[valid], set())


def test_training_plan_returns_fitted_models_and_reproducible_validation(monkeypatch):
    data = make_study_data()
    monkeypatch.setattr(experiments, "load_retrospective_study_data", lambda: data)
    result = experiments.run_retrospective_training_plan()
    X_valid, y_class_valid = data[4], data[6]
    model = result["roi_model"]
    if result["roi_method"] == "logistic":
        scores = model.predict_proba(X_valid)[:, 1]
    else:
        budget = X_valid["budget_log1p"].fillna(result["roi_budget_log_median"])
        scores = model.predict(X_valid) - np.log1p(3.5 * np.expm1(budget))
    metrics = result["roi_validation"].iloc[0]
    assert metrics["average_precision"] == pytest.approx(average_precision_score(y_class_valid, scores))
    assert metrics["f1"] == pytest.approx(f1_score(y_class_valid, scores >= result["roi_threshold"]))
    assert "logistic_bo_canh_tranh_va_so_luong_credits" in set(result["roi_folds"]["phuong_an"])
    assert len(result["revenue_model"].predict(X_valid)) == len(X_valid)
    assert result["roi_feature_columns"] == list(model.named_steps["select"].transformers[0][2])


def test_training_plan_rejects_overlapping_chronology(monkeypatch):
    data = list(make_study_data())
    data[7] = data[7].copy()
    data[7].loc[data[7].index[0], "year"] = 2001
    monkeypatch.setattr(experiments, "load_retrospective_study_data", lambda: tuple(data))
    with pytest.raises(ValueError, match="Thu tu thoi gian"):
        experiments.run_retrospective_training_plan()
