"""Cấu hình nguồn và fold cần giữ nguyên tách biệt theo thời gian."""

import importlib
from pathlib import Path

import pytest

config = importlib.import_module("src.04_box_office_prediction.config")
inspect_data = importlib.import_module("src.04_box_office_prediction.inspect_data")


@pytest.fixture(autouse=True)
def restore_config(monkeypatch):
    for name in ("INPUT_ROOT", "P03_PATH", "P02_RUN", "TRAIN_END_YEAR", "VALIDATION_END_YEAR",
                 "TEST_END_YEAR", "FOLD_PERIODS"):
        monkeypatch.setattr(config, name, getattr(config, name))


def test_configure_new_snapshot_and_periods():
    periods = ((2013, 2014, 2016), (2016, 2017, 2019), (2019, 2020, 2021))
    configured = config.configure(
        input_root="snapshots/source", p03_path="snapshots/p03.parquet", p02_run="snapshots/p02",
        train_end_year=2021, validation_end_year=2023, test_end_year=2026,
        fold_periods=periods,
    )
    assert configured.p03_path == (config.PROJECT_ROOT / "snapshots/p03.parquet").resolve()
    assert configured.input_root == (config.PROJECT_ROOT / "snapshots/source").resolve()
    assert configured.p02_run == (config.PROJECT_ROOT / "snapshots/p02").resolve()
    assert config.TRAIN_END_YEAR == 2021
    assert config.VALIDATION_END_YEAR == 2023
    assert config.TEST_END_YEAR == 2026
    assert config.FOLD_PERIODS == periods
    assert config.current_config() == configured


def test_old_snapshot_defaults_unchanged():
    before = config.current_config()
    assert config.configure() == before
    assert config.FOLD_PERIODS == ((1990, 1991, 1994), (1994, 1995, 1998), (1998, 1999, 2001))


@pytest.mark.parametrize("kwargs", [
    {"p03_path": ""},
    {"p02_run": " "},
    {"input_root": " "},
    {"train_end_year": True},
    {"train_end_year": 2010},  # Chưa cung cấp fold mới.
    {"validation_end_year": 2001},
    {"test_end_year": 2009},
    {"fold_periods": ((1990, 1991, 1994),)},
    {"fold_periods": ((1990, 1992, 1994), (1994, 1995, 1998))},
    {"fold_periods": ((1990, 1991, 1994), (1993, 1994, 1998))},
    {"fold_periods": ((1990, 1991, 1994), (1994, 1995, 2002))},
    {"fold_periods": ((1990, 1991), (1994, 1995, 1998))},
])
def test_invalid_configuration_is_atomic(kwargs):
    original = config.current_config()
    with pytest.raises(ValueError):
        config.configure(**kwargs)
    assert config.current_config() == original


def test_absolute_paths_and_existing_periods(tmp_path):
    p03, p02 = tmp_path / "p03.parquet", tmp_path / "p02"
    configured = config.configure(p03_path=p03, p02_run=p02)
    assert configured.p03_path == Path(p03).resolve()
    assert configured.p02_run == Path(p02).resolve()
    assert configured.fold_periods == config.FOLD_PERIODS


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
