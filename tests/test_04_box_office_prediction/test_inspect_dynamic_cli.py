"""Kiem tra CLI inspect P04 nhan snapshot moi ma khong tu danh gia test."""

import importlib

import pytest

config = importlib.import_module("src.04_box_office_prediction.config")
inspect_data = importlib.import_module("src.04_box_office_prediction.inspect_data")


@pytest.fixture(autouse=True)
def restore_config(monkeypatch):
    for field in ("INPUT_ROOT", "P03_PATH", "P02_RUN", "TRAIN_END_YEAR",
                  "VALIDATION_END_YEAR", "TEST_END_YEAR", "FOLD_PERIODS"):
        monkeypatch.setattr(config, field, getattr(config, field))


def test_cli_selects_snapshot_and_periods_without_final_test(tmp_path):
    root, p03, p02 = tmp_path / "input", tmp_path / "p03.parquet", tmp_path / "p02"
    args = inspect_data.parse_args([
        "--input-root", str(root), "--p03-path", str(p03), "--p02-run", str(p02),
        "--train-end-year", "2020", "--validation-end-year", "2022", "--test-end-year", "2025",
        "--fold", "2012:2013:2014", "--fold", "2014:2015:2020", "--model-selection",
    ])
    assert config.INPUT_ROOT == root.resolve()
    assert config.P03_PATH == p03.resolve()
    assert config.P02_RUN == p02.resolve()
    assert config.FOLD_PERIODS == ((2012, 2013, 2014), (2014, 2015, 2020))
    assert args.model_selection and not args.final_test_huber and not args.final_test_catboost


def test_cli_rejects_partial_snapshot_invalid_folds_and_conflicting_test_choices(tmp_path):
    with pytest.raises(SystemExit):
        inspect_data.parse_args(["--input-root", str(tmp_path)])
    with pytest.raises(SystemExit):
        inspect_data.parse_args(["--train-end-year", "2020", "--validation-end-year", "2022"])
    with pytest.raises(SystemExit):
        inspect_data.parse_args(["--fold", "bad"])
    with pytest.raises(SystemExit):
        inspect_data.parse_args(["--final-test-huber", "--final-test-catboost"])


def test_cli_keeps_explicit_final_test_choice():
    args = inspect_data.parse_args(["--final-test-huber"])
    assert args.final_test_huber and not args.final_test_catboost
