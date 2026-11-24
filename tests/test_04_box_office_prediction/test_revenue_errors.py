"""Kiểm tra báo cáo sai số bằng số liệu tổng hợp, không cần dữ liệu P02/P03."""

import importlib

import numpy as np
import pandas as pd
import pytest


errors = importlib.import_module("src.04_box_office_prediction.error_analysis")
experiments = importlib.import_module("src.04_box_office_prediction.experiments")


def test_revenue_fold_comparison_uses_earlier_years_and_correct_metrics():
    from sklearn.dummy import DummyRegressor

    index = pd.Index([10, 11, 12, 13, 14, 15])
    features = pd.DataFrame({"budget_log1p": [1, 2, 3, 4, 5, 6]}, index=index)
    target = pd.Series(np.log1p([1., 3., 5., 7., 9., 11.]), index=index)
    metadata = pd.DataFrame({"year": [1990, 1990, 1991, 1992, 1993, 1994]}, index=index)
    periods = ((1990, 1991, 1992), (1992, 1993, 1994))
    models = {"dummy": DummyRegressor(strategy="mean")}
    folds, summary = experiments.compare_revenue_train_folds(
        features, target, metadata, models, periods=periods,
    )
    assert folds["n_fit"].tolist() == [2, 4]
    assert folds["n_check"].tolist() == [2, 2]
    prediction = target.iloc[:2].mean()
    assert folds.loc[0, "rmse_log"] == pytest.approx(
        np.sqrt(np.mean((target.iloc[2:4] - prediction) ** 2))
    )
    assert folds.loc[0, "mae_usd"] == pytest.approx(
        np.mean(np.abs(np.expm1(target.iloc[2:4]) - np.expm1(prediction)))
    )
    assert summary.loc[0, "rmse_log"] == pytest.approx(folds["rmse_log"].mean())
    modified = target.copy()
    modified.iloc[4:] = 100.0
    updated, _ = experiments.compare_revenue_train_folds(
        features, modified, metadata, models, periods=periods,
    )
    assert updated.loc[0, "rmse_log"] == pytest.approx(folds.loc[0, "rmse_log"])


def test_revenue_fold_comparison_rejects_late_or_overlapping_periods():
    from sklearn.dummy import DummyRegressor

    features = pd.DataFrame({"x": [1., 2., 3.]})
    target = pd.Series([1., 2., 3.])
    metadata = pd.DataFrame({"year": [1990, 1991, 2002]})
    models = {"dummy": DummyRegressor()}
    with pytest.raises(ValueError, match="pham vi train"):
        experiments.compare_revenue_train_folds(features, target, metadata, models)
    metadata.loc[2, "year"] = 1992
    with pytest.raises(ValueError, match="fold khong hop le"):
        experiments.compare_revenue_train_folds(
            features, target, metadata, models,
            periods=((1990, 1991, 1992), (1990, 1992, 1992)),
        )


class StubPredictor:
    def predict(self, frame):
        predicted = np.array([50.0, 300.0, 50.0])[: len(frame)]
        return pd.DataFrame({
            "predicted_revenue_usd": predicted,
            "predicted_log_revenue": np.log1p(predicted),
            "missing_feature_count": [0, 0, 1][: len(frame)],
        }, index=frame.index)


def make_inputs():
    index = pd.Index([4, 7, 9])
    features = pd.DataFrame({
        "budget_log1p": np.log1p([9_000_000, 10_000_000, 50_000_000]),
    }, index=index)
    actual_log = pd.Series(np.log1p([100.0, 200.0, 100.0]), index=index)
    metadata = pd.DataFrame({
        "movie_key": [11, 12, 13], "title": ["A", "B", "C"],
        "year": [2002, 2003, 2003],
    }, index=index)
    return features, actual_log, metadata


def test_revenue_error_values_and_budget_boundaries():
    features, target, metadata = make_inputs()
    table = errors.revenue_error_table(StubPredictor(), features, target, metadata)
    assert table["movie_key"].tolist() == [11, 12, 13]
    assert table["budget_group"].tolist() == ["duoi_10_trieu", "10_den_50_trieu", "tren_50_trieu"]
    np.testing.assert_allclose(table["error_usd"], [-50, 100, -50])
    np.testing.assert_allclose(table["absolute_percentage_error"], [50, 50, 50])
    summary = errors.summarize_revenue_errors(table)
    assert summary["count"] == 3
    assert summary["mae_usd"] == pytest.approx(200 / 3)
    table.loc[table.index[0], "absolute_percentage_error"] = 200
    summary_with_outlier = errors.summarize_revenue_errors(table)
    assert summary_with_outlier["mean_absolute_percentage_error"] == pytest.approx(100)
    assert summary_with_outlier["median_absolute_percentage_error"] == pytest.approx(50)
    assert summary["median_absolute_error_usd"] == pytest.approx(50)
    assert summary["median_absolute_percentage_error"] == pytest.approx(50)
    assert summary["within_50_percent_fraction"] == pytest.approx(1)


def test_misaligned_or_invalid_targets_are_rejected():
    features, target, metadata = make_inputs()
    with pytest.raises(ValueError, match="Chi muc"):
        errors.revenue_error_table(StubPredictor(), features, target.iloc[::-1], metadata)
    target.iloc[0] = 0
    with pytest.raises(ValueError, match="duong"):
        errors.revenue_error_table(StubPredictor(), features, target, metadata)


def test_report_does_not_overwrite_existing_directory(tmp_path):
    with pytest.raises(FileExistsError, match="khong ghi de"):
        errors.write_revenue_validation_report(tmp_path)


def test_budget_response_holds_other_inputs_fixed_and_never_uses_targets():
    class ScenarioPredictor:
        def predict_raw(self, frame):
            self.frame = frame.copy()
            return pd.DataFrame({"predicted_revenue_usd": frame["budget_usd"] * 2})

    predictor = ScenarioPredictor()
    response, profile = errors.budget_response_example(predictor)
    assert len(response) == 100
    assert response["budget_usd"].iloc[0] == 5_000_000
    assert response["budget_usd"].iloc[-1] == 100_000_000
    np.testing.assert_allclose(response["predicted_revenue_usd"], response["budget_usd"] * 2)
    for key, value in profile.items():
        if value is None:
            assert predictor.frame[key].isna().all()
        else:
            assert predictor.frame[key].eq(value).all()
    assert set(predictor.frame) == set(profile) | {"budget_usd"}


def test_silver_metadata_requires_consistent_movie_identity(tmp_path, monkeypatch):
    study = importlib.import_module("src.04_box_office_prediction.data")
    ids = [10, 20, 30, 40]
    silver = tmp_path / "data/02_silver"
    silver.mkdir(parents=True)
    gold = tmp_path / "gold.parquet"
    pd.DataFrame({"movie_key": ids, "imdb_id": ["tt1", "tt2", "tt3", None]}).to_parquet(gold)
    config = importlib.import_module("src.04_box_office_prediction.config")
    monkeypatch.setattr(config, "gold_table_paths", lambda _: {"dim_movie": gold})
    metadata = pd.DataFrame({"movie_key": ids, "year": 2000, "title": ["A", "B", "C", "D"]}, index=[7, 4, 2, 19])
    pd.DataFrame({"tmdb_id": ids, "release_year": [2000, 2001, 2000, 2000],
                  "imdb_id": ["tt1", "tt2", "ttX", None], "movie_title": ["A", "B", "C", "d"]}).to_parquet(silver / "silver_movie.parquet")
    for name, field in (("company", "company_id"), ("country", "country_code"), ("language", "language_code")):
        pd.DataFrame({"tmdb_id": ids, field: [11, 12, 13, 14]}).to_parquet(silver / f"silver_movie_{name}.parquet")
    result = study.verified_production_metadata(metadata[["movie_key"]], metadata, tmp_path)
    assert result.index.equals(metadata.index)
    assert result.supported.tolist() == [True, False, False, True]

def test_studio_roi_history_excludes_same_year_future_and_deleted_labels():
    encoder_module = importlib.import_module("src.04_box_office_prediction.history_audit")
    encoder = encoder_module.StudioPerformanceEncoder
    films = pd.DataFrame({
        "movie_key": [1, 2, 3, 4, 5], "year": [1990, 1991, 1991, 1993, 2000],
        "budget": [100.] * 5, "budget_real_log1p": np.log1p([150.] * 5),
        "studio_entities": [("studioid:1",)]*5, "genres": [("action",)]*5,
    }, index=[8, 12, 13, 19, 25])
    y = pd.Series(np.log1p([100., 200., 350., 500., 1000.]), index=films.index)
    query = films.loc[[19]]
    original = encoder(smoothing=1).fit(films, y).transform(query)
    assert original.studio_history_available.iloc[0] == 1
    assert original.studio_genre_history_available.iloc[0] == 1
    # Exact ROI boundaries must classify 200/100 and 350/100 as hits.
    assert original.studio_high_roi_prior.iloc[0] == pytest.approx(2/3)
    assert original.studio_blockbuster_prior.iloc[0] == pytest.approx(1/3)
    for mode in ("changed", "missing", "removed"):
        early = films.year.lt(1993)
        fy = y.copy()
        fy.loc[~early] = fy.loc[~early]+10 if mode=="changed" else np.nan
        fit = films.loc[early] if mode=="removed" else films
        target = y.loc[early] if mode=="removed" else fy
        pd.testing.assert_frame_equal(encoder(smoothing=1).fit(fit, target).transform(query), original)
    unknown = query.copy()
    unknown["studio_entities"] = [("new studio",)]
    result = encoder().fit(films, y).transform(unknown)
    assert result.studio_history_available.iloc[0] == 0
    assert result.studio_roi_prior.isna().all()
    with pytest.raises(ValueError, match="Nam phat hanh"):
        encoder().fit(films, y).transform(query.assign(year=2001))
