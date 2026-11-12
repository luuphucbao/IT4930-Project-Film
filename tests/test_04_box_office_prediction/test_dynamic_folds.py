"""Kiem tra fold co the cau hinh theo snapshot, khong dung validation de chon."""

import importlib

import numpy as np
import pandas as pd
import pytest

config = importlib.import_module("src.04_box_office_prediction.config")
experiments = importlib.import_module("src.04_box_office_prediction.experiments")
tuning = importlib.import_module("src.04_box_office_prediction.tuning")
history = importlib.import_module("src.04_box_office_prediction.history_audit")


def _study_data():
    years = np.repeat(np.arange(2011, 2021), 6)
    index = pd.Index(range(len(years)))
    labels = pd.Series(np.tile([0, 1, 0, 1, 0, 1], 10), index=index)
    features = pd.DataFrame({
        "budget_log1p": np.log1p(1_000_000 + np.arange(len(index)) * 1000),
        "competition_density_snapshot": np.arange(len(index)) % 4,
        "feature": np.arange(len(index)) / 10,
    }, index=index)
    revenue = pd.Series(np.log1p(2_000_000 + labels * 4_000_000), index=index)
    metadata = pd.DataFrame({"year": years, "movie_key": index}, index=index)
    valid_index = pd.Index(range(100, 112))
    x_valid = pd.DataFrame({
        "budget_log1p": np.log1p(1_000_000 + np.arange(12) * 1000),
        "competition_density_snapshot": np.arange(12) % 4,
        "feature": np.arange(12) / 10,
    }, index=valid_index)
    valid_labels = pd.Series([0, 1] * 6, index=valid_index)
    valid_revenue = pd.Series(np.log1p(2_000_000 + valid_labels * 4_000_000), index=valid_index)
    valid_metadata = pd.DataFrame({"year": [2021] * 6 + [2022] * 6,
                                   "movie_key": valid_index}, index=valid_index)
    return (features, revenue, labels, metadata, x_valid, valid_revenue,
            valid_labels, valid_metadata, None)


def _configure(monkeypatch, data):
    monkeypatch.setattr(config, "TRAIN_END_YEAR", 2020)
    monkeypatch.setattr(config, "FOLD_PERIODS", ((2012, 2013, 2014),
                                                (2014, 2015, 2016),
                                                (2016, 2017, 2020)))
    monkeypatch.setattr(experiments, "load_retrospective_study_data", lambda: data)


def test_new_snapshot_uses_same_new_folds_for_both_tasks(monkeypatch):
    data = _study_data()
    _configure(monkeypatch, data)
    result = experiments.run_retrospective_training_plan()
    expected = ["2013-2014", "2015-2016", "2017-2020"]
    assert result["regression_folds"]["giai_doan"].tolist() == expected
    assert result["roi_folds"]["giai_doan"].unique().tolist() == expected
    assert result["sample_counts"] == {"train": 60, "validation": 12}

    changed = list(data)
    changed[4] = data[4].copy()
    changed[4]["feature"] = 999.0
    changed[6] = 1 - data[6]
    monkeypatch.setattr(experiments, "load_retrospective_study_data", lambda: tuple(changed))
    second = experiments.run_retrospective_training_plan()
    assert second["roi_method"] == result["roi_method"]
    assert second["roi_threshold"] == result["roi_threshold"]
    pd.testing.assert_frame_equal(second["roi_folds"], result["roi_folds"])
    pd.testing.assert_frame_equal(second["regression_folds"], result["regression_folds"])


def test_rejects_empty_and_single_class_folds(monkeypatch):
    data = _study_data()
    _configure(monkeypatch, data)
    monkeypatch.setattr(config, "FOLD_PERIODS", ((2012, 2013, 2014), (2014, 2015, 2016),
                                                (2016, 2017, 2019), (2019, 2020, 2020)))
    sparse = list(data)
    train_years = sparse[3]["year"]
    keep = train_years.ne(2020)
    for i in range(4):
        sparse[i] = sparse[i].loc[keep]
    monkeypatch.setattr(experiments, "load_retrospective_study_data", lambda: tuple(sparse))
    with pytest.raises(ValueError, match="Khong du du lieu"):
        experiments.run_retrospective_training_plan()

    _configure(monkeypatch, data)
    one_class = list(data)
    one_class[2] = data[2].copy()
    one_class[2].loc[data[3]["year"].between(2013, 2014)] = 0
    monkeypatch.setattr(experiments, "load_retrospective_study_data", lambda: tuple(one_class))
    with pytest.raises(ValueError, match="hai lop"):
        experiments.run_retrospective_training_plan()


def test_rejects_overlapping_fold_periods(monkeypatch):
    _configure(monkeypatch, _study_data())
    monkeypatch.setattr(config, "FOLD_PERIODS", ((2012, 2013, 2015), (2014, 2015, 2016)))
    with pytest.raises(ValueError, match="khong chong lan"):
        experiments.run_retrospective_training_plan()


@pytest.fixture
def new_periods(monkeypatch):
    periods = ((2012, 2013, 2014), (2014, 2015, 2016), (2016, 2017, 2020))
    monkeypatch.setattr(config, "FOLD_PERIODS", periods)
    monkeypatch.setattr(config, "TRAIN_END_YEAR", 2020)
    return periods


def test_tuning_fold_masks_use_new_cutoff_and_reject_future(new_periods):
    years = pd.Series(np.repeat(np.arange(2011, 2021), 2))
    folds = tuning._configured_folds(years)
    assert [int(mask.sum()) for _, mask in folds] == [4, 4, 8]
    for (cutoff, start, stop), (fit, check) in zip(new_periods, folds):
        assert years.loc[fit].max() <= cutoff < start
        assert years.loc[check].between(start, stop).all()
        assert not (fit & check).any()
    with pytest.raises(ValueError, match="khong vuot 2020"):
        tuning._configured_folds(pd.concat([years, pd.Series([2021])], ignore_index=True))
    with pytest.raises(ValueError, match="Tap rong"):
        tuning._configured_folds(years.loc[years.lt(2017)])


def test_prior_power_uses_new_folds_and_chronological_cutoffs(new_periods, monkeypatch):
    years = np.repeat(np.arange(2011, 2021), 2)
    train_index = pd.Index(range(len(years)))
    valid_index = pd.Index(range(100, 104))
    X_train = pd.DataFrame({"x": np.arange(len(years))}, index=train_index)
    y_train = pd.Series(np.arange(len(years)) / 2, index=train_index)
    meta_train = pd.DataFrame({"year": years, "movie_key": train_index}, index=train_index)
    X_valid = pd.DataFrame({"x": [21, 22, 23, 24]}, index=valid_index)
    y_valid = pd.Series([10., 11., 12., 13.], index=valid_index)
    meta_valid = pd.DataFrame({"year": [2021] * 4, "movie_key": valid_index}, index=valid_index)
    calls = []

    def fake_power(metadata, project_root, *, exclude_keys, max_history_year):
        calls.append(max_history_year)
        values = np.arange(len(metadata), dtype=float)
        return {}, pd.DataFrame({"movie_key": metadata["movie_key"].to_numpy(),
                                 "director_power_candidate": values,
                                 "cast_power_candidate": values})

    monkeypatch.setattr(history, "report_prior_revenue_coverage", fake_power)
    result = history.compare_prior_power_on_folds(
        X_train, y_train, meta_train, X_valid, y_valid, meta_valid,
        ".", train_end_year=2020,
    )
    assert result["giai_doan"].unique().tolist() == [
        "2013-2014", "2015-2016", "2017-2020", "validation"
    ]
    assert calls == [2012, 2012, 2014, 2014, 2016, 2016, 2020, 2020]

    with pytest.raises(ValueError, match="khong chong lan"):
        history.compare_prior_power_on_folds(
            X_train, y_train, meta_train, X_valid, y_valid, meta_valid,
            ".", train_end_year=2020,
            periods=((2012, 2013, 2015), (2014, 2015, 2016)),
        )
