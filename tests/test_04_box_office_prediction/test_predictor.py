"""Kiểm tra dự đoán từ bundle giả, không dùng dữ liệu kiểm thử thật."""

import importlib
import json
import shutil

import joblib
import numpy as np
import pandas as pd
import pytest


experiments = importlib.import_module("src.04_box_office_prediction.experiments")
predictor_module = importlib.import_module("src.04_box_office_prediction.predictor")

FEATURES = [
    "budget_log1p", "runtime_minutes", "release_month_sin", "release_month_cos",
    "is_summer_release", "genre_count", "cast_count", "director_count",
    "lead_cast_count", "competition_density_snapshot", "budget_per_minute",
]
ROI_FEATURES = [
    column for column in FEATURES
    if column not in {"cast_count", "director_count", "lead_cast_count", "competition_density_snapshot"}
]


@pytest.fixture(params=["logistic", "huber"])
def saved_bundle(request, tmp_path):
    """Tạo hai pipeline nhỏ giống cấu trúc bundle do P04 lưu."""
    rng = np.random.default_rng(41)
    count = 36
    budget = rng.uniform(1_000_000, 15_000_000, count)
    runtime = rng.uniform(85, 150, count)
    month = rng.integers(1, 13, count)
    angle = 2 * np.pi * (month - 1) / 12
    X = pd.DataFrame({
        "budget_log1p": np.log1p(budget),
        "runtime_minutes": runtime,
        "release_month_sin": np.sin(angle),
        "release_month_cos": np.cos(angle),
        "is_summer_release": np.isin(month, [5, 6, 7, 8]).astype(int),
        "genre_count": rng.integers(1, 4, count),
        "cast_count": rng.integers(5, 30, count),
        "director_count": rng.integers(1, 3, count),
        "lead_cast_count": rng.integers(1, 6, count),
        "competition_density_snapshot": rng.integers(0, 8, count),
        "budget_per_minute": budget / runtime,
    })
    # Cho pipeline học xử lý thiếu ngay trong train.
    X.loc[0, "budget_log1p"] = np.nan
    y = np.log1p(budget * rng.uniform(1.0, 6.0, count))
    labels = np.arange(count) % 2
    revenue_model = experiments.build_feature_study_pipeline(
        FEATURES, task="hoi_quy", kind="ridge", strength=1.0,
    ).fit(X, y)
    method = request.param
    roi_model = experiments.build_feature_study_pipeline(
        ROI_FEATURES, task="phan_loai" if method == "logistic" else "hoi_quy",
        kind=method, strength=1.0 if method == "logistic" else None,
    ).fit(X, labels if method == "logistic" else y)
    bundle = {
        "bundle_format_version": 1,
        "mode": "retrospective",
        "revenue": {"pipeline": revenue_model, "feature_columns": FEATURES, "target": "log1p(revenue)"},
        "roi": {
            "pipeline": roi_model, "feature_columns": ROI_FEATURES, "method": method,
            "score_type": "xac_suat_logistic" if method == "logistic" else "diem_hoi_quy_khong_phai_xac_suat",
            "threshold": 0.3 if method == "logistic" else -0.1,
            "budget_log_median": float(X["budget_log1p"].median()),
        },
    }
    path = tmp_path / "bundle.joblib"
    joblib.dump(bundle, path)
    return path, bundle, X


def test_predict_matches_stored_models_and_threshold(saved_bundle):
    path, bundle, X = saved_bundle
    sample = X.iloc[[1, 2]].copy()
    result = predictor_module.BoxOfficePredictor(path).predict(sample)
    expected_log = bundle["revenue"]["pipeline"].predict(sample)
    np.testing.assert_allclose(result["predicted_log_revenue"], expected_log)
    np.testing.assert_allclose(result["predicted_revenue_usd"], np.maximum(np.expm1(expected_log), 0))
    roi = bundle["roi"]
    if roi["method"] == "logistic":
        expected_score = roi["pipeline"].predict_proba(sample)[:, 1]
    else:
        expected_score = roi["pipeline"].predict(sample) - np.log1p(3.5 * np.expm1(sample["budget_log1p"]))
    np.testing.assert_allclose(result["roi_score"], expected_score)
    np.testing.assert_array_equal(result["roi_high"], expected_score >= roi["threshold"])
    assert (result["roi_threshold"] == roi["threshold"]).all()
    assert (result["roi_score_type"] == roi["score_type"]).all()
    assert (result["mode"] == "retrospective").all()


def test_missing_budget_is_imputed_and_reported(saved_bundle):
    path, bundle, X = saved_bundle
    sample = X.iloc[[1]].copy()
    sample.loc[:, "budget_log1p"] = np.nan
    result = predictor_module.BoxOfficePredictor(path).predict(sample)
    assert bool(result.iloc[0]["budget_imputed"])
    assert result.iloc[0]["missing_feature_count"] == 1
    assert np.isfinite(result.iloc[0]["predicted_revenue_usd"])
    if bundle["roi"]["method"] != "logistic":
        expected = (bundle["roi"]["pipeline"].predict(sample)[0]
                    - np.log1p(3.5 * np.expm1(bundle["roi"]["budget_log_median"])))
        assert result.iloc[0]["roi_score"] == pytest.approx(expected)


def test_single_mapping_is_supported(saved_bundle):
    path, _, X = saved_bundle
    sample = X.iloc[1].to_dict()
    predictor = predictor_module.BoxOfficePredictor(path)
    mapping_result = predictor.predict(sample)
    frame_result = predictor.predict(pd.DataFrame([sample]))
    np.testing.assert_allclose(mapping_result["roi_score"], frame_result["roi_score"])
    np.testing.assert_allclose(mapping_result["predicted_revenue_usd"], frame_result["predicted_revenue_usd"])


def test_score_equal_to_threshold_is_positive_and_index_is_preserved(saved_bundle, tmp_path):
    _, bundle, X = saved_bundle
    sample = X.iloc[[1]].copy()
    sample.index = ["movie-1"]
    roi = bundle["roi"]
    if roi["method"] == "logistic":
        score = roi["pipeline"].predict_proba(sample)[0, 1]
    else:
        score = (roi["pipeline"].predict(sample)[0]
                 - np.log1p(3.5 * np.expm1(sample["budget_log1p"].iloc[0])))
    roi["threshold"] = float(score)
    path = tmp_path / "threshold.joblib"
    joblib.dump(bundle, path)
    result = predictor_module.BoxOfficePredictor(path).predict(sample)
    assert result.index.tolist() == ["movie-1"]
    assert bool(result.loc["movie-1", "roi_high"])


@pytest.mark.parametrize("column,value", [
    ("budget_log1p", np.inf), ("runtime_minutes", -1), ("budget_per_minute", -5),
    ("genre_count", -1), ("genre_count", 1.5), ("lead_cast_count", 6),
    ("is_summer_release", 2), ("release_month_sin", 1.5),
])
def test_invalid_values_are_rejected(saved_bundle, column, value):
    path, _, X = saved_bundle
    sample = X.iloc[[1]].copy()
    sample[column] = value
    with pytest.raises(ValueError):
        predictor_module.BoxOfficePredictor(path).predict(sample)


def test_missing_bundle_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError):
        predictor_module.BoxOfficePredictor(tmp_path / "missing.joblib")


def test_bad_inputs_are_rejected(saved_bundle):
    path, _, X = saved_bundle
    predictor = predictor_module.BoxOfficePredictor(path)
    with pytest.raises(ValueError):
        predictor.predict(pd.DataFrame(columns=FEATURES))
    with pytest.raises(ValueError):
        predictor.predict({"runtime_minutes": None})
    with pytest.raises(ValueError):
        predictor.predict({"budget_log1p": 12, "revenue": 1_000_000})
    duplicated = pd.concat([X.iloc[[1]], X[["budget_log1p"]].iloc[[1]]], axis=1)
    with pytest.raises(ValueError):
        predictor.predict(duplicated)


def test_incompatible_bundle_is_rejected(saved_bundle, tmp_path):
    _, bundle, _ = saved_bundle
    del bundle["roi"]["threshold"]
    path = tmp_path / "incomplete.joblib"
    joblib.dump(bundle, path)
    with pytest.raises(ValueError):
        predictor_module.BoxOfficePredictor(path)


def test_negative_log_prediction_is_clipped_and_reported(saved_bundle, tmp_path):
    _, bundle, X = saved_bundle
    bundle["revenue"]["pipeline"].fit(X, np.full(len(X), -1.0))
    path = tmp_path / "negative_prediction.joblib"
    joblib.dump(bundle, path)
    result = predictor_module.BoxOfficePredictor(path).predict(X.iloc[[1]])
    assert result.iloc[0]["predicted_log_revenue"] < 0
    assert result.iloc[0]["predicted_revenue_usd"] == 0
    assert bool(result.iloc[0]["revenue_clipped_at_zero"])


def test_raw_movie_matches_manually_computed_p02_features(saved_bundle):
    path, _, _ = saved_bundle
    predictor = predictor_module.BoxOfficePredictor(path)
    movie = {
        "budget_usd": 12_000_000, "runtime_minutes": 110, "release_month": 6,
        "genre_count": 2, "cast_count": 10, "director_count": 1,
        "lead_cast_count": 5, "competition_density_snapshot": 3,
    }
    angle = 2 * np.pi * (6 - 1) / 12
    features = {
        "budget_log1p": np.log1p(12_000_000), "runtime_minutes": 110,
        "release_month_sin": np.sin(angle), "release_month_cos": np.cos(angle),
        "is_summer_release": 1, "genre_count": 2, "cast_count": 10,
        "director_count": 1, "lead_cast_count": 5,
        "competition_density_snapshot": 3, "budget_per_minute": 12_000_000 / 110,
    }
    pd.testing.assert_frame_equal(predictor.predict_raw(movie), predictor.predict(features))


def test_raw_batch_preserves_index_and_unknown_derived_values(saved_bundle):
    path, _, _ = saved_bundle
    predictor = predictor_module.BoxOfficePredictor(path)
    movies = pd.DataFrame([
        {"budget_usd": 1_000_000, "runtime_minutes": None, "release_month": None},
        {"budget_usd": None, "runtime_minutes": 100, "release_month": 1},
    ], index=["one", "two"])
    features = predictor.prepare_raw_features(movies)
    assert features.index.tolist() == ["one", "two"]
    assert features["budget_per_minute"].isna().all()
    assert features["competition_density_snapshot"].isna().all()
    assert features.loc["one", ["release_month_sin", "release_month_cos", "is_summer_release"]].isna().all()
    assert features.loc["two", "release_month_sin"] == pytest.approx(0)
    assert features.loc["two", "release_month_cos"] == pytest.approx(1)
    assert features.loc["two", "is_summer_release"] == 0
    result = predictor.predict_raw(movies)
    assert result.index.tolist() == ["one", "two"]
    assert result["budget_imputed"].tolist() == [False, True]
    pd.testing.assert_frame_equal(result, predictor.predict(features))


@pytest.mark.parametrize("column,value", [
    ("budget_usd", 0), ("budget_usd", np.inf), ("runtime_minutes", -1),
    ("release_month", 0), ("release_month", 13), ("release_month", 2.5),
    ("genre_count", -1), ("lead_cast_count", 6),
])
def test_raw_rejects_invalid_values(saved_bundle, column, value):
    path, _, _ = saved_bundle
    movie = {"budget_usd": 1_000_000, column: value}
    with pytest.raises(ValueError):
        predictor_module.BoxOfficePredictor(path).predict_raw(movie)


def test_raw_rejects_unknown_and_completely_missing_input(saved_bundle):
    path, _, _ = saved_bundle
    predictor = predictor_module.BoxOfficePredictor(path)
    with pytest.raises(ValueError):
        predictor.predict_raw({"budget_usd": 1_000_000, "revenue": 3_000_000})
    with pytest.raises(ValueError):
        predictor.predict_raw({"budget_usd": None})


def test_predict_one_raw_is_json_safe_and_matches_existing_api(saved_bundle):
    path, bundle, _ = saved_bundle
    predictor = predictor_module.BoxOfficePredictor(path)
    movie = {"budget_usd": 12_000_000, "runtime_minutes": 110, "release_month": 6}
    result = predictor.predict_one_raw(movie)
    restored = json.loads(json.dumps(result, allow_nan=False))
    expected = predictor.predict_raw(movie).to_dict(orient="records")[0]
    assert restored["schema_version"] == 1
    assert restored["prediction"] == expected
    assert restored["prediction"]["mode"] == "retrospective"
    assert restored["pre_release_features_verified"] is False
    assert "genre_count" in restored["missing_features"]
    assert len(restored["missing_features"]) == expected["missing_feature_count"]
    assert restored["prediction"]["roi_high"] == (
        expected["roi_score"] >= expected["roi_threshold"]
    )
    if bundle["roi"]["method"] == "logistic":
        assert restored["roi_score_description"] == "logistic_score_not_verified_as_calibrated_probability"
    else:
        assert restored["roi_score_description"] == "regression_margin_not_probability"


def test_predict_one_raw_reports_missing_budget_and_rejects_bad_inputs(saved_bundle):
    path, _, _ = saved_bundle
    predictor = predictor_module.BoxOfficePredictor(path)
    result = predictor.predict_one_raw({"runtime_minutes": 100})
    assert result["prediction"]["budget_imputed"] is True
    assert "budget_log1p" in result["missing_features"]
    assert "budget_per_minute" in result["missing_features"]
    with pytest.raises(TypeError):
        predictor.predict_one_raw([{"budget_usd": 100}])
    with pytest.raises(ValueError):
        predictor.predict_one_raw({"budget_usd": -10})
    with pytest.raises(ValueError):
        predictor.predict_one_raw({"budget_usd": 100, "title": "Phim"})


@pytest.mark.parametrize("column", ["budget_usd", "release_month", "genre_count"])
def test_raw_rejects_boolean_numbers(saved_bundle, column):
    path, _, _ = saved_bundle
    predictor = predictor_module.BoxOfficePredictor(path)
    with pytest.raises(ValueError, match="boolean"):
        predictor.predict_one_raw({"budget_usd": 1_000_000, column: True})


def test_zero_config_default_predictor(tmp_path, monkeypatch):
    """Chỉ sao chép ZIP bàn giao; không đụng thư mục model thật."""
    original = predictor_module.BoxOfficePredictor()
    archive = predictor_module.DEFAULT_DELIVERY
    isolated_archive = tmp_path / "deliveries/p04/p04-release-01" / archive.name
    isolated_archive.parent.mkdir(parents=True)
    for source in (archive, archive.with_name(archive.name + ".sha256.json")):
        shutil.copyfile(source, isolated_archive.parent / source.name)
    absent = tmp_path / "src/04_box_office_prediction/artifacts/training/training_plan.joblib"
    monkeypatch.setattr(predictor_module, "DEFAULT_BUNDLE", absent)
    monkeypatch.setattr(predictor_module, "DEFAULT_DELIVERY", isolated_archive)
    predictor = predictor_module.BoxOfficePredictor()
    assert predictor.bundle["bundle_format_version"] == 2
    assert predictor.revenue_pipeline is not None
    movie = {"year": 2009, "budget_usd": 25_000_000, "release_month": 7}
    assert predictor.predict_one_raw(movie) == original.predict_one_raw(movie)
    assert not absent.parent.exists()
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("task", ["revenue", "breakeven", "roi", "blockbuster"])
def test_p09_treeshap_contract(task):
    import shap
    predictor = predictor_module.BoxOfficePredictor()
    tree_model, X, names = predictor.get_tree_explainer_bundle(task=task)
    assert names == list(X.columns) and len(set(names)) == len(names)
    feature_count = (tree_model.n_features_in_ if hasattr(tree_model, "booster_")
                     else len(tree_model.feature_names_))
    assert X.shape[1] == feature_count
    assert np.isfinite(X.to_numpy()).all()
    sample = X.iloc[:3]
    explanation = shap.TreeExplainer(tree_model)(sample)
    margin = (tree_model.predict(sample, raw_score=True) if hasattr(tree_model, "booster_")
              else np.asarray(tree_model.predict(sample, prediction_type="RawFormulaVal")).reshape(-1))
    np.testing.assert_allclose(explanation.values.sum(axis=1) + explanation.base_values,
                               margin, atol=1e-6, rtol=1e-6)


def test_p10_whatif_simulator_fields():
    predictor = predictor_module.BoxOfficePredictor()
    movie = {"year": 2009, "budget_usd": 25_000_000, "runtime_minutes": 115, "release_month": 7}
    res = predictor.predict_one_raw(movie)
    pred = res["prediction"]
    for field in (
        "revenue_usd",
        "predicted_revenue_usd",
        "revenue_usd_p10",
        "revenue_usd_p90",
        "expected_roi_pct",
        "prob_breakeven",
        "high_roi_score",
        "prob_blockbuster",
        "is_blockbuster_pred",
    ):
        assert field in pred, f"Missing required What-If field: {field}"
    if predictor.bundle["bundle_format_version"] == 1:
        assert pred["revenue_usd_p10"] is pred["revenue_usd_p90"] is None
        assert pred["prob_breakeven"] is pred["prob_blockbuster"] is None
        assert pred["uncertainty_status"] == "UNAVAILABLE_IN_LEGACY_BUNDLE"
    else:
        assert pred["revenue_usd"] == pred["predicted_revenue_usd"]
        assert pred["high_roi_score"] == pred["prob_high_roi"]
        assert pred["prob_breakeven"] >= pred["high_roi_score"] >= pred["prob_blockbuster"]
        assert np.isfinite([pred[k] for k in ("revenue_usd", "revenue_usd_p10", "revenue_usd_p90", "expected_roi_pct")]).all()
        assert pred["expected_roi_pct"] == pytest.approx((pred["revenue_usd"] / movie["budget_usd"] - 1) * 100)
        assert pred["revenue_usd_p10"] <= pred["revenue_usd_p90"]
        assert 0.0 <= pred["prob_breakeven"] <= 1.0
        assert 0.0 <= pred["prob_blockbuster"] <= 1.0
    json.dumps(res, allow_nan=False)


def test_current_gbdt_accepts_all_eleven_legacy_p02_columns():
    predictor = predictor_module.BoxOfficePredictor()
    legacy = pd.DataFrame([{
        "budget_log1p": np.log1p(12_000_000), "runtime_minutes": 110.,
        "release_month_sin": 0., "release_month_cos": -1., "is_summer_release": 1,
        "genre_count": 2, "cast_count": 10, "director_count": 1,
        "lead_cast_count": 5, "competition_density_snapshot": 3,
        "budget_per_minute": 12_000_000 / 110,
    }], index=["legacy-film"])
    assert list(legacy) == FEATURES
    original = legacy.copy(deep=True)
    result = predictor.predict(legacy)
    canonical = legacy.rename(columns={"competition_density_snapshot": "competition_density"})
    padded = canonical.reindex(columns=predictor.feature_columns)
    pd.testing.assert_frame_equal(result, predictor.predict(padded))
    pd.testing.assert_frame_equal(legacy, original)
    assert result.index.tolist() == ["legacy-film"]
    assert result.missing_feature_count.iloc[0] == len(predictor.feature_columns) - 11
    assert np.isfinite(result.revenue_usd).all()
    # Cột mở rộng chưa cung cấp vẫn thiếu trước khi được điền theo train.
    assert predictor._prepare_features(legacy).drop(columns=list(canonical)).isna().all().all()
    with pytest.raises(ValueError, match="Chi truyen mot"):
        predictor.predict(legacy.assign(competition_density=99))


def test_numeric_predict_rejects_post_release_columns():
    predictor = predictor_module.BoxOfficePredictor()
    for column in ("revenue", "roi", "rating", "votes", "awards"):
        with pytest.raises(ValueError, match="Cot khong thuoc bundle"):
            predictor.predict({"budget_log1p": np.log1p(1_000_000), column: 1.})


def test_historical_entity_encoder_no_future_leakage():
    import importlib
    ha = importlib.import_module("src.04_box_office_prediction.history_audit")
    p03 = pd.read_parquet("src/03_eda_analytics/outputs/p03_analysis_table.parquet")
    sub = p03[p03["year"] <= 2005].copy()
    res1 = ha.compute_cross_cohort_star_power(sub, ".")
    sub_modified = sub.copy()
    sub_modified.loc[sub_modified["year"] == 2005, "revenue"] *= 100.0
    res2 = ha.compute_cross_cohort_star_power(sub_modified, ".")
    keys_pre_2005 = sub.loc[sub["year"] < 2005, "movie_key"]
    pd.testing.assert_frame_equal(res1.loc[keys_pre_2005], res2.loc[keys_pre_2005])


def test_commit2_predict_raw_uses_saved_feature_builder(tmp_path):
    from sklearn.linear_model import Ridge, LogisticRegression
    preprocessing = importlib.import_module("src.04_box_office_prediction.preprocessing")
    raw = pd.DataFrame({
        "movie_key": range(6), "year": range(1990, 1996), "budget_usd": [100., 120., 150., 200., 250., 300.],
        "runtime_minutes": [100.] * 6, "release_month": [5, 6, 7, 8, 9, 10],
        "genre": ["Drama"] * 6, "director": ["One Director"] * 6, "star": ["One Actor"] * 6,
    })
    target = pd.Series(np.log1p([200., 500., 100., 800., 300., 1000.]))
    cpi = {year: 100. + year - 1990 for year in range(1990, 1997)} | {2024: 200.}
    builder = preprocessing.PreReleaseFeatureBuilder(annual_cpi=cpi).fit(raw, target)
    features = builder.transform(raw)
    revenue = experiments.make_pipeline(Ridge(), scale=True)
    roi = experiments.make_pipeline(LogisticRegression(max_iter=1000), scale=True)
    # Giữ các cột hoàn toàn thiếu để schema của bundle ổn định.
    revenue.set_params(imputer=preprocessing.create_imputer(keep_empty=True))
    roi.set_params(imputer=preprocessing.create_imputer(keep_empty=True))
    revenue.fit(features, target)
    roi.fit(features, [0, 1, 0, 1, 0, 1])
    path = tmp_path / "enriched.joblib"
    joblib.dump({"bundle_format_version": 1, "mode": "retrospective", "feature_builder": builder,
                 "revenue": {"pipeline": revenue, "feature_columns": list(features), "target": "log1p(revenue)"},
                 "roi": {"pipeline": roi, "feature_columns": list(features), "method": "logistic",
                         "score_type": "xac_suat_logistic", "threshold": .5, "budget_log_median": float(features.budget_log1p.median())}}, path)
    predictor = predictor_module.BoxOfficePredictor(path)
    movie = {"year": 1996, "budget_usd": 400., "runtime_minutes": 100., "release_month": 6,
             "genre": "Drama", "director": "One Director", "star": "One Actor"}
    prepared = predictor.prepare_raw_features(movie)
    expected = builder.transform(pd.DataFrame([movie]))
    pd.testing.assert_frame_equal(prepared, expected.astype(float))
    assert prepared.director_prior_films_count.iloc[0] == 6
    assert np.isfinite(predictor.predict_one_raw(movie)["prediction"]["predicted_revenue_usd"])
    with pytest.raises(ValueError, match="hop dong"):
        predictor.predict_raw(dict(movie, revenue=999999.))
    with pytest.raises(ValueError, match="Thieu CPI"):
        predictor.predict_raw(dict(movie, year=2030))
    assert np.isfinite(predictor.predict_raw(dict(movie, year=2030, cpi_multiplier=.9)).predicted_revenue_usd.iloc[0])
