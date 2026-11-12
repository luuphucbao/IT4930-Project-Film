"""Kiểm tra lựa chọn cấu hình ROI chỉ dựa trên train."""

import importlib

import numpy as np
import pandas as pd
import pytest


experiments = importlib.import_module("src.04_box_office_prediction.experiments")


def study_data():
    rng = np.random.default_rng(72)
    years = np.repeat(np.arange(1987, 2005), 8)
    index = pd.RangeIndex(len(years))
    frame = pd.DataFrame(
        rng.normal(size=(len(years), len(experiments.ROI_BENCHMARK_FEATURES))),
        columns=experiments.ROI_BENCHMARK_FEATURES, index=index,
    )
    labels = pd.Series(np.tile([0, 1, 1, 0, 0, 1, 0, 1], len(years) // 8), index=index)
    metadata = pd.DataFrame({"year": years, "movie_key": index}, index=index)
    train = years <= 2001
    return (frame.loc[train], labels.loc[train], metadata.loc[train],
            frame.loc[~train], labels.loc[~train], metadata.loc[~train])


def test_roi_benchmark_selects_without_using_validation_labels():
    X, y, meta, Xv, yv, metav = study_data()
    folds, ranking, results = experiments.benchmark_logistic_roi(X, y, meta, Xv, yv, metav)
    reversed_labels = 1 - yv
    _, other_ranking, other_results = experiments.benchmark_logistic_roi(
        X, y, meta, Xv, reversed_labels, metav,
    )
    pd.testing.assert_frame_equal(ranking, other_ranking)
    assert results.iloc[0]["threshold"] == pytest.approx(other_results.iloc[0]["threshold"])
    assert len(folds) == 18
    assert len(ranking) == 6
    baseline = results.iloc[1]
    assert baseline["model"] == "always_positive"
    assert baseline["average_precision"] == pytest.approx(yv.mean())
    assert baseline["tn"] == 0 and baseline["fn"] == 0
    assert baseline["tp"] == yv.sum()


def test_roi_benchmark_rejects_alignment_and_time_overlap():
    X, y, meta, Xv, yv, metav = study_data()
    with pytest.raises(ValueError, match="Chi muc"):
        experiments.benchmark_logistic_roi(X, y.iloc[::-1], meta, Xv, yv, metav)
    metav = metav.copy()
    metav.loc[metav.index[0], "year"] = 2001
    with pytest.raises(ValueError, match="Validation"):
        experiments.benchmark_logistic_roi(X, y, meta, Xv, yv, metav)


def test_roi_benchmark_breaks_equal_scores_toward_lower_threshold(monkeypatch):
    X, y, meta, Xv, yv, metav = study_data()
    X = X.copy()
    Xv = Xv.copy()
    X["budget_log1p"] = np.tile([0.1, 0.4, 0.7, 0.9], len(X) // 4)
    Xv["budget_log1p"] = np.tile([0.1, 0.4, 0.7, 0.9], len(Xv) // 4)
    y = pd.Series(np.tile([1, 0, 0, 1], len(y) // 4), index=y.index)
    yv = pd.Series(np.tile([1, 0, 0, 1], len(yv) // 4), index=yv.index)

    class FixedScore:
        def set_params(self, **kwargs):
            return self

        def fit(self, X, y):
            return self

        def predict_proba(self, X):
            scores = X["budget_log1p"].to_numpy()
            return np.column_stack([1 - scores, scores])

    monkeypatch.setattr(experiments, "build_feature_study_pipeline", lambda *a, **k: FixedScore())
    _, ranking, result = experiments.benchmark_logistic_roi(X, y, meta, Xv, yv, metav)
    assert ranking.iloc[0]["C"] == 1.0
    assert ranking.iloc[0]["class_weight"] == "none"
    assert result.iloc[0]["threshold"] == pytest.approx(0.1)
