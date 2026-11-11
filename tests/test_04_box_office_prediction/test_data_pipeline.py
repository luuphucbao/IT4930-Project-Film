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
    """Validation dùng trung vị train và có cột báo thiếu."""
    train = pd.DataFrame({"budget": [2.0, np.nan, 6.0]})
    validation = pd.DataFrame({"budget": [np.nan, 1000.0]})

    imputer = preprocessing.create_imputer()
    imputer.fit(train)
    transformed = imputer.transform(validation)

    np.testing.assert_allclose(imputer.statistics_, [4.0])
    np.testing.assert_allclose(transformed, [[4.0, 1.0], [1000.0, 0.0]])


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
