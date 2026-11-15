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


def test_p02_resolves_archive_without_fixed_run_id(tmp_path, monkeypatch):
    import zipfile

    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    default = tmp_path / "src/02_data_quality/artifacts/p02-release-02"
    monkeypatch.setattr(config, "P02_RUN", default)
    archive = tmp_path / "deliveries/p02/p02-release-02/p02-release-02-team.zip"
    archive.parent.mkdir(parents=True)
    with zipfile.ZipFile(archive, "w") as package:
        package.writestr("delivery-new-id/features/p04_candidate_features.parquet", b"fixture")
    resolved = config.ensure_p02_run()
    assert resolved.name == "delivery-new-id"
    assert resolved.is_relative_to(tmp_path / "src/04_box_office_prediction/artifacts/cache")
    assert (resolved / "features/p04_candidate_features.parquet").read_bytes() == b"fixture"
    assert config.ensure_p02_run() == resolved


def test_p02_refuses_ambiguous_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    default = tmp_path / "src/02_data_quality/artifacts/p02-release-02"
    monkeypatch.setattr(config, "P02_RUN", default)
    for name in ("run-a", "run-b"):
        path = default / name / "features/p04_candidate_features.parquet"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"fixture")
    with pytest.raises(ValueError, match="nhieu run"):
        config.ensure_p02_run()


@pytest.mark.parametrize("source", ["p02", "p03"])
def test_missing_explicit_input_never_uses_default(source, tmp_path):
    resolver = config.ensure_p02_run if source == "p02" else config.ensure_p03_path
    with pytest.raises(FileNotFoundError, match="da chi dinh"):
        resolver(tmp_path / "missing")


def test_configured_missing_input_never_uses_default(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "P02_RUN", tmp_path / "missing-p02")
    monkeypatch.setattr(config, "P03_PATH", tmp_path / "missing-p03.parquet")
    with pytest.raises(FileNotFoundError, match="da chi dinh"):
        config.ensure_p02_run()
    with pytest.raises(FileNotFoundError, match="da chi dinh"):
        config.ensure_p03_path()


def test_p02_archive_cannot_write_outside_cache(tmp_path, monkeypatch):
    import zipfile

    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(config, "P02_RUN", tmp_path / "src/02_data_quality/artifacts/p02-release-02")
    archive = tmp_path / "deliveries/p02/p02-release-02/p02-release-02-team.zip"
    archive.parent.mkdir(parents=True)
    with zipfile.ZipFile(archive, "w") as package:
        package.writestr("../../outside.txt", b"invalid")
    with pytest.raises(ValueError, match="ngoai cache"):
        config.ensure_p02_run()


def test_p03_default_finds_release_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(config, "P03_PATH", tmp_path / "src/03_eda_analytics/outputs/p03_analysis_table.parquet")
    fallback = tmp_path / "deliveries/p03/p03-release-01/data/p03_analysis_table.parquet"
    fallback.parent.mkdir(parents=True)
    fallback.write_bytes(b"fixture")
    assert config.ensure_p03_path() == fallback


def test_suspects_fallback_is_shared_with_identity_fingerprint(tmp_path):
    checks = importlib.import_module("src.04_box_office_prediction.data_checks")
    fallback = tmp_path / "deliveries/p03/p03-release-01/data/er_suspects.csv"
    fallback.parent.mkdir(parents=True)
    fallback.write_text("movie_key,kaggle_name\n", encoding="utf-8")
    assert config.ensure_p03_suspects(tmp_path) == fallback
    assert checks.identity_input_paths(tmp_path)["p03_suspects"] == fallback
    with pytest.raises(FileNotFoundError, match="er_suspects"):
        config.ensure_p03_suspects(tmp_path / "other-snapshot")


def test_gold_catalog_reads_parquet_without_external_database(tmp_path):
    import pandas as pd

    data = importlib.import_module("src.04_box_office_prediction.data")
    gold = tmp_path / "data/03_gold"
    gold.mkdir(parents=True)
    for name in config.GOLD_TABLES:
        pd.DataFrame({"key": [1, 2]}).to_parquet(gold / f"{name}.parquet")
    with data.open_gold_catalog(input_root=tmp_path) as connection:
        for name in config.GOLD_TABLES:
            assert connection.table(name).count("*").fetchall()[0][0] == 2
    assert not list(tmp_path.rglob("*.duckdb"))


def test_gold_catalog_refuses_missing_and_unknown_tables(tmp_path):
    with pytest.raises(FileNotFoundError, match="Gold P01"):
        config.gold_table_paths(tmp_path)
    with pytest.raises(ValueError, match="Bang Gold"):
        config.gold_table_paths(tmp_path, tables=["unknown"])


def test_real_p02_archive_loads_without_manual_extraction(tmp_path, monkeypatch):
    """Mô phỏng dữ liệu có trên Git: P03 + ZIP P02, không có artifacts P02."""
    import shutil
    import hashlib
    import pandas as pd

    data = importlib.import_module("src.04_box_office_prediction.data")
    original_root = config.PROJECT_ROOT
    archive = original_root / "deliveries/p02/p02-release-02/p02-release-02-team.zip"
    p03 = original_root / "src/03_eda_analytics/outputs/p03_analysis_table.parquet"
    if not archive.is_file() or not p03.is_file():
        pytest.skip("Can goi P02 va bang P03 duoc ban giao tren Git.")
    for source in (archive, p03):
        destination = tmp_path / source.relative_to(original_root)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(config, "P02_RUN", tmp_path / "src/02_data_quality/artifacts/p02-release-02")
    monkeypatch.setattr(config, "P03_PATH", tmp_path / p03.relative_to(original_root))
    assert not config.P02_RUN.exists()
    copied_archive = tmp_path / archive.relative_to(original_root)
    original_hash = hashlib.sha256(copied_archive.read_bytes()).hexdigest()
    first, second = data.load_raw_data()
    assert not first.empty and not second.empty
    assert first.movie_key.is_unique and second.movie_key.is_unique
    assert config.ensure_p02_run().is_relative_to(tmp_path / "src/04_box_office_prediction/artifacts/cache")
    cached = config.ensure_p02_run() / "features/p04_candidate_features.parquet"
    before = cached.stat().st_mtime_ns
    repeated_p03, repeated_p02 = data.load_raw_data()
    pd.testing.assert_frame_equal(first, repeated_p03)
    pd.testing.assert_frame_equal(second, repeated_p02)
    assert cached.stat().st_mtime_ns == before
    assert hashlib.sha256(copied_archive.read_bytes()).hexdigest() == original_hash


def test_optuna_absent_does_not_break_imports():
    import subprocess
    import sys

    # Chặn import như môi trường chưa cài Optuna, dùng tiến trình riêng
    # để không thay đổi trạng thái module của những bài kiểm thử khác.
    code = """
import importlib, sys
sys.modules['optuna'] = None
module = importlib.import_module('src.04_box_office_prediction.tuning')
assert module.optuna is None
importlib.import_module('src.04_box_office_prediction.inspect_data')
"""
    subprocess.run([sys.executable, "-c", code], cwd=config.PROJECT_ROOT, check=True,
                   capture_output=True, text=True)
