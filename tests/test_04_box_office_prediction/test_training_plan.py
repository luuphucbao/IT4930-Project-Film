"""Kiểm tra phương án huấn luyện hồi cứu bằng dữ liệu giả."""

import importlib

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, f1_score
from sklearn.dummy import DummyRegressor


experiments = importlib.import_module("src.04_box_office_prediction.experiments")


def test_roi_validation_table_and_baselines():
    selection = importlib.import_module("src.04_box_office_prediction.classification_selection")
    features = pd.DataFrame({"x": [1, 2, 3, 4]}, index=[4, 5, 6, 7])
    labels = pd.Series([0, 0, 1, 1], index=features.index)
    metadata = pd.DataFrame({"movie_key": [1, 2, 3, 4], "title": list("abcd"),
                             "year": [2002] * 4}, index=features.index)

    class Predictor:
        def predict(self, frame):
            return pd.DataFrame({"roi_score": [0.1, 0.8, 0.2, 0.9],
                                 "roi_score_type": "probability", "roi_threshold": 0.5,
                                 "roi_high": [False, True, False, True],
                                 "missing_feature_count": 0, "budget_imputed": False},
                                index=frame.index)

    table = selection.roi_validation_table(Predictor(), features, labels, metadata)
    assert table.outcome.tolist() == ["TN", "FP", "FN", "TP"]
    result = selection.summarize_roi_validation(table)
    assert result["model"]["confusion"] == {"tn": 1, "fp": 1, "fn": 1, "tp": 1}
    assert result["model"]["f1"] == pytest.approx(0.5)
    assert result["model"]["average_precision"] == pytest.approx(5 / 6)
    assert result["model"]["roc_auc"] == pytest.approx(0.75)
    assert result["baseline_always_high"]["f1"] == pytest.approx(2 / 3)
    assert result["baseline_always_high"]["average_precision"] == pytest.approx(0.5)
    assert result["baseline_always_high"]["roc_auc"] == pytest.approx(0.5)
    with pytest.raises(ValueError, match="khong khop"):
        selection.roi_validation_table(Predictor(), features, labels.iloc[::-1], metadata)


@pytest.mark.parametrize("label", [0, 1])
def test_roi_report_writes_null_auc_when_validation_has_one_class(tmp_path, monkeypatch, label):
    import hashlib
    import json

    config = importlib.import_module("src.04_box_office_prediction.config")
    predictor_module = importlib.import_module("src.04_box_office_prediction.predictor")
    selection = importlib.import_module("src.04_box_office_prediction.classification_selection")
    p03_path = tmp_path / "p03.parquet"
    p03_path.write_bytes(b"p03 fixture")
    p02_run = tmp_path / "p02"
    p02_path = p02_run / "features" / "p04_candidate_features.parquet"
    p02_path.parent.mkdir(parents=True)
    p02_path.write_bytes(b"p02 fixture")
    monkeypatch.setattr(config, "P03_PATH", p03_path)
    monkeypatch.setattr(config, "P02_RUN", p02_run)
    features = pd.DataFrame({"x": [1, 2]}, index=[4, 5])
    labels = pd.Series([label, label], index=features.index)
    metadata = pd.DataFrame({"movie_key": [1, 2], "title": ["a", "b"],
                             "year": [2002, 2002]}, index=features.index)

    class FakePredictor:
        roi_method = "logistic"
        roi_score_type = "probability"
        roi_threshold = 0.5
        bundle = {"data": {
            "train_end_year": config.TRAIN_END_YEAR,
            "validation_end_year": config.VALIDATION_END_YEAR,
            "p03_analysis": {"sha256": hashlib.sha256(p03_path.read_bytes()).hexdigest()},
            "p02_candidate_features": {"sha256": hashlib.sha256(p02_path.read_bytes()).hexdigest()},
        }}

        def __init__(self, path):
            pass

        def predict(self, frame):
            return pd.DataFrame({"roi_score": [0.1, 0.9], "roi_score_type": "probability",
                                 "roi_threshold": 0.5, "roi_high": [False, True],
                                 "missing_feature_count": 0, "budget_imputed": False},
                                index=frame.index)

    monkeypatch.setattr(predictor_module, "BoxOfficePredictor", FakePredictor)
    monkeypatch.setattr(experiments, "load_retrospective_study_data",
                        lambda: (None, None, None, None, features, None, labels, metadata, None))
    output = tmp_path / "report"
    _, summary = selection.write_roi_validation_report(output, "trusted.joblib")
    saved = json.loads((output / "validation_summary.json").read_text(encoding="utf-8"))
    assert saved == summary
    assert (output / "validation_roi.png").exists()
    for metrics in (saved["results"]["model"], saved["results"]["baseline_always_high"]):
        assert metrics["roc_auc"] is None
        assert metrics["balanced_accuracy"] is None
        assert metrics["average_precision"] == (1.0 if label else None)


def test_roi_report_refuses_existing_directory(tmp_path):
    selection = importlib.import_module("src.04_box_office_prediction.classification_selection")
    with pytest.raises(FileExistsError):
        selection.write_roi_validation_report(tmp_path, tmp_path / "missing.joblib")


def test_roi_report_rejects_changed_data_before_creating_output(tmp_path, monkeypatch):
    config = importlib.import_module("src.04_box_office_prediction.config")
    predictor_module = importlib.import_module("src.04_box_office_prediction.predictor")
    selection = importlib.import_module("src.04_box_office_prediction.classification_selection")
    p03 = tmp_path / "analysis.parquet"
    p03.write_bytes(b"changed data")
    monkeypatch.setattr(config, "P03_PATH", p03)

    class FakePredictor:
        def __init__(self, _path):
            self.bundle = {"data": {"train_end_year": config.TRAIN_END_YEAR,
                                    "validation_end_year": config.VALIDATION_END_YEAR,
                                    "p03_analysis": {"sha256": "original digest"}}}

    monkeypatch.setattr(predictor_module, "BoxOfficePredictor", FakePredictor)
    output = tmp_path / "report"
    with pytest.raises(ValueError, match="khac ban huan luyen"):
        selection.write_roi_validation_report(output, "ignored.joblib")
    assert not output.exists()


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


def test_paired_revenue_study_uses_same_out_of_fold_films():
    from scipy.stats import ttest_rel
    from sklearn.linear_model import Ridge

    X, y, _, metadata, *_ = make_study_data()
    models = {"lightgbm": Ridge(alpha=1.0), "random_forest": DummyRegressor(),
              "ridge": Ridge(alpha=5.0)}
    predictions, folds, comparisons = experiments.paired_revenue_train_study(X, y, metadata, models)
    assert predictions.index.is_unique
    assert predictions.index.equals(X.index[metadata.year.between(1991, 2001)])
    assert folds["n"].tolist() == [32, 32, 24]
    assert predictions.loc[predictions.period.eq("1991-1994"), "year"].between(1991, 1994).all()
    for reference in ("random_forest", "ridge"):
        row = comparisons.set_index("comparison").loc[f"lightgbm_minus_{reference}"]
        errors = predictions["absolute_error_lightgbm"]
        reference_errors = predictions[f"absolute_error_{reference}"]
        expected = ttest_rel(errors, reference_errors)
        assert row["mean_delta_mae_log"] == pytest.approx((errors - reference_errors).mean())
        assert row["p_value_two_sided"] == pytest.approx(expected.pvalue)
    with pytest.raises(ValueError, match="chong lan"):
        experiments.paired_revenue_train_study(X, y, metadata, models,
                                              periods=((1990, 1991, 1994), (1994, 1994, 1998)))
    identical = {name: DummyRegressor() for name in ("lightgbm", "random_forest", "ridge")}
    _, _, degenerate = experiments.paired_revenue_train_study(X, y, metadata, identical)
    assert degenerate["p_value_two_sided"].isna().all()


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


def test_revenue_benchmark_selects_on_folds_not_validation():
    X, y, _, metadata, X_valid, y_valid, _, valid_metadata, _ = make_study_data()
    # One model is perfect on train folds, the other on validation.
    y = pd.Series(np.log1p(1_000.0), index=y.index)
    y_valid = pd.Series(np.log1p(100_000.0), index=y_valid.index)
    models = {
        "train_best": DummyRegressor(strategy="constant", constant=np.log1p(1_000.0)),
        "validation_best": DummyRegressor(strategy="constant", constant=np.log1p(100_000.0)),
    }
    folds, ranking, validation = experiments.compare_revenue_benchmark(
        X, y, metadata, X_valid, y_valid, valid_metadata, models
    )
    assert len(folds) == 6
    assert ranking.iloc[0]["model"] == "train_best"
    assert validation["model"] == "train_best"
    assert validation["mae_usd"] == pytest.approx(99_000.0)


def test_revenue_benchmark_rejects_validation_overlap():
    X, y, _, metadata, X_valid, y_valid, _, valid_metadata, _ = make_study_data()
    valid_metadata = valid_metadata.copy()
    valid_metadata.iloc[0, valid_metadata.columns.get_loc("year")] = 2001
    with pytest.raises(ValueError, match="Thu tu thoi gian"):
        experiments.compare_revenue_benchmark(
            X, y, metadata, X_valid, y_valid, valid_metadata,
            {"ridge": DummyRegressor()},
        )


def test_revenue_workflow_runs_in_order_and_refuses_existing_dir(monkeypatch, tmp_path):
    error_analysis = importlib.import_module("src.04_box_office_prediction.error_analysis")
    selection = importlib.import_module("src.04_box_office_prediction.classification_selection")
    output = tmp_path / "revenue"
    calls = []

    def save(path):
        calls.append(("save", path))
        path.write_bytes(b"bundle")

    def report(path, bundle):
        assert bundle.read_bytes() == b"bundle"
        calls.append(("report", path, bundle))
        path.mkdir()

    def roi_report(path, bundle):
        assert bundle.read_bytes() == b"bundle"
        calls.append(("roi_report", path, bundle))
        path.mkdir()

    monkeypatch.setattr(experiments, "save_retrospective_training_plan", save)
    monkeypatch.setattr(error_analysis, "write_revenue_validation_report", report)
    monkeypatch.setattr(selection, "write_roi_validation_report", roi_report)
    assert experiments.run_revenue_workflow(output) == output
    assert calls == [
        ("save", output / "training_plan.joblib"),
        ("report", output / "validation", output / "training_plan.joblib"),
        ("roi_report", output / "roi_validation", output / "training_plan.joblib"),
    ]
    with pytest.raises(FileExistsError, match="khong ghi de"):
        experiments.run_revenue_workflow(output)
    assert len(calls) == 3


def test_revenue_workflow_keeps_partial_results_on_failure(monkeypatch, tmp_path):
    error_analysis = importlib.import_module("src.04_box_office_prediction.error_analysis")
    output = tmp_path / "partial"

    def save(path):
        path.write_bytes(b"bundle")

    def fail_report(*args):
        raise ValueError("report failure")

    monkeypatch.setattr(experiments, "save_retrospective_training_plan", save)
    monkeypatch.setattr(error_analysis, "write_revenue_validation_report", fail_report)
    with pytest.raises(RuntimeError, match="Ket qua da tao duoc giu") as exc:
        experiments.run_revenue_workflow(output)
    assert isinstance(exc.value.__cause__, ValueError)
    assert (output / "training_plan.joblib").read_bytes() == b"bundle"


@pytest.mark.parametrize("method", ["logistic", "huber"])
def test_saved_bundle_roundtrip_and_no_overwrite(monkeypatch, tmp_path, method):
    config = importlib.import_module("src.04_box_office_prediction.config")
    data = make_study_data()
    monkeypatch.setattr(experiments, "load_retrospective_study_data", lambda: data)
    result = experiments.run_retrospective_training_plan()
    # Exercise both valid model families even when this synthetic data selects one.
    columns = result["roi_feature_columns"]
    roi_model = experiments.build_feature_study_pipeline(
        columns, task="phan_loai" if method == "logistic" else "hoi_quy",
        kind=method, strength=1.0 if method == "logistic" else None,
    )
    roi_model.fit(data[0], data[2] if method == "logistic" else data[1])
    result["roi_model"] = roi_model
    result["roi_method"] = method
    result["roi_score_type"] = ("xac_suat_logistic" if method == "logistic"
                                else "diem_hoi_quy_khong_phai_xac_suat")
    monkeypatch.setattr(experiments, "run_retrospective_training_plan", lambda: result)
    p03 = tmp_path / "p03.parquet"
    p03.write_bytes(b"fake p03")
    p02 = tmp_path / "p02"
    (p02 / "features").mkdir(parents=True)
    (p02 / "features" / "p04_candidate_features.parquet").write_bytes(b"fake p02")
    monkeypatch.setattr(config, "P03_PATH", p03)
    monkeypatch.setattr(config, "P02_RUN", p02)

    destination = tmp_path / "bundle.joblib"
    experiments.save_retrospective_training_plan(destination)
    bundle = joblib.load(destination)
    assert bundle["roi"]["method"] == method
    assert bundle["roi"]["threshold"] == result["roi_threshold"]
    assert bundle["roi"]["budget_log_median"] == result["roi_budget_log_median"]
    assert bundle["roi"]["feature_columns"] == columns
    assert bundle["data"]["counts"] == {"train": len(data[0]), "validation": len(data[4])}
    assert len(bundle["data"]["p03_analysis"]["sha256"]) == 64
    assert bundle["data"]["test_used_for_training_or_this_evaluation"] is False
    sample = data[4].iloc[:3].copy()
    sample.iloc[0, 0] = np.nan
    np.testing.assert_allclose(
        bundle["revenue"]["pipeline"].predict(sample), result["revenue_model"].predict(sample)
    )
    prediction = "predict_proba" if method == "logistic" else "predict"
    np.testing.assert_allclose(
        getattr(bundle["roi"]["pipeline"], prediction)(sample),
        getattr(result["roi_model"], prediction)(sample),
    )
    before = destination.read_bytes()
    with pytest.raises(FileExistsError, match="khong ghi de"):
        experiments.save_retrospective_training_plan(destination)
    assert destination.read_bytes() == before
