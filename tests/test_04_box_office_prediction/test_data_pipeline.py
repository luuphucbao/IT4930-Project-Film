"""Kiểm thử dữ liệu, tiền xử lý và chọn ngưỡng phân loại ROI."""

import importlib

import numpy as np
import pandas as pd
import pytest


threshold_module = importlib.import_module(
    "src.04_box_office_prediction.classification_threshold"
)
data_module = importlib.import_module("src.04_box_office_prediction.data")
preprocessing = importlib.import_module(
    "src.04_box_office_prediction.preprocessing"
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
