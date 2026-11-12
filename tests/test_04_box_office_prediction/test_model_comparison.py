"""So sánh bundle trên cùng validation tổng hợp, không chạm dữ liệu test."""

import importlib
import json

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.metrics import (auc, average_precision_score, balanced_accuracy_score, f1_score,
                             precision_recall_curve, precision_score, r2_score, recall_score,
                             roc_auc_score)


comparison = importlib.import_module("src.04_box_office_prediction.model_comparison")
data_checks = importlib.import_module("src.04_box_office_prediction.data_checks")


@pytest.fixture
def validation():
    index = pd.Index([10, 11, 12])
    features = pd.DataFrame({"budget_log1p": [2.0, 3.0, 4.0]}, index=index)
    target = pd.Series(np.log1p([100.0, 120.0, 140.0]), index=index)
    labels = pd.Series([0, 1, 1], index=index)
    metadata = pd.DataFrame({"movie_key": [1, 2, 3], "year": [2020, 2021, 2022],
                             "split": ["validation"] * 3}, index=index)
    return features, target, labels, metadata


def make_bundle(path, *, prediction_usd, threshold, train_end_year=2019):
    X = pd.DataFrame({"budget_log1p": [2.0, 3.0]})
    revenue = DummyRegressor(strategy="constant", constant=np.log1p(prediction_usd)).fit(X, [1, 2])
    roi = DummyClassifier(strategy="prior").fit(X, [0, 1])
    bundle = {
        "bundle_format_version": 1,
        "mode": "retrospective",
        "revenue": {"pipeline": revenue, "feature_columns": ["budget_log1p"],
                    "target": "log1p(revenue)"},
        "roi": {"pipeline": roi, "feature_columns": ["budget_log1p"],
                "method": "logistic", "score_type": "xac_suat_logistic",
                "threshold": threshold, "budget_log_median": 2.5},
        "data": {"train_end_year": train_end_year},
    }
    joblib.dump(bundle, path)
    return bundle


def test_better_candidate_and_reverse_comparison(tmp_path, validation):
    baseline = tmp_path / "baseline.joblib"
    candidate = tmp_path / "candidate.joblib"
    make_bundle(baseline, prediction_usd=10, threshold=0.9)
    make_bundle(candidate, prediction_usd=100, threshold=0.5)
    result = comparison.compare_bundles(baseline, candidate, *validation)
    assert result["training_key_overlap_verification"] == {"baseline": "unavailable", "candidate": "unavailable"}
    assert result["movie_key_overlap_verified_for_both"] is False
    assert "khong the xac minh" in result["warning"]
    assert result["candidate_not_worse_on_this_validation"] is True
    assert result["candidate_strictly_better_on_this_validation"] is True
    assert all(result["candidate_not_worse_by_metric"].values())
    assert result["metrics"]["candidate"]["mae_usd"] == pytest.approx(20.0)
    assert result["metrics"]["candidate"]["f1"] == pytest.approx(0.8)
    assert result["metrics"]["candidate"]["average_precision"] == pytest.approx(2 / 3)
    actual = np.array([100.0, 120.0, 140.0])
    actual_log = np.log1p(actual)
    errors = np.abs(100.0 - actual)
    percentages = errors / actual * 100
    labels = np.array([0, 1, 1])
    scores = np.array([0.5, 0.5, 0.5])
    predicted = scores >= 0.5
    curve_precision, curve_recall, _ = precision_recall_curve(labels, scores)
    expected = {
        "mae_usd": errors.mean(),
        "median_absolute_error_usd": np.median(errors),
        "rmse_log": np.sqrt(np.mean((np.log1p(100.0) - actual_log) ** 2)),
        "r2_log": r2_score(actual_log, np.repeat(np.log1p(100.0), len(actual))),
        "mean_absolute_percentage_error": percentages.mean(),
        "median_absolute_percentage_error": np.median(percentages),
        "within_50_percent_fraction": 1.0,
        "f1": f1_score(labels, predicted), "precision": precision_score(labels, predicted),
        "recall": recall_score(labels, predicted),
        "balanced_accuracy": balanced_accuracy_score(labels, predicted),
        "average_precision": average_precision_score(labels, scores),
        "pr_auc_trapezoidal": auc(curve_recall, curve_precision),
        "roc_auc": roc_auc_score(labels, scores),
    }
    assert result["metrics"]["candidate"] == pytest.approx(expected)
    json.dumps(result, allow_nan=False)
    reverse = comparison.compare_bundles(candidate, baseline, *validation)
    assert reverse["candidate_not_worse_on_this_validation"] is False
    assert reverse["candidate_strictly_better_on_this_validation"] is False
    assert reverse["candidate_not_worse_by_metric"]["mae_usd"] is False
    assert reverse["candidate_not_worse_by_metric"]["f1"] is False
    same = comparison.compare_bundles(baseline, baseline, *validation)
    assert same["candidate_not_worse_on_this_validation"] is True
    assert same["candidate_strictly_better_on_this_validation"] is False


@pytest.mark.parametrize("overlapping_bundle", ["baseline", "candidate"])
def test_rejects_validation_movie_seen_by_either_model(tmp_path, validation, overlapping_bundle):
    baseline, candidate = tmp_path / "a.joblib", tmp_path / "b.joblib"
    for name, path in (("baseline", baseline), ("candidate", candidate)):
        bundle = make_bundle(path, prediction_usd=100, threshold=0.5)
        bundle["data"]["training_movie_keys"] = data_checks.training_key_evidence(
            [1, 8] if name == overlapping_bundle else [8, 9]
        )
        joblib.dump(bundle, path)
    with pytest.raises(ValueError, match=f"Bundle {overlapping_bundle}:.*trung"):
        comparison.compare_bundles(baseline, candidate, *validation)


def test_training_key_evidence_detects_missing_and_ambiguous_keys(tmp_path, validation):
    baseline, candidate = tmp_path / "a.joblib", tmp_path / "b.joblib"
    for path in (baseline, candidate):
        bundle = make_bundle(path, prediction_usd=100, threshold=0.5)
        bundle["data"]["training_movie_keys"] = data_checks.training_key_evidence([8, 9])
        joblib.dump(bundle, path)
    result = comparison.compare_bundles(baseline, candidate, *validation)
    assert result["movie_key_overlap_verified_for_both"] is True
    features, target, labels, metadata = validation
    with pytest.raises(ValueError, match="Can movie_key"):
        comparison.compare_bundles(baseline, candidate, features, target, labels,
                                   metadata.drop(columns="movie_key"))
    for bad in ([1, 1], [1.0], ["1"], [None], [True]):
        with pytest.raises(ValueError):
            data_checks.training_key_evidence(bad)


@pytest.mark.parametrize("metric", comparison.LOWER_IS_BETTER + comparison.HIGHER_IS_BETTER)
def test_each_metric_must_be_not_worse(metric):
    keys = comparison.LOWER_IS_BETTER + comparison.HIGHER_IS_BETTER
    baseline = dict.fromkeys(keys, 1.0)
    candidate = baseline.copy()
    candidate[metric] += 1.0 if metric in comparison.LOWER_IS_BETTER else -1.0
    checks, not_worse, strictly_better = comparison._compare_metrics(baseline, candidate)
    assert checks[metric] is False
    assert all(value is True for key, value in checks.items() if key != metric)
    assert not_worse is False and strictly_better is False


def test_constant_target_r2_is_null_and_comparison_inconclusive(tmp_path, validation):
    baseline, candidate = tmp_path / "a.joblib", tmp_path / "b.joblib"
    make_bundle(baseline, prediction_usd=10, threshold=0.9)
    make_bundle(candidate, prediction_usd=100, threshold=0.5)
    features, target, labels, metadata = validation
    target[:] = np.log1p(100.0)
    result = comparison.compare_bundles(baseline, candidate, features, target, labels, metadata)
    assert result["metrics"]["baseline"]["r2_log"] is None
    assert result["metrics"]["candidate"]["r2_log"] is None
    assert result["candidate_not_worse_by_metric"]["r2_log"] is None
    assert result["candidate_not_worse_on_this_validation"] is False
    assert result["candidate_strictly_better_on_this_validation"] is False
    json.dumps(result, allow_nan=False)


def test_rejects_temporal_overlap_or_missing_bundle_metadata(tmp_path, validation):
    baseline, candidate = tmp_path / "a.joblib", tmp_path / "b.joblib"
    make_bundle(baseline, prediction_usd=10, threshold=0.5)
    bundle = make_bundle(candidate, prediction_usd=10, threshold=0.5, train_end_year=2020)
    with pytest.raises(ValueError, match="moc train"):
        comparison.compare_bundles(baseline, candidate, *validation)
    del bundle["data"]["train_end_year"]
    joblib.dump(bundle, candidate)
    with pytest.raises(ValueError, match="moc train"):
        comparison.compare_bundles(baseline, candidate, *validation)


def test_rejects_invalid_schema_index_and_test_split(tmp_path, validation):
    baseline, candidate = tmp_path / "a.joblib", tmp_path / "b.joblib"
    make_bundle(baseline, prediction_usd=10, threshold=0.5)
    make_bundle(candidate, prediction_usd=10, threshold=0.5)
    features, target, labels, metadata = validation
    with pytest.raises(ValueError, match="thieu cot"):
        comparison.compare_bundles(baseline, candidate, features.drop(columns="budget_log1p"),
                                   target, labels, metadata)
    with pytest.raises(ValueError, match="Chi muc"):
        comparison.compare_bundles(baseline, candidate, features, target.iloc[::-1], labels, metadata)
    metadata = metadata.copy()
    metadata.iloc[0, metadata.columns.get_loc("split")] = "test"
    with pytest.raises(ValueError, match="khong dung test"):
        comparison.compare_bundles(baseline, candidate, features, target, labels, metadata)


def test_rejects_missing_labels_invalid_year_and_infinite_prediction_inputs(tmp_path, validation):
    baseline, candidate = tmp_path / "a.joblib", tmp_path / "b.joblib"
    make_bundle(baseline, prediction_usd=10, threshold=0.5)
    make_bundle(candidate, prediction_usd=10, threshold=0.5)
    features, target, labels, metadata = validation
    with pytest.raises(ValueError, match="hai lop"):
        comparison.compare_bundles(baseline, candidate, features, target, labels * 0, metadata)
    metadata = metadata.copy()
    metadata["year"] = metadata["year"].astype(float)
    metadata.iloc[0, metadata.columns.get_loc("year")] = 2020.5
    with pytest.raises(ValueError, match="so nguyen"):
        comparison.compare_bundles(baseline, candidate, features, target, labels, metadata)
    features = features.copy()
    features.iloc[0, 0] = np.inf
    with pytest.raises(ValueError, match="vo cuc"):
        comparison.compare_bundles(baseline, candidate, features, target, labels, validation[3])
