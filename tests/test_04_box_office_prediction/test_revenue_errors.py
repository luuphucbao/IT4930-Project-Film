"""Kiểm tra báo cáo sai số bằng số liệu tổng hợp, không cần dữ liệu P02/P03."""

import importlib

import numpy as np
import pandas as pd
import pytest


errors = importlib.import_module("src.04_box_office_prediction.error_analysis")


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
