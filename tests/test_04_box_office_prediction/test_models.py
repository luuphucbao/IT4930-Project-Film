"""Nghiệm thu bundle v2 bằng dữ liệu tổng hợp; không dùng test thật của dự án."""

import importlib
import io
import json
import os
import subprocess
import sys
import zipfile

import joblib
import numpy as np
import pandas as pd
import pytest

models = importlib.import_module("src.04_box_office_prediction.models")
preprocessing = importlib.import_module("src.04_box_office_prediction.preprocessing")
predictor_module = importlib.import_module("src.04_box_office_prediction.predictor")
delivery = importlib.import_module("src.04_box_office_prediction.delivery")


@pytest.fixture
def bundle_v2(tmp_path):
    rng = np.random.default_rng(713)
    n = 96
    raw = pd.DataFrame({
        "movie_key": np.arange(n), "year": np.repeat(np.arange(1980, 2004), 4),
        "budget_usd": rng.uniform(1e6, 20e6, n), "runtime_minutes": rng.uniform(80, 150, n),
        "release_month": rng.integers(1, 13, n), "genre": ["Action", "Drama"] * (n // 2),
        "director": ["A", "B", "C", "D"] * (n // 4), "star": "Actor A",
    })
    y = pd.Series(np.log1p(raw.budget_usd * rng.uniform(0.2, 7, n)), index=raw.index)
    builder = preprocessing.PreReleaseFeatureBuilder(annual_cpi={year: 100.0 for year in range(1980, 2025)}).fit(raw, y)
    features = builder.transform(raw)
    imputer = preprocessing.create_imputer(keep_empty=True).fit(features)
    X = models._numeric(imputer, features)
    tree = models._estimator("lightgbm", {"n_estimators": 12, "min_child_samples": 5}).fit(X, y)
    roi_models = {}
    for task, cutoff in models.ROI_TASKS.items():
        labels = (y >= np.log1p((1 + cutoff) * raw.budget_usd)).astype(int)
        model = models._estimator("lightgbm", {"n_estimators": 12, "min_child_samples": 5}, classification=True).fit(X, labels)
        # Bộ fixture nhỏ dùng xác suất tổng hợp để tạo calibrator; không dùng
        # fixture này để báo cáo chất lượng hay thay kiểm tra OOF thật.
        calibrator = models.fit_platt(np.linspace(0.1, 0.9, n), labels)
        roi_models[task] = {"model": model, "calibrator": calibrator, "threshold": 0.4,
                            "family": "lightgbm", "roi_cutoff": cutoff}
    interval = {"lower_model": models._estimator("lightgbm", {"objective": "quantile", "alpha": 0.1, "n_estimators": 12}).fit(X, y),
                "upper_model": models._estimator("lightgbm", {"objective": "quantile", "alpha": 0.9, "n_estimators": 12}).fit(X, y),
                "correction_log": 0.15}
    bundle = {"bundle_format_version": 2, "mode": "retrospective", "model_version": "fixture-v2",
              "feature_builder": builder, "preprocessor": imputer, "feature_columns": list(features),
              "transformed_feature_names": list(X), "explanation_background": X.iloc[:5].copy(),
              "revenue": {"model": tree, "target": "log1p(revenue)", "smearing_factor": 1.1, "family": "lightgbm"},
              "roi_models": roi_models, "intervals": interval, "budget_log_median": float(features.budget_log1p.median()),
              "data": {"train_end_year": 2003, "counts": {"train": n}}, "versions": {}}
    path = tmp_path / "v2.joblib"
    joblib.dump(bundle, path)
    return path, raw, features, y, bundle


def test_v2_raw_numeric_serialization_and_roi_contract(bundle_v2):
    path, raw, features, _, bundle = bundle_v2
    p = predictor_module.BoxOfficePredictor(path)
    sample = raw.iloc[:6].drop(columns="movie_key")
    output = p.predict_raw(sample)
    numeric = p.predict(features.iloc[:6])
    pd.testing.assert_frame_equal(output, numeric)
    assert output.index.equals(sample.index)
    assert (output.prob_breakeven >= output.prob_high_roi).all()
    assert (output.prob_high_roi >= output.prob_blockbuster).all()
    assert output.prob_blockbuster.between(0, 1).all()
    assert (output.revenue_usd_p10 <= output.revenue_usd_p90).all()
    np.testing.assert_allclose(output.expected_roi_pct, (output.revenue_usd / sample.budget_usd - 1) * 100)
    np.testing.assert_array_equal(output.is_blockbuster_pred, output.prob_blockbuster >= bundle["roi_models"]["blockbuster"]["threshold"])
    result = p.predict_one_raw(sample.iloc[0].to_dict())
    json.dumps(result, allow_nan=False)
    assert result["roi_definition"].endswith(">= 1.0")
    assert result["prediction"]["model_version"] == "fixture-v2"


@pytest.mark.parametrize("task", ["revenue", "roi", "breakeven", "blockbuster"])
def test_v2_real_treeshap_additivity(bundle_v2, task):
    import shap
    path, _, features, _, bundle = bundle_v2
    p = predictor_module.BoxOfficePredictor(path)
    tree, X, names = p.get_tree_explainer_bundle(task, features.iloc[:3])
    assert names == list(X) == bundle["transformed_feature_names"]
    target = bundle["revenue"]["model"] if task == "revenue" else bundle["roi_models"]["high_roi" if task == "roi" else task]["model"]
    # joblib nạp object mới; kiểm tra dự đoán giống cây thật đã lưu.
    np.testing.assert_allclose(tree.predict(X, raw_score=True), target.predict(X, raw_score=True))
    explanation = shap.TreeExplainer(tree)(X)
    np.testing.assert_allclose(explanation.values.sum(axis=1) + explanation.base_values,
                               tree.predict(X, raw_score=True), atol=1e-6)


def test_studio_refinement_preserves_other_tasks_and_legacy_inputs(bundle_v2, tmp_path):
    from copy import deepcopy

    path, raw, features, y, bundle = bundle_v2
    reference = predictor_module.BoxOfficePredictor(path)
    baseline = reference.predict(features)
    enriched = deepcopy(bundle)
    context = "studio_history_available"
    enriched["base_feature_columns"] = list(features)
    enriched["feature_columns"] = list(features) + [context]
    frame = features.assign(**{context: 1.})
    base = reference._transform_v2(features)
    extra = frame[[context]]
    matrix = pd.concat([base, extra, extra.isna().astype(float).add_prefix("studio_missing_")], axis=1)
    refined_models = {}
    calibration = {}
    for task, cutoff in models.ROI_TASKS.items():
        labels = y.ge(np.log1p((1+cutoff)*raw.budget_usd)).astype(int)
        refined_models[task] = models._estimator("lightgbm", {"n_estimators": 20, "num_leaves": 5}, classification=True).fit(matrix, labels)
        calibration[task] = {"calibrator": deepcopy(bundle["roi_models"][task]["calibrator"]), "threshold": .6}
    enriched["blockbuster_refinement"] = {
        "models": refined_models, "calibration": calibration, "weights": [.8, .2, .5],
        "context_columns": [context], "medians": pd.Series({context: 0.}),
        "explanation_background": matrix.iloc[:3],
    }
    enriched["roi_models"]["blockbuster"].update(
        threshold=.6, threshold_rule={"kind": "studio_refinement", "context_columns": [context], "fallback_threshold": .4})
    candidate_path = tmp_path / "studio.joblib"
    joblib.dump(enriched, candidate_path)
    candidate = predictor_module.BoxOfficePredictor(candidate_path)
    output = candidate.predict(frame)
    protected = ["revenue_usd", "revenue_usd_p10", "revenue_usd_p90", "prob_breakeven", "prob_high_roi", "is_high_roi"]
    pd.testing.assert_frame_equal(baseline[protected], output[protected])
    assert (output.prob_blockbuster <= output.prob_high_roi).all()
    np.testing.assert_array_equal(output.is_blockbuster_pred, output.prob_blockbuster >= .6)
    # Old numeric callers supply no context, so their probabilities and decisions keep the old rule.
    legacy = candidate.predict(features)
    pd.testing.assert_frame_equal(baseline[protected+["prob_blockbuster", "is_blockbuster_pred"]],
                                  legacy[protected+["prob_blockbuster", "is_blockbuster_pred"]])
    tree, transformed, names = candidate.get_tree_explainer_bundle("blockbuster", frame.iloc[:3])
    assert names == list(matrix) and transformed.shape[1] == len(matrix.columns)
    np.testing.assert_allclose(tree.predict_proba(transformed), refined_models["blockbuster"].predict_proba(matrix.iloc[:3]))
    fallback_tree, fallback_X, fallback_names = candidate.get_tree_explainer_bundle("blockbuster", features.iloc[:3])
    assert fallback_names == list(base)
    np.testing.assert_allclose(fallback_tree.predict_proba(fallback_X), bundle["roi_models"]["blockbuster"]["model"].predict_proba(base.iloc[:3]))


def test_forward_calibration_never_uses_query_fold_labels():
    labels = np.array([0, 1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 0])
    probability = np.linspace(0.1, 0.9, 12)
    folds = [{"start": 1991 + 4 * k, "end": 1994 + 4 * k, "ycheck": labels[4*k:4*k+4]} for k in range(3)]
    baseline = models._forward_calibration(probability, labels, folds)
    changed = labels.copy()
    changed[8:] = 1 - changed[8:]
    altered = models._forward_calibration(probability, changed, folds)
    assert baseline[-1]["threshold"] == altered[-1]["threshold"]
    assert all(row["calibration_max_year"] < row["start"] for row in baseline)


def test_ordered_probability_projection_pools_only_violations():
    values = np.array([[0.9, 0.6, 0.1], [0.1, 0.8, 0.9], [0.6, 0.2, 0.4]])
    result = models.ordered_probabilities(values)
    np.testing.assert_allclose(result[0], values[0])
    np.testing.assert_allclose(result[1], [0.6, 0.6, 0.6])
    np.testing.assert_allclose(result[2], [0.6, 0.3, 0.3])
    with pytest.raises(ValueError):
        models.ordered_probabilities([[1.1, 0.1, 0.0]])


def test_v2_delivery_runs_outside_repository_and_zero_config(bundle_v2, tmp_path, monkeypatch):
    path, raw, _, _, _ = bundle_v2
    archive = delivery.build_delivery(path, tmp_path / "release")
    extracted = tmp_path / "unpacked"
    with zipfile.ZipFile(archive) as z:
        z.extractall(extracted)
    movie = raw.drop(columns="movie_key").iloc[0].to_dict()
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    script = ("import sys,json; sys.path.insert(0,'.'); from predictor import BoxOfficePredictor; "
              f"p=BoxOfficePredictor('training_plan.joblib'); print(json.dumps(p.predict_one_raw({movie!r}),allow_nan=False))")
    result = subprocess.run([sys.executable, "-I", "-c", script], cwd=extracted,
                            env=env, capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == predictor_module.BoxOfficePredictor(path).predict_one_raw(movie)
    missing = tmp_path / "missing" / "training_plan.joblib"
    monkeypatch.setattr(predictor_module, "DEFAULT_BUNDLE", missing)
    monkeypatch.setattr(predictor_module, "DEFAULT_DELIVERY", archive)
    restored = predictor_module.BoxOfficePredictor()
    assert not missing.exists()  # nạp ZIP trực tiếp, không cần quyền ghi cache.
    assert restored.predict_one_raw(movie) == predictor_module.BoxOfficePredictor(path).predict_one_raw(movie)
    # Model thử còn tồn tại trên máy không được lấn bản bàn giao mặc định.
    local = joblib.load(path)
    local["model_version"] = "local-experiment"
    missing.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(local, missing)
    assert predictor_module.BoxOfficePredictor().bundle["model_version"] == "fixture-v2"
    assert predictor_module.BoxOfficePredictor(missing).bundle["model_version"] == "local-experiment"
    checksum = archive.with_name(archive.name + ".sha256.json")
    checksum.write_text(json.dumps({"sha256": "0" * 64}), encoding="utf-8")
    with pytest.raises(ValueError, match="Checksum"):
        predictor_module.BoxOfficePredictor()


def test_selected_delivery_preserves_unmet_acceptance_and_reports_model_metrics(bundle_v2, tmp_path):
    path, _, _, _, bundle = bundle_v2
    bundle["report"] = {"acceptance": {"regression": {"rmse": True}, "classification_all_thresholds": False,
        "performance_passed": False}, "regression": {"deployed_validation": {"rmse_log": .9}},
        "classification": {}, "acceptance_comparisons": {"checks": [{"name": "f1>baseline", "passed": False}]}}
    joblib.dump(bundle, path)
    archive = delivery.build_delivery(path, tmp_path / "selected-release", selected=True)
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read("manifest.json"))
    assert manifest["selection_status"] == "selected_for_group_handoff"
    assert manifest["performance_acceptance"]["performance_passed"] is False
    assert manifest["validation_metrics"]["revenue"]["rmse_log"] == .9
    assert manifest["remaining_performance_checks"] == [{"name": "f1>baseline", "passed": False}]
    predictor=predictor_module.BoxOfficePredictor(path)
    evidence=delivery.verify_standalone_delivery(archive,predictor,{"year":2003,"budget_usd":12_000_000,"runtime_minutes":110,"release_month":6})
    assert evidence["standalone_zip_round_trip"]
    assert all(row["passed"] for row in evidence["tree_shap"].values())


def test_v2_missing_explicit_bundle_does_not_silently_load_release(tmp_path):
    with pytest.raises(FileNotFoundError):
        predictor_module.BoxOfficePredictor(tmp_path / "not-created.joblib")


def test_pipeline_roi_truth_comes_from_finance_and_report_uses_matching_head(bundle_v2):
    run = importlib.import_module("src.04_box_office_prediction.run_all")
    selection = importlib.import_module("src.04_box_office_prediction.classification_selection")
    path, raw, features, y, _ = bundle_v2
    p = predictor_module.BoxOfficePredictor(path)
    labels = run.roi_targets(y, features)
    meta = pd.DataFrame({"movie_key": raw.movie_key, "year": raw.year, "title": "Fixture"})
    table = selection.roi_validation_table(p, features, labels["blockbuster"], meta, task="blockbuster")
    output = p.predict(features)
    np.testing.assert_array_equal(labels["blockbuster"], (np.expm1(y) >= 3.5 * raw.budget_usd).astype(int))
    np.testing.assert_array_equal(table.roi_score, output.prob_blockbuster)
    np.testing.assert_array_equal(table.predicted_roi_high, output.is_blockbuster_pred.astype(int))
    np.testing.assert_array_equal(table.actual_roi_high, labels["blockbuster"])


def test_publication_figures_use_real_predictions_bootstrap_and_both_output_checks(bundle_v2, tmp_path):
    run = importlib.import_module("src.04_box_office_prediction.run_all")
    fi = importlib.import_module("src.04_box_office_prediction.feature_importance")
    path, raw, features, y, _ = bundle_v2
    p = predictor_module.BoxOfficePredictor(path)
    pred = p.predict(features)
    targets = run.roi_targets(y, features)
    bank = {"families": {"Selected GBDT": {"log_revenue": pred.predicted_log_revenue.to_numpy(),
        "probability": pred.prob_blockbuster.to_numpy(), "classification_method": "Fixture tree", "selection": "Test only"}},
        "actual_log": y.to_numpy(), "blockbuster_labels": targets["blockbuster"].to_numpy(), "years": raw.year.to_numpy(),
        "oof": {"years": raw.year.to_numpy(), "actual_log": y.to_numpy(), "predicted_log": pred.predicted_log_revenue.to_numpy()}, "notes": ["Synthetic test, not model evaluation"]}
    comparison = run.bootstrap_benchmark(bank, repeats=20)
    assert comparison == run.bootstrap_benchmark(bank, repeats=20)
    assert comparison["rows"][0]["metrics"]["rmse_log"] == pytest.approx(models.regression_metrics(y,pred.predicted_log_revenue)["rmse_log"])
    importance = fi.publication_importance(p, features, y, n_repeats=2)
    meta = pd.DataFrame({"year": raw.year}, index=raw.index)
    run.generate_extended_publication_figures(p,features,y,meta,tmp_path,bank=bank,comparison=comparison,importance=importance)
    images = run.validate_figure_files(tmp_path)
    assert {r["file"] for r in images} == set(run.FIGURES)
    assert all(abs(r["dpi"][0]-300)<1 for r in images)


def test_pipeline_cache_fingerprint_changes_with_input_and_training_settings(monkeypatch):
    run = importlib.import_module("src.04_box_office_prediction.run_all")
    first, _ = run.pipeline_fingerprint({"data": "a"}, {"trials": 1})
    changed, _ = run.pipeline_fingerprint({"data": "b"}, {"trials": 1})
    tuning, _ = run.pipeline_fingerprint({"data": "a"}, {"trials": 2})
    assert len({first, changed, tuning}) == 3


def test_pipeline_no_overwrite_stops_before_loading_or_training(monkeypatch):
    run = importlib.import_module("src.04_box_office_prediction.run_all")
    monkeypatch.setattr(run.experiments, "load_retrospective_study_data", lambda **kw: pytest.fail("Should not load data"))
    with pytest.raises(FileExistsError):
        run.run_all_pipeline(overwrite=False)


def test_training_cache_validates_checkpoint_and_separates_plot_code(tmp_path):
    run = importlib.import_module("src.04_box_office_prediction.run_all")
    _, proof = run.pipeline_fingerprint({"data":"same"},{"trials":2})
    key = run.training_fingerprint(proof)
    from copy import deepcopy
    plot = deepcopy(proof); plot["code"]["run_all.py"]="new plot"
    assert run.training_fingerprint(plot)==key
    training = deepcopy(proof); training["code"]["models.py"]="new training"
    assert run.training_fingerprint(training)!=key
    path=tmp_path/"checkpoint.joblib"
    run.save_training_cache(path,{"fit":True},{"validation":False})
    assert run.verified_training_cache(path)
    with path.open("ab") as f:
        f.write(b"changed")
    assert not run.verified_training_cache(path)


def test_xgboost_initialization_and_oof_ignore_future_targets():
    from xgboost import XGBRegressor
    run=importlib.import_module("src.04_box_office_prediction.run_all")
    X=pd.DataFrame({"x":np.linspace(1,3,24)})
    y=np.linspace(10,20,24)
    folds=[{"Xfit":X.iloc[:n],"Xcheck":X.iloc[n:n+8],"yfit":y[:n]} for n in (8,16)]
    first=run.median_initialized_oof(XGBRegressor(n_estimators=5,n_jobs=1,base_score=float(np.median(y))),folds)
    changed=y.copy(); changed[16:]+=1000
    second=run.median_initialized_oof(XGBRegressor(n_estimators=5,n_jobs=1,base_score=float(np.median(changed))),folds)
    np.testing.assert_array_equal(first,second)


@pytest.mark.parametrize("field,value", [("budget_usd", True), ("release_month", 13),
                                       ("release_month", 2.5), ("year", None), ("runtime_minutes", -1)])
def test_v2_rejects_invalid_raw_values(bundle_v2, field, value):
    path, raw, _, _, _ = bundle_v2
    movie = raw.drop(columns="movie_key").iloc[0].to_dict()
    movie[field] = value
    with pytest.raises((ValueError, TypeError)):
        predictor_module.BoxOfficePredictor(path).predict_one_raw(movie)


def test_real_revenue_target_round_trip_and_tree_output_space():
    from sklearn.dummy import DummyRegressor
    X = pd.DataFrame({"cpi_deflator_log": np.log([1.0, 2.0, 4.0])})
    # Cùng doanh thu thực 100 USD; danh nghĩa khác nhau theo CPI.
    y = np.log1p([100.0, 50.0, 25.0])
    model = preprocessing.CPIAdjustedRegressor(DummyRegressor(strategy="mean")).fit(X, y)
    np.testing.assert_allclose(model.predict(X), y)
    np.testing.assert_allclose(model.estimator_.predict(X), np.log1p(100.0))


def test_temporal_folds_reject_overlap_before_fitting():
    raw = pd.DataFrame({"year": [1990, 1991, 1992]})
    with pytest.raises(ValueError, match="Fold"):
        models._prepare_folds(raw, pd.Series([1.0, 2.0, 3.0]), raw.year, {}, [(1991, 1990, 1992)])


def test_v2_missing_optional_month_stays_missing(bundle_v2):
    path, _, _, _, _ = bundle_v2
    result = predictor_module.BoxOfficePredictor(path).predict_one_raw({"year": 2003, "budget_usd": 1e6})
    assert "release_month_sin" in result["missing_features"]
    assert np.isfinite(result["prediction"]["revenue_usd"])


@pytest.mark.parametrize("tree_priors", [False, True])
def test_temporal_linear_and_class_priors_ignore_future_labels(bundle_v2, tree_priors):
    _, raw, _, y, _ = bundle_v2
    parameters = {"annual_cpi": {year: 100.0 for year in range(1980, 2025)}}
    changed = y.copy()
    changed.loc[raw.year >= 1995] += np.log(100)
    features = preprocessing.PreReleaseFeatureBuilder(**parameters).fit(raw, y).transform(raw)
    altered_features = preprocessing.PreReleaseFeatureBuilder(**parameters).fit(raw, changed).transform(raw)
    options = {"class_priors": True, "tree_priors": tree_priors, "tree_parameters": {"n_estimators": 8}}
    first = preprocessing.TemporalPriorPreprocessor(**options).fit(features, y)
    second = preprocessing.TemporalPriorPreprocessor(**options).fit(altered_features, changed)
    query = raw.year.eq(1995)
    columns = list(first.EXTRA) + ["logistic_prior_" + task for task in models.ROI_TASKS]
    if tree_priors:
        columns += list(first.TREE_EXTRA)
    pd.testing.assert_frame_equal(first.transform(features.loc[query])[columns],
                                  second.transform(altered_features.loc[query])[columns], check_exact=True)
    assert not any("_prior_" in col for col in first.prior_columns_)
    deleted = y.copy()
    deleted.loc[raw.year >= 1995] = np.nan
    deleted_features = preprocessing.PreReleaseFeatureBuilder(**parameters).fit(raw, deleted).transform(raw)
    third = preprocessing.TemporalPriorPreprocessor(**options).fit(deleted_features, deleted)
    pd.testing.assert_frame_equal(first.transform(features.loc[query])[columns],
                                  third.transform(deleted_features.loc[query])[columns], check_exact=True)


def test_classifier_specific_preprocessor_keeps_revenue_and_real_shap_contract(bundle_v2, tmp_path):
    import shap
    path, raw, features, y, bundle = bundle_v2
    original = predictor_module.BoxOfficePredictor(path).predict(features)
    transformer = preprocessing.TemporalPriorPreprocessor(class_priors=True, tree_priors=True,
                                                          tree_parameters={"n_estimators": 8}).fit(features, y)
    matrix = transformer.transform(features)
    labels = (y >= np.log1p(raw.budget_usd)).astype(int)
    tree = models._estimator("lightgbm", {"n_estimators": 8, "min_child_samples": 5}, classification=True).fit(matrix, labels)
    bundle["roi_models"]["breakeven"].update(model=tree, preprocessor=transformer,
        transformed_feature_names=list(matrix), explanation_background=matrix.iloc[:4].copy())
    joblib.dump(bundle, path)
    predictor = predictor_module.BoxOfficePredictor(path)
    output = predictor.predict(features)
    pd.testing.assert_frame_equal(output[["revenue_usd", "revenue_usd_p10", "revenue_usd_p90"]],
                                  original[["revenue_usd", "revenue_usd_p10", "revenue_usd_p90"]])
    pd.testing.assert_frame_equal(output.iloc[:3], predictor.predict_raw(raw.drop(columns="movie_key").iloc[:3]))
    actual_tree, X, names = predictor.get_tree_explainer_bundle("breakeven", features.iloc[:3])
    assert names == list(matrix) == list(X)
    assert set(transformer.TREE_EXTRA).issubset(names)
    explanation = shap.TreeExplainer(actual_tree)(X)
    np.testing.assert_allclose(explanation.values.sum(axis=1) + explanation.base_values, actual_tree.predict(X, raw_score=True), atol=1e-6)
    archive = delivery.build_delivery(path, tmp_path / "per-head-release")
    with zipfile.ZipFile(archive) as z:
        restored = joblib.load(io.BytesIO(z.read("training_plan.joblib")))
    assert list(restored["roi_models"]["breakeven"]["transformed_feature_names"]) == names


@pytest.mark.parametrize("native_teacher", [False, True])
def test_financial_stack_prefit_scores_raw_numeric_shap_and_standalone_zip(bundle_v2, tmp_path, native_teacher):
    import shap
    path, raw, features, y, bundle = bundle_v2
    numeric_features = ["budget_log1p", "runtime_minutes", "genre_count", "release_decade_trend"]
    teacher_imputer = preprocessing.create_imputer(keep_empty=True).fit(features) if native_teacher else None
    labels = (y >= np.log1p(3.5 * raw.budget_usd)).astype(int)
    teacher = (models._estimator("logistic", classification=True).fit(models._numeric(teacher_imputer, features), labels)
               if native_teacher else None)
    transformer = preprocessing.FinancialStackPreprocessor(bundle["preprocessor"], bundle["revenue"]["model"],
        bundle["roi_models"]["blockbuster"]["model"], numeric_features,
        teacher_model=teacher, teacher_preprocessor=teacher_imputer).fit(features)
    matrix = transformer.transform(features)
    pd.testing.assert_frame_equal(matrix.iloc[:3], transformer.transform(features.iloc[:3]))
    assert ("financial_logistic_logit" in matrix) == native_teacher
    labels = (y >= np.log1p(3.5 * raw.budget_usd)).astype(int)
    tree = models._estimator("lightgbm", {"n_estimators": 10, "min_child_samples": 5}, classification=True).fit(matrix, labels)
    bundle["roi_models"]["blockbuster"].update(model=tree, preprocessor=transformer,
        transformed_feature_names=list(matrix), explanation_background=matrix.iloc[:4].copy())
    joblib.dump(bundle, path)
    predictor = predictor_module.BoxOfficePredictor(path)
    pd.testing.assert_frame_equal(predictor.predict(features.iloc[:3]), predictor.predict_raw(raw.drop(columns="movie_key").iloc[:3]))
    actual_tree, X, names = predictor.get_tree_explainer_bundle("blockbuster", features.iloc[:3])
    assert names == list(matrix)
    explanation = shap.TreeExplainer(actual_tree)(X)
    np.testing.assert_allclose(explanation.values.sum(axis=1) + explanation.base_values, actual_tree.predict(X, raw_score=True), atol=1e-6)
    archive = delivery.build_delivery(path, tmp_path / "stack-release")
    extracted = tmp_path / "standalone-stack"
    with zipfile.ZipFile(archive) as z:
        z.extractall(extracted)
    movie = raw.drop(columns="movie_key").iloc[0].to_dict()
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    script = ("import sys,json; sys.path.insert(0,'.'); from predictor import BoxOfficePredictor; "
              f"print(json.dumps(BoxOfficePredictor('training_plan.joblib').predict_one_raw({movie!r}),allow_nan=False))")
    result = subprocess.run([sys.executable, "-I", "-c", script], cwd=extracted, env=env, capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == predictor.predict_one_raw(movie)


def test_cohort_weights_balance_sources_and_earlier_folds_stay_inside_train():
    cohorts = np.array(["archive"] * 100 + ["tmdb"] * 10)
    weights = models.cohort_weights(cohorts)
    assert weights.mean() == pytest.approx(1)
    assert weights[:100].sum() == pytest.approx(weights[100:].sum())
    years = pd.Series([1940] * 40 + [1950] * 40 + [1980] * 100 + list(range(1991, 2002)))
    original = [(1990, 1991, 1994), (1994, 1995, 1998), (1998, 1999, 2001)]
    periods = models.classifier_periods_with_earlier_history(years, original)
    assert periods[-3:] == original
    assert all(cut < start <= end <= years.max() for cut, start, end in periods)
    assert all(left[2] < right[1] for left, right in zip(periods, periods[1:]))


def test_classifier_feature_subset_uses_actual_columns_for_predict_and_shap(bundle_v2):
    import shap
    path, raw, features, y, bundle = bundle_v2
    columns = ["budget_log1p", "runtime_minutes", "genre_count"]
    X = models._numeric(bundle["preprocessor"], features).loc[:, columns]
    labels = (y >= np.log1p(raw.budget_usd)).astype(int)
    tree = models._estimator("lightgbm", {"n_estimators": 8, "min_child_samples": 5}, classification=True).fit(X, labels)
    bundle["roi_models"]["breakeven"].update(model=tree, transformed_feature_names=columns, explanation_background=X.iloc[:3])
    joblib.dump(bundle, path)
    predictor = predictor_module.BoxOfficePredictor(path)
    pd.testing.assert_frame_equal(predictor.predict(features.iloc[:3]), predictor.predict_raw(raw.drop(columns="movie_key").iloc[:3]))
    actual, frame, names = predictor.get_tree_explainer_bundle("breakeven")
    assert names == list(frame) == columns
    explanation = shap.TreeExplainer(actual)(frame)
    np.testing.assert_allclose(explanation.values.sum(axis=1) + explanation.base_values, actual.predict(frame, raw_score=True), atol=1e-6)


def test_robust_threshold_uses_train_prior_scenarios():
    labels = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    probability = np.array([0.05, 0.1, 0.3, 0.6, 0.2, 0.5, 0.8, 0.9])
    threshold = models.select_robust_threshold(labels, probability, [0.4, 0.9])
    # Khi lớp dương chiếm 90%, bỏ sót phim dương làm F1 giảm mạnh.
    # Ngưỡng bền cần giữ cả phim dương có score=0.2 và vẫn loại được 2 âm.
    assert threshold <= 0.2
    assert ((probability < threshold) & (labels == 0)).sum() >= 2
    with pytest.raises(ValueError):
        models.select_robust_threshold(labels, probability, [1.0])


def test_training_weights_use_only_fit_metadata_and_preserve_total_weight():
    metadata = pd.DataFrame({"year": [1960, 1980, 2000, 2000],
                             "cohort": ["archive", "archive", "archive", "tmdb_historical"]})
    np.testing.assert_array_equal(models.temporal_sample_weights(metadata), np.ones(4))
    weights = models.temporal_sample_weights(metadata, half_life=20, tmdb_weight=2)
    assert weights.mean() == pytest.approx(1)
    assert weights[0] * 2 == pytest.approx(weights[1])
    assert weights[2] * 2 == pytest.approx(weights[3])
    unrelated = metadata.assign(revenue=[1, 1e9, 0, -100])
    np.testing.assert_array_equal(weights, models.temporal_sample_weights(unrelated, half_life=20, tmdb_weight=2))
    with pytest.raises(ValueError):
        models.temporal_sample_weights(metadata, half_life=0)


def test_catalog_support_requires_unique_key_matching_name_year_not_p03_cohort():
    movies = pd.DataFrame({"movie_key": [1, 2, 3, 4], "title": [" A FILM ", "Other", "Third", "Fourth"],
        "release_year": [2000, 2000, 1999, 2000], "catalog_source": ["tmdb_new", "tmdb_new", "tmdb_new", "archive"]})
    metadata = pd.DataFrame({"movie_key": [1, 2, 3, 4, 5], "title": ["a film", "Mismatch", "Third", "Fourth", "Unknown"],
        "year": [2000] * 5, "cohort": ["archive"] * 5}, index=[10, 11, 12, 13, 14])
    groups = models.catalog_support_groups(metadata, movies)
    assert groups.tolist() == ["tmdb_supported"] + ["other_or_unverified"] * 4
    assert groups.index.equals(metadata.index)
    pd.testing.assert_series_equal(groups, models.catalog_support_groups(metadata.assign(cohort="anything", revenue=1e9), movies))
    with pytest.raises(ValueError, match="duy nhat"):
        models.catalog_support_groups(metadata, pd.concat([movies, movies.iloc[:1]]))


@pytest.mark.parametrize("policy", ["target_catalog_f1", "catalog_balanced_f1", "catalog_maximin", "pooled_f1", "cohort_maximin"])
def test_catalog_threshold_policies_support_repeated_refinement(policy):
    labels = np.array([0, 1, 0, 1, 0, 1, 0, 1])
    probability = np.array([.1, .7, .5, .4, .2, .3, .8, .9])
    groups = np.array(["tmdb_supported"] * 4 + ["other_or_unverified"] * 4)
    threshold = models.select_catalog_threshold(labels, probability, policy, groups, [.3, .8])
    assert np.isfinite(threshold) and 0 <= threshold <= 1
    if policy == "target_catalog_f1":
        assert threshold == models.select_f1_threshold(labels[:4], probability[:4])


def test_temporal_teacher_oof_never_uses_query_or_later_labels():
    labels = pd.Series([0, 1] * 16)
    X = pd.DataFrame({"x": np.sin(np.arange(32)), "z": np.arange(32) / 32})
    folds = [{"fit_index": X.index[:n], "check_index": X.index[n:n+8],
              "Xfit": X.iloc[:n], "Xcheck": X.iloc[n:n+8]} for n in (8, 16, 24)]
    estimator = models._estimator("logistic", classification=True)
    baseline = models._classifier_oof(estimator, folds, labels)
    altered = labels.copy()
    altered.iloc[16:] = 1 - altered.iloc[16:]
    changed = models._classifier_oof(estimator, folds, altered)
    np.testing.assert_array_equal(baseline[:16], changed[:16])


def test_cpi_wrapper_passes_training_weights_to_true_tree():
    from sklearn.dummy import DummyRegressor
    X = pd.DataFrame({"cpi_deflator_log": np.log([1.0, 2.0])})
    y = np.log1p([100.0, 100.0])
    model = preprocessing.CPIAdjustedRegressor(DummyRegressor(strategy="mean")).fit(X, y, sample_weight=[1, 3])
    expected = (np.log1p(100) + 3 * np.log1p(200)) / 4
    np.testing.assert_allclose(model.estimator_.predict(X), expected)


def test_budget_residual_reconstruction_weights_and_real_tree_shap():
    from lightgbm import LGBMRegressor
    import shap
    X = pd.DataFrame({"budget_log1p": np.linspace(10, 20, 40), "release_month": np.tile([1, 6], 20)})
    y = 0.75 * X.budget_log1p.to_numpy() + np.where(X.release_month.eq(6), 3, 2)
    model = preprocessing.BudgetResidualRegressor(
        LGBMRegressor(n_estimators=20, min_child_samples=3, n_jobs=1, verbosity=-1), budget_slope=.75
    ).fit(X, y, sample_weight=np.linspace(1, 2, len(X)))
    raw = model.estimator_.predict(X)
    np.testing.assert_allclose(model.predict(X), raw + .75 * X.budget_log1p.to_numpy())
    explanation = shap.TreeExplainer(model.estimator_)(X)
    np.testing.assert_allclose(explanation.values.sum(axis=1) + explanation.base_values, raw, atol=1e-6)
    # Giữ nguyên phần dư, ngân sách thay đổi phải đi vào đúng phép cộng đã công bố.
    assert np.isfinite(model.predict(X.assign(budget_log1p=25))).all()


def test_acceptance_breakdown_counts_ties_as_unmet_without_changing_gate():
    import copy
    good = {"pr_auc_average_precision": .8, "roc_auc": .8, "f1": .8}
    baseline = {key: .7 for key in good}
    report = {"acceptance": {"regression": {"rmse": True, "r2": True, "paired": True}, "performance_passed": False},
              "classification": {task: {"deployed_validation": good.copy(), "validation": {"logistic": baseline.copy()},
                                         "always_positive": baseline.copy()} for task in models.ROI_TASKS}}
    report["classification"]["breakeven"]["always_positive"]["f1"] = .8
    report["classification"]["blockbuster"]["validation"]["logistic"]["f1"] = .9
    before = copy.deepcopy(report)
    result = models.acceptance_comparisons(report)
    assert (result["passed"], result["total"]) == (19, 21)
    assert result["passed_pct"] == pytest.approx(100 * 19 / 21)
    assert report == before


@pytest.mark.parametrize("metric,worse", [("roc_auc", .79), ("brier", .21), ("log_loss", .41)])
def test_replacement_guard_rejects_lost_ranking_or_calibration_even_when_f1_improves(metric, worse):
    from copy import deepcopy
    metrics = {"pr_auc_average_precision": .8, "roc_auc": .8, "f1": .8, "brier": .2, "log_loss": .4}
    reference = {"classification": {task: {"deployed_validation": metrics.copy()} for task in models.ROI_TASKS}}
    candidate = deepcopy(reference)
    assert models.classification_preservation(candidate, reference)["all_primary_metrics_nonworse"]
    candidate["classification"]["breakeven"]["deployed_validation"].update(f1=.81, **{metric: worse})
    result = models.classification_preservation(candidate, reference)
    assert not result["all_primary_metrics_nonworse"]
    assert [row["metric"] for row in result["checks"] if not row["passed"]] == [metric]


@pytest.mark.parametrize("family", ["lightgbm", "catboost"])
def test_teacher_monotonic_constraint_can_clone_fit_and_predict(family):
    from sklearn.base import clone
    X = pd.DataFrame({"metadata": np.tile([0., 1.], 20), "teacher": np.linspace(-3, 3, 40)})
    labels = (X.teacher > 0).astype(int)
    params = ({"n_estimators": 10, "min_child_samples": 3, "num_leaves": 5, "monotone_constraints": [0, 1]}
              if family == "lightgbm" else {"iterations": 10, "depth": 2, "monotone_constraints": "(0,1)"})
    model = clone(models._estimator(family, params, classification=True)).fit(X, labels)
    query = X.assign(metadata=0.)
    assert (np.diff(model.predict_proba(query)[:, 1]) >= -1e-12).all()


@pytest.mark.parametrize("policy", ["macro_f1", "balanced_accuracy", "expected_f1"])
def test_decision_threshold_handles_ties_like_inference(policy):
    from sklearn.metrics import balanced_accuracy_score, f1_score
    labels = np.array([0, 1, 0, 0, 1, 1, 1, 0])
    probability = np.array([.1, .2, .2, .4, .4, .7, .9, .9])
    threshold = models.select_decision_threshold(labels, probability, policy)
    def score(cutoff):
        selected = probability >= cutoff
        if policy == "macro_f1":
            return f1_score(labels, selected, average="macro")
        if policy == "balanced_accuracy":
            return balanced_accuracy_score(labels, selected)
        return 2 * probability[selected].sum() / (selected.sum() + probability.sum())
    assert score(threshold) == pytest.approx(max(score(t) for t in np.unique(probability)))
    with pytest.raises(ValueError):
        models.select_decision_threshold(labels, probability * 2, policy)


@pytest.mark.parametrize("weighted", [False, True])
def test_joint_forward_calibration_ignores_query_and_future_labels(weighted):
    rng = np.random.default_rng(2026)
    scores = rng.uniform(.05, .95, (60, 3))
    labels = np.tile(np.array([[1, 1, 1], [1, 1, 0], [1, 0, 0], [0, 0, 0]]), (15, 1))
    weights = {"groups": ["tmdb_supported", "other_or_unverified"] * 30,
               "policies": ["catalog_balanced", "supported_x2", "supported_only"]} if weighted else None
    first = models.forward_decision_probabilities(scores, labels, 24, 40, weights)
    changed = labels.copy()
    changed[24:] = 1 - changed[24:]
    second = models.forward_decision_probabilities(scores, changed, 24, 40, weights)
    for original, altered in zip(first, second):
        np.testing.assert_array_equal(original, altered)
        assert (np.diff(original, axis=1) <= 0).all()
    if weighted:
        altered_groups = dict(weights, groups=weights["groups"][:24] + ["changed"] * 36)
        third = models.forward_decision_probabilities(scores, labels, 24, 40, altered_groups)
        for original, altered in zip(first, third):
            np.testing.assert_array_equal(original, altered)


def test_budget_rule_fit_does_not_reduce_train_f1_and_is_row_local():
    from sklearn.metrics import f1_score
    rng = np.random.default_rng(51)
    n = 400
    budget = np.repeat([12.0, 18.0], n//2)
    probability = rng.uniform(.1, .9, n)
    labels = (probability > np.where(budget < 15, .3, .7)).astype(int)
    frame = pd.DataFrame({"budget_log1p": budget})
    rule = models.fit_budget_decision_rule(labels, probability, frame, "budget_log1p", 2)
    thresholds = models.apply_decision_rule(rule, frame)
    assert f1_score(labels, probability >= thresholds) >= f1_score(labels, probability >= rule["threshold"])
    np.testing.assert_array_equal(thresholds[:10], models.apply_decision_rule(rule, frame.iloc[:10]))
    missing = pd.DataFrame({"budget_log1p": [np.nan]})
    assert models.apply_decision_rule(rule, missing)[0] == rule["threshold"]


def test_budget_rule_predictor_preserves_probabilities_and_zip_contract(bundle_v2, tmp_path):
    path, raw, features, _, bundle = bundle_v2
    original = predictor_module.BoxOfficePredictor(path).predict(features)
    median = float(features.budget_log1p.median())
    bundle["roi_models"]["blockbuster"]["threshold_rule"] = {
        "feature": "budget_log1p", "edges": [median], "thresholds": [.2, .8]}
    joblib.dump(bundle, path)
    predictor = predictor_module.BoxOfficePredictor(path)
    actual = predictor.predict(features)
    pd.testing.assert_frame_equal(actual.drop(columns="is_blockbuster_pred"), original.drop(columns="is_blockbuster_pred"))
    thresholds = models.apply_decision_rule(bundle["roi_models"]["blockbuster"], features)
    np.testing.assert_array_equal(actual.is_blockbuster_pred, actual.prob_blockbuster >= thresholds)
    pd.testing.assert_frame_equal(actual.iloc[:1], predictor.predict(features.iloc[:1]))
    archive = delivery.build_delivery(path, tmp_path / "budget-release")
    with zipfile.ZipFile(archive) as z:
        restored = joblib.load(io.BytesIO(z.read("training_plan.joblib")))
    assert restored["roi_models"]["blockbuster"]["threshold_rule"] == bundle["roi_models"]["blockbuster"]["threshold_rule"]


def test_reused_classifier_trials_must_match_source_bundle_before_loading_data(bundle_v2, tmp_path):
    path, _, _, _, _ = bundle_v2
    stale = tmp_path / "stale-trials.json"
    stale.write_text(json.dumps({"classifier_refinement": {"source_bundle_sha256": "0" * 64}}), encoding="utf-8")
    with pytest.raises(ValueError, match="khac bundle nguon"):
        models.refine_classifiers(path, tmp_path / "no-evidence.parquet", tmp_path / "new-study", previous_trials=stale)
    assert not (tmp_path / "new-study").exists()


def test_robust_forward_threshold_ignores_query_period_labels():
    full = pd.Series([0, 1, 0, 1] * 4)
    labels = full.iloc[4:].to_numpy()
    probability = np.linspace(0.1, 0.9, len(labels))
    folds = [{"start": 1991 + 4*k, "end": 1994 + 4*k,
              "ycheck": labels[4*k:4*k+4], "fit_index": np.arange(4+4*k)} for k in range(3)]
    cohorts = pd.Series(["archive"] * len(full))
    baseline = models._forward_calibration(probability, labels, folds, robust=True, full_labels=full, cohorts=cohorts)
    changed = full.copy()
    changed.iloc[12:] = 1 - changed.iloc[12:]
    altered = models._forward_calibration(probability, changed.iloc[4:].to_numpy(), folds,
                                          robust=True, full_labels=changed, cohorts=cohorts)
    assert baseline[-1]["threshold"] == altered[-1]["threshold"]
    assert all(row["calibration_max_year"] < row["start"] for row in baseline)
