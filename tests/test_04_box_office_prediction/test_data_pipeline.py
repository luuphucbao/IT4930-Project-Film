"""Kiểm thử dữ liệu, tiền xử lý và chọn ngưỡng phân loại ROI."""

import importlib

import numpy as np
import pandas as pd
import pytest


threshold_module = importlib.import_module(
    "src.04_box_office_prediction.classification_selection"
)
data_module = importlib.import_module("src.04_box_office_prediction.data")
data_checks = importlib.import_module("src.04_box_office_prediction.data_checks")
preprocessing = importlib.import_module(
    "src.04_box_office_prediction.preprocessing"
)
classification = importlib.import_module(
    "src.04_box_office_prediction.classification"
)
tuning = importlib.import_module("src.04_box_office_prediction.tuning")
feature_importance = importlib.import_module(
    "src.04_box_office_prediction.feature_importance"
)


@pytest.fixture
def raw_feature_movies():
    return pd.DataFrame({
        "movie_key": [1, 2, 3, 4, 5], "year": [1990, 1991, 1991, 1992, 1993],
        "budget": [100.] * 5, "runtime_min": [100.] * 5,
        "release_month": [7., 8., 12., np.nan, 1.],
        "genre": ["Sci-Fi", "Action, Adventure", "Drama", "Comedy", "Mystery"],
        "primary_genre_tmdb": ["Science Fiction", "Action", "Drama", "Comedy", "Mystery"],
        "mpaa": ["PG", "PG-13", "R", None, "G"],
        "director_entities": [("person:1",)] * 5,
        "star_entities": [("person:2",)] * 5,
        "studio_entities": [("studio:one",)] * 5,
        "franchise_entities": [("franchise:one",)] * 5,
        "cpi_multiplier": [2.] * 5,
    }, index=[10, 11, 12, 13, 14])


def test_static_features_use_one_month_convention_and_keep_real_missing(raw_feature_movies):
    frame = preprocessing.enrich_static_features(raw_feature_movies)
    assert frame.loc[10, "release_month_sin"] == pytest.approx(np.sin(2 * np.pi * 7 / 12))
    assert frame.loc[11, "is_summer_release"] == 0  # Tháng 8 không thuộc Hè 5–7.
    assert frame.loc[12, "is_holiday_release"] == 1
    assert frame.loc[13, ["release_month_sin", "release_month_cos", "is_summer_release"]].isna().all()
    assert frame.loc[10, "budget_per_minute"] == pytest.approx(2.)
    assert frame.loc[10, "genre_science_fiction"] == 1
    assert frame.loc[10, "genre_count"] == 1
    assert frame.loc[11, "genre_count"] == 2
    assert len([c for c in frame if c.startswith("genre_") and c not in {"genre_count", "genre_other"}]) == 19
    assert frame.loc[11, "mpaa_pg13"] == 1
    assert "mpaa_missing" not in frame.columns
    assert frame.loc[13, ["mpaa_g_pg", "mpaa_pg13", "mpaa_r", "mpaa_other"]].eq(0).all()
    data_checks.validate_enriched_features(frame)
    biography = raw_feature_movies.iloc[[0]].assign(genre="Biography", primary_genre_tmdb=None)
    extra = preprocessing.enrich_static_features(biography)
    assert extra.genre_count.iloc[0] == 1
    assert extra.genre_other.iloc[0] == 1


def test_cpi_2024_roundtrip_and_unknown_year():
    factors = preprocessing.cpi_multipliers(pd.Series([2001, 2024]), {2001: 177.1, 2024: 314.4})
    assert factors.iloc[0] == pytest.approx(314.4 / 177.1)
    nominal = np.array([1e6, 5e6])
    np.testing.assert_allclose(preprocessing.revenue_to_nominal(preprocessing.revenue_to_real(nominal, factors), factors), nominal)
    with pytest.raises(ValueError, match="Thieu CPI"):
        preprocessing.cpi_multipliers([2030], {2024: 314.4})


def test_HistoricalEntityEncoder_no_future_leakage(raw_feature_movies):
    history = importlib.import_module("src.04_box_office_prediction.history_audit")
    y = pd.Series(np.log1p([200, 400, 800, 300, 1000]), index=raw_feature_movies.index)
    original = history.HistoricalEntityEncoder().fit_transform(raw_feature_movies, y)
    assert {"director_prior_mean_rev_log1p", "star_prior_mean_rev_log1p",
            "star_prior_hit_rate", "studio_prior_mean_rev_log1p",
            "franchise_prior_rev_log1p", "is_franchise_film"}.issubset(original.columns)
    changed = y.copy()
    changed.loc[raw_feature_movies.year.ge(1991)] += 10
    after = history.HistoricalEntityEncoder().fit_transform(raw_feature_movies, changed)
    pd.testing.assert_frame_equal(original.loc[raw_feature_movies.year.le(1991)], after.loc[raw_feature_movies.year.le(1991)])
    missing = y.mask(raw_feature_movies.year.ge(1991))
    without_labels = history.HistoricalEntityEncoder().fit_transform(raw_feature_movies, missing)
    pd.testing.assert_frame_equal(original.loc[raw_feature_movies.year.le(1991)],
                                  without_labels.loc[raw_feature_movies.year.le(1991)], check_exact=True)
    past = raw_feature_movies.year.le(1991)
    without_future = history.HistoricalEntityEncoder().fit_transform(raw_feature_movies.loc[past], y.loc[past])
    pd.testing.assert_frame_equal(original.loc[past], without_future)
    assert original.loc[11, "director_prior_films_count"] == 1
    assert original.loc[12, "director_prior_films_count"] == 1  # Không dùng phim cùng năm.
    assert np.isnan(original.loc[10, "director_prior_mean_rev_log1p"])
    assert original.loc[11, "star_prior_hit_rate"] == 1


def test_history_transform_does_not_learn_validation_targets(raw_feature_movies):
    from sklearn.base import clone
    history = importlib.import_module("src.04_box_office_prediction.history_audit")
    train, valid = raw_feature_movies.iloc[:3], raw_feature_movies.iloc[3:]
    y = pd.Series(np.log1p([100, 200, 300]), index=train.index)
    encoder = clone(history.HistoricalEntityEncoder(smoothing=2.)).fit(train, y)
    before = encoder.transform(valid)
    modified = valid.assign(revenue=1e20, roi=999, revenue_real=1e25)
    pd.testing.assert_frame_equal(before, encoder.transform(modified))
    assert before.director_prior_films_count.tolist() == [3., 3.]
    cold = valid.copy()
    cold["director_entities"] = [("new:director",)] * len(cold)
    assert encoder.transform(cold).director_prior_mean_rev_log1p.isna().all()


@pytest.mark.parametrize("cutoff", [1990, 1991, 1992, 1993])
def test_every_history_stat_is_invariant_to_missing_changed_or_deleted_future(raw_feature_movies, cutoff):
    history = importlib.import_module("src.04_box_office_prediction.history_audit")
    y = pd.Series(np.log1p([200, 400, 800, 300, 1000]), index=raw_feature_movies.index)
    query = raw_feature_movies.year.eq(cutoff)
    future = raw_feature_movies.year.ge(cutoff)
    expected = history.HistoricalEntityEncoder().fit(raw_feature_movies, y).transform(raw_feature_movies.loc[query])
    for mode in ("changed", "missing", "deleted_rows"):
        target = y.copy()
        target.loc[future] = np.arange(int(future.sum())) + 100 if mode == "changed" else np.nan
        frame = raw_feature_movies
        if mode == "deleted_rows" and (~future).any():
            frame, target = frame.loc[~future], target.loc[~future]
        actual = history.HistoricalEntityEncoder().fit(frame, target).transform(raw_feature_movies.loc[query])
        pd.testing.assert_frame_equal(expected, actual, check_exact=True)
    report = history.verify_temporal_invariance(raw_feature_movies, y)
    assert report["passed"] and report["movies_checked"] == len(raw_feature_movies)


def test_release_evidence_fills_only_verified_missing_month_and_keeps_year(tmp_path):
    evidence = tmp_path / "evidence.csv"
    pd.DataFrame({
        "imdb_id": ["tt1", "tt2"], "title": ["Film One", "Film Two"], "director": ["Director One", "Director Two"],
        "release_date": ["1982-11-07", "1988-03-04"], "market": ["United States"] * 2,
        "source_url": ["https://catalog.afi.com/one", "https://catalog.afi.com/two"], "checked_on": ["2026-11-14"] * 2,
    }).to_csv(evidence, index=False)
    frame = pd.DataFrame({"movie_key": [1, 2], "title": ["Film One", "Film Two"], "director": ["Director One", "Director Two"],
                          "year": [1982, 1987], "release_month": [np.nan, np.nan], "release_country": ["Japan", "United States"]})
    movies = pd.DataFrame({"movie_key": [1, 2], "imdb_id": ["tt1", "tt2"]})
    result, audit = data_module.apply_release_date_evidence(frame, movies, evidence)
    assert result.release_month.iloc[0] == 11
    assert result.release_month_market_proxy.iloc[0] == 1
    assert np.isnan(result.release_month.iloc[1])  # Không ghép năm 1988 sang năm 1987.
    pd.testing.assert_series_equal(frame.year, result.year)
    assert len(audit["applied"]) == 1 and len(audit["rejected"]) == 1
    observed = frame.copy()
    observed.loc[0, "release_month"] = 10
    assert data_module.apply_release_date_evidence(observed, movies, evidence)[0].release_month.iloc[0] == 10


def test_builder_serialization_pipeline_and_target_exclusion(raw_feature_movies, tmp_path):
    import joblib
    from sklearn.base import clone
    from sklearn.linear_model import Ridge, LogisticRegression

    target = pd.Series(np.log1p([200, 300, 500, 400, 600]), index=raw_feature_movies.index)
    experiments = importlib.import_module("src.04_box_office_prediction.experiments")
    pipeline = clone(experiments.make_enriched_pipeline(Ridge(), feature_parameters={}))
    pipeline.fit(raw_feature_movies, target)
    path = tmp_path / "features.joblib"
    joblib.dump(pipeline, path)
    expected = pipeline.predict(raw_feature_movies)
    np.testing.assert_allclose(joblib.load(path).predict(raw_feature_movies.assign(revenue=1e30)), expected)
    features = pipeline["features"].transform(raw_feature_movies)
    assert set(features.columns).isdisjoint({"revenue", "revenue_real", "roi", "budget", "year"})
    with pytest.raises(ValueError, match="y_reg"):
        experiments.make_enriched_pipeline(LogisticRegression(), feature_parameters={})


def test_builder_raw_names_and_competition_exclude_self():
    builder = preprocessing.PreReleaseFeatureBuilder(
        entity_aliases={"actor one": "person:1"}, ambiguous_names={"same name"},
        release_calendar=[{"movie_key": 1, "year": 2000, "release_month": 6}, {"movie_key": 2, "year": 2000, "release_month": 6}],
    )
    raw = pd.DataFrame({"movie_key": [1, 9], "year": [2000, 2000], "release_month": [6, 6], "star": ["Actor One", "Same Name"]})
    prepared = builder.prepare_records(raw)
    assert prepared.star_entities.tolist() == [("person:1",), ()]
    assert prepared.competition_density.tolist() == [1., 2.]


def test_source_metadata_joins_gold_and_rejects_bad_franchise_ids(tmp_path):
    gold = tmp_path / "data/03_gold"
    gold.mkdir(parents=True)
    tables = {
        "dim_movie": pd.DataFrame({"movie_key": [1, 2], "title": ["Movie One", "Another"], "release_year": [1980, 1981], "release_date": pd.to_datetime(["1980-01-01", "1981-01-01"]), "original_language": ["en", "en"], "runtime": [90., 80.], "catalog_source": ["movielens_archive"] * 2, "collection_id": [np.nan, np.nan]}),
        "dim_genre": pd.DataFrame({"genre_key": [12, 14], "genre_name": ["Adventure", "Fantasy"]}),
        "bridge_movie_genre": pd.DataFrame({"movie_key": [1, 1], "genre_key": [12, 14]}),
        "dim_person": pd.DataFrame({"person_key": [7, 8, 9], "person_name": ["Unique Person", "Same Name", "Same Name"]}),
        "bridge_movie_person": pd.DataFrame({"movie_key": [1, 1], "person_key": [7, 7], "credit_type": ["crew", "cast"], "job": ["Director", ""], "credit_order": [0, 0]}),
        "dim_franchise": pd.DataFrame({"franchise_key": [1], "franchise_name": ["Series One"]}),
    }
    for name, table in tables.items():
        table.to_parquet(gold / f"{name}.parquet", index=False)
    cpi = tmp_path / "src/03_eda_analytics/config.py"
    cpi.parent.mkdir(parents=True)
    cpi.write_text("BASE_CPI_YEAR = 2001\nCPI_U = {1980: 82.4, 2001: 177.1, 2024: 314.4}\n", encoding="utf-8")
    silver = tmp_path / "data/02_silver/silver_franchise_movie.parquet"
    silver.parent.mkdir(parents=True)
    pd.DataFrame({"tmdb_id": [1], "title_source": ["Wrong Movie"], "release_year": [1980], "franchise_name": ["Bad Series"]}).to_parquet(silver)
    frame = pd.DataFrame({"movie_key": [1], "year": [1980], "title": ["Movie One"], "budget": [100.], "budget_real": [100 * 177.1 / 82.4], "release_month": [7.], "director": ["Unique Person"], "star": ["Same Name"], "genre": ["Adventure"], "primary_genre_tmdb": ["Adventure"]})
    frame["franchise_key"] = 1  # A fact FK alone is not verified membership.
    raw, parameters, provenance = data_module.attach_source_metadata(frame, input_root=tmp_path, p02_run=tmp_path / "p02")
    assert raw.director_entities.iloc[0] == ("person:7",)
    assert raw.star_entities.iloc[0] == ("person:7",)  # Gold ID giữ, tên trùng bị loại.
    assert raw.franchise_entities.iloc[0] == ()
    assert raw.runtime_minutes.iloc[0] == 90
    assert raw.cpi_multiplier.iloc[0] == pytest.approx(314.4 / 82.4)
    assert provenance["unverified_franchise_keys_ignored"] == 1
    assert provenance["silver_franchise_rows_unmatched_or_ambiguous"] == 1
    assert provenance["ambiguous_person_names"] == 1
    features = preprocessing.enrich_static_features(raw, annual_cpi=parameters["annual_cpi"])
    assert features.genre_count.iloc[0] == 2


def test_matching_or_missing_p02_budgets_are_allowed():
    frame = pd.DataFrame({"movie_key": [1, 2], "budget": [100.0, 200.0],
                          "budget_log1p": [np.log1p(100), np.nan]})
    data_checks.validate_candidate_budgets(frame)


def test_conflicting_budget_is_rejected_with_movie_key():
    frame = pd.DataFrame({"movie_key": [9], "budget": [100.0],
                          "budget_log1p": [np.log1p(300)]})
    with pytest.raises(ValueError, match="khong khop.*9"):
        data_checks.validate_candidate_budgets(frame)


@pytest.mark.parametrize("budget,feature", [(0.0, 0.0), (np.nan, 0.0), (1.0, np.inf)])
def test_invalid_budget_rejected(budget, feature):
    frame = pd.DataFrame({"movie_key": [1], "budget": [budget], "budget_log1p": [feature]})
    with pytest.raises(ValueError, match="Ngan sach"):
        data_checks.validate_candidate_budgets(frame)


def test_fitted_regression_permutation_importance():
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    rng = np.random.default_rng(2026)
    features = pd.DataFrame({
        "signal": rng.normal(size=160),
        "noise": rng.normal(size=160),
    })
    target = pd.Series(3 * features["signal"] + rng.normal(0, 0.01, 160))
    model = make_pipeline(StandardScaler(), Ridge(alpha=0.01))
    model.fit(features.iloc[:100], target.iloc[:100])
    coefficients_before = model[-1].coef_.copy()
    X_valid, y_valid = features.iloc[100:], target.iloc[100:]

    result = feature_importance.regression_permutation_importance(
        model, X_valid, y_valid, n_repeats=10, random_state=42
    )
    repeated = feature_importance.regression_permutation_importance(
        model, X_valid, y_valid, n_repeats=10, random_state=42
    )
    pd.testing.assert_frame_equal(result, repeated)
    assert result.iloc[0]["feature"] == "signal"
    assert result.iloc[0]["importance_mean"] > 1.0
    assert abs(result.iloc[1]["importance_mean"]) < 0.01
    np.testing.assert_array_equal(coefficients_before, model[-1].coef_)
    with pytest.raises(ValueError, match="Chi muc"):
        feature_importance.regression_permutation_importance(
            model, X_valid, y_valid.reset_index(drop=True)
        )


@pytest.fixture
def sample_data():
    """Tạo dữ liệu giả có thứ tự thời gian."""
    rng = np.random.default_rng(42)
    n_train = 120
    n_valid = 40
    train_index = pd.RangeIndex(n_train)
    valid_index = pd.RangeIndex(n_train, n_train + n_valid)

    X_train = pd.DataFrame(
        {
            "budget": rng.normal(size=n_train),
            "runtime": rng.normal(size=n_train),
        },
        index=train_index,
    )
    X_valid = pd.DataFrame(
        {
            "budget": rng.normal(size=n_valid),
            "runtime": rng.normal(size=n_valid),
        },
        index=valid_index,
    )
    y_train = pd.Series(
        np.tile([0, 1], n_train // 2), index=train_index, name="high_roi"
    )
    y_valid = pd.Series(
        np.tile([0, 1], n_valid // 2), index=valid_index, name="high_roi"
    )
    metadata = pd.DataFrame(
        {"year": [1996] * 60 + [1999] * 60}, index=train_index
    )
    return X_train, y_train, metadata, X_valid, y_valid


def test_threshold_does_not_depend_on_outer_validation_labels(sample_data):
    """Đổi nhãn validation bên ngoài không được đổi ngưỡng đã chọn."""
    X_train, y_train, metadata, X_valid, y_valid = sample_data

    threshold_1, scores_1, _ = threshold_module.evaluate_thresholds(
        X_train, y_train, metadata, X_valid, y_valid
    )
    threshold_2, scores_2, _ = threshold_module.evaluate_thresholds(
        X_train, y_train, metadata, X_valid, 1 - y_valid
    )

    assert threshold_1 == threshold_2
    pd.testing.assert_frame_equal(scores_1, scores_2)


def test_rejects_misaligned_training_indexes(sample_data):
    """Dừng nếu chỉ mục đặc trưng và nhãn train không khớp."""
    X_train, y_train, metadata, X_valid, y_valid = sample_data
    shuffled_labels = y_train.iloc[::-1]

    with pytest.raises(ValueError, match="Chi muc"):
        threshold_module.evaluate_thresholds(
            X_train, shuffled_labels, metadata, X_valid, y_valid
        )


@pytest.fixture
def split_sample():
    """Dữ liệu giả bao gồm các năm ở biên của ba tập."""
    index = pd.Index([10, 11, 12, 13, 14, 15])
    X = pd.DataFrame({"budget_log1p": [10., 11., 12., 13., 14., 15.]}, index=index)
    y = pd.Series([14., 15., 16., 17., 18., 19.], index=index)
    metadata = pd.DataFrame(
        {
            "movie_key": [101, 102, 103, 104, 105, 106],
            "year": [1999, 2001, 2002, 2009, 2010, 2025],
        },
        index=index,
    )
    return X, y, metadata


def split_data(X, y, metadata):
    return data_module.split_regression_data(
        X,
        y,
        metadata,
        train_end_year=2001,
        validation_end_year=2009,
        test_end_year=2025,
    )


def test_split_follows_year_boundaries(split_sample):
    X, y, metadata = split_sample
    splits = split_data(X, y, metadata)

    assert splits["train"]["metadata"]["movie_key"].tolist() == [101, 102]
    assert splits["validation"]["metadata"]["movie_key"].tolist() == [103, 104]
    assert splits["test"]["metadata"]["movie_key"].tolist() == [105, 106]


def test_split_rejects_misaligned_indexes(split_sample):
    X, y, metadata = split_sample
    with pytest.raises(ValueError, match="Chi muc"):
        split_data(X, y.iloc[::-1], metadata)


def test_split_rejects_year_after_test_end(split_sample):
    X, y, metadata = split_sample
    metadata.loc[15, "year"] = 2026
    with pytest.raises(ValueError, match="Nam bi thieu"):
        split_data(X, y, metadata)


def test_imputer_uses_train_median_for_validation():
    """Validation dùng trung vị train và mặc định không sinh cột missingindicator_*."""
    train = pd.DataFrame({"budget": [2.0, np.nan, 6.0]})
    validation = pd.DataFrame({"budget": [np.nan, 1000.0]})

    imputer = preprocessing.create_imputer()
    imputer.fit(train)
    transformed = imputer.transform(validation)

    np.testing.assert_allclose(imputer.statistics_, [4.0])
    np.testing.assert_allclose(transformed, [[4.0], [1000.0]])

    with_indicator = preprocessing.create_imputer(add_indicator=True).fit(train)
    np.testing.assert_allclose(with_indicator.transform(validation), [[4.0, 1.0], [1000.0, 0.0]])


def test_roi_label_includes_threshold_and_preserves_index():
    """ROI bằng 2,5 thuộc lớp cao; thứ tự phim được giữ nguyên."""
    frame = pd.DataFrame(
        {"budget": [100.0, 100.0, 100.0], "revenue": [349.0, 350.0, 351.0]},
        index=[42, 10, 77],
    )

    labels = classification.create_high_roi_labels(frame)

    assert labels.tolist() == [0, 1, 1]
    assert labels.index.tolist() == [42, 10, 77]


@pytest.mark.parametrize(
    "budget,revenue",
    [(0.0, 100.0), (-1.0, 100.0), (np.nan, 100.0), (100.0, 0.0), (100.0, np.inf)],
)
def test_roi_label_rejects_invalid_financial_values(budget, revenue):
    """Không tạo nhãn từ ngân sách hay doanh thu không hợp lệ."""
    frame = pd.DataFrame({"budget": [budget], "revenue": [revenue]})

    with pytest.raises(ValueError):
        classification.create_high_roi_labels(frame)


def test_model_comparison_rejects_misaligned_labels(sample_data):
    """So sánh mô hình không được ghép nhãn sai thứ tự."""
    X_train, y_train, metadata, X_valid, y_valid = sample_data
    y_reg_train = pd.Series(10.0, index=X_train.index)
    y_reg_valid = pd.Series(11.0, index=X_valid.index)

    with pytest.raises(ValueError, match="Chi muc"):
        tuning.compare_tuned_models(
            X_train, y_reg_train, y_train.iloc[::-1], metadata,
            X_valid, y_reg_valid, y_valid, n_trials=1,
        )


def test_model_comparison_evaluates_explicit_synthetic_test():
    """Chỉ đánh giá test khi được truyền rõ ràng, với lựa chọn cố định."""
    index = pd.RangeIndex(120)
    X = pd.DataFrame({"budget": np.tile([1., 2.], 60)}, index=index)
    y_reg = pd.Series(np.tile([2., 3.], 60), index=index)
    y_class = pd.Series(np.tile([0, 1], 60), index=index)
    train_index = index[:80]
    valid_index = index[80:100]
    test_index = index[100:]
    metadata = pd.DataFrame(
        {"year": [1990] * 20 + [1993] * 20 + [1997] * 20 + [2000] * 20},
        index=train_index,
    )
    ranking, _, _, validation, test = tuning.compare_tuned_models(
        X.loc[train_index], y_reg.loc[train_index], y_class.loc[train_index],
        metadata, X.loc[valid_index], y_reg.loc[valid_index], y_class.loc[valid_index],
        n_trials=1, regression_choice="huber",
        test_data=(X.loc[test_index], y_reg.loc[test_index], y_class.loc[test_index]),
    )
    assert len(ranking) == 7
    assert validation["regression_model"] == test["regression_model"] == "huber"
    assert validation["threshold"] == test["threshold"]
    assert test["tn"] + test["fp"] + test["fn"] + test["tp"] == len(test_index)


def test_model_comparison_rejects_overlapping_train_and_validation(sample_data):
    X_train, y_train, metadata, _, _ = sample_data
    y_reg_train = pd.Series(10.0, index=X_train.index)
    overlap = X_train.index[:10]

    with pytest.raises(ValueError, match="trung nhau"):
        tuning.compare_tuned_models(
            X_train, y_reg_train, y_train, metadata,
            X_train.loc[overlap], y_reg_train.loc[overlap], y_train.loc[overlap],
            n_trials=1,
        )


def test_unknown_franchise_is_not_a_negative_label(raw_feature_movies):
    builder = preprocessing.PreReleaseFeatureBuilder().fit(raw_feature_movies, np.log1p([100, 200, 300, 400, 500]))
    movie = raw_feature_movies.iloc[[-1]].copy()
    movie["franchise_entities"] = [()]
    movie["franchise_known"] = 0
    unknown = builder.transform(movie)
    assert np.isnan(unknown.is_franchise_film.iloc[0])
    assert np.isnan(unknown.franchise_prior_films_count.iloc[0])
    movie["franchise_known"] = 1
    confirmed_absent = builder.transform(movie)
    assert confirmed_absent.is_franchise_film.iloc[0] == 0


def test_enrich_mpaa_from_omdb_fills_missing_without_overwriting(tmp_path):
    enrichment = tmp_path / "silver_movie_enrichment.parquet"
    pd.DataFrame({
        "imdb_id": ["tt0000001", "tt0000002", "tt0000003", "tt0000004", "tt0000005"],
        "rated": ["PG-13", "M/PG", "Approved", "Not Rated", "R"],
    }).to_parquet(enrichment)
    movies = pd.DataFrame({
        "movie_key": [1, 2, 3, 4, 5],
        "imdb_id": ["tt0000001", "tt0000002", "tt0000003", "tt0000004", "tt0000005"],
    })
    frame = pd.DataFrame({
        "movie_key": [1, 2, 3, 4, 5],
        "mpaa": [None, "", np.nan, None, "PG"],
    })
    filled, audit = data_module.enrich_mpaa_from_omdb(frame, movies, enrichment)
    assert filled.iloc[0] == "PG-13"
    assert filled.iloc[1] == "PG"
    assert filled.iloc[2] == "Other"
    assert pd.isna(filled.iloc[3])
    assert filled.iloc[4] == "PG"  # Existing value must never be overwritten
    assert audit["missing_before"] == 4
    assert audit["filled_rows"] == 3
    assert audit["missing_after"] == 1


def test_p04_sparse_profile_has_no_missingness_bias_on_mpaa():
    """Chống tái phát: sparse profile phát hành không chứa mpaa_missing/missingindicator_* và ổn định khi điền PG-13."""
    predictor_mod = importlib.import_module("src.04_box_office_prediction.predictor")
    sparse = predictor_mod.BoxOfficePredictor().for_input_profile("sparse")
    assert "mpaa_missing" not in sparse.bundle["feature_columns"]
    assert not any(
        str(col).startswith("missingindicator_")
        for col in sparse.bundle["transformed_feature_names"]
    )
    base_rev = sparse.predict_one_raw({
        "year": 2026, "budget_usd": 150e6, "release_month": 7, "genre": "Science Fiction",
    })["prediction"]["revenue_usd"]
    pg13_rev = sparse.predict_one_raw({
        "year": 2026, "budget_usd": 150e6, "release_month": 7, "genre": "Science Fiction", "mpaa": "PG-13",
    })["prediction"]["revenue_usd"]
    ratio = pg13_rev / base_rev
    assert 0.75 <= ratio <= 1.25, f"MPAA PG-13 sensitivity out of bounds: ratio={ratio:.3f}"
