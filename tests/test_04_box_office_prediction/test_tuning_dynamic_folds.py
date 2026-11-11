"""Kiem tra tuning va nghien cuu lich su theo fold cau hinh."""

import importlib

import numpy as np
import pandas as pd
import pytest

config = importlib.import_module("src.04_box_office_prediction.config")
tuning = importlib.import_module("src.04_box_office_prediction.tuning")
history = importlib.import_module("src.04_box_office_prediction.history_audit")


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
