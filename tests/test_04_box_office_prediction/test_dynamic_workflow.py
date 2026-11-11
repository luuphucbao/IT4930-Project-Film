"""Pipeline P04 với hai snapshot tổng hợp; không đọc lakehouse thật."""

import hashlib
import importlib
import json
import zipfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest


config = importlib.import_module("src.04_box_office_prediction.config")
experiments = importlib.import_module("src.04_box_office_prediction.experiments")
data_checks = importlib.import_module("src.04_box_office_prediction.data_checks")
consumer = importlib.import_module("src.02_data_quality.consumer")

FEATURES = [
    "budget_log1p", "runtime_minutes", "release_month_sin", "release_month_cos",
    "is_summer_release", "genre_count", "cast_count", "director_count",
    "lead_cast_count", "competition_density_snapshot", "budget_per_minute",
]


def make_snapshot(root, name, last_year, validation_end):
    """Dựng parquet thật, gồm phim tương lai có tài chính lỗi để phát hiện đọc test."""
    directory = root / name
    p02 = directory / "p02"
    (p02 / "features").mkdir(parents=True)
    years = np.repeat(np.arange(2007, last_year + 1), 6)
    row = np.arange(len(years))
    budget = 1_000_000.0 + row * 30_000.0
    runtime = 90.0 + row % 30
    month = row % 12 + 1
    angle = 2 * np.pi * (month - 1) / 12
    # Mỗi năm đều có đủ hai lớp ROI và doanh thu khác nhau.
    revenue = budget * np.where(row % 2 == 0, 1.5, 4.5)
    p03 = pd.DataFrame({
        "movie_key": row + 1, "title": [f"Movie {i}" for i in row],
        "cohort": "archive", "year": years, "budget": budget, "revenue": revenue,
    })
    p02_features = pd.DataFrame({
        "movie_key": row + 1, "source_snapshot_id": name, "feature_version": "v1",
        "budget_log1p": np.log1p(budget), "runtime_minutes": runtime,
        "release_month_sin": np.sin(angle), "release_month_cos": np.cos(angle),
        "is_summer_release": np.isin(month, [5, 6, 7, 8]).astype(int),
        "genre_count": row % 3 + 1, "cast_count": row % 15 + 1,
        "director_count": row % 2 + 1, "lead_cast_count": row % 5 + 1,
        "competition_density_snapshot": row % 4, "budget_per_minute": budget / runtime,
    })
    p03.loc[p03["year"] > validation_end, ["budget", "revenue"]] = -1.0
    p03_path = directory / "p03.parquet"
    p03.to_parquet(p03_path, index=False)
    p02_features.to_parquet(p02 / "features" / "p04_candidate_features.parquet", index=False)
    for relative in (
        "src/03_eda_analytics/extra/outputs/er_suspects.csv",
        "data/02_silver/silver_kaggle_movie.parquet",
        "data/03_gold/dim_movie.parquet",
    ):
        path = directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        # Các hàm đọc danh tính được mock; file vẫn có thật để kiểm tra fingerprint.
        path.write_bytes((name + relative).encode("utf-8"))
    return directory, p03_path, p02


def set_snapshot(snapshot, *, train_end, validation_end, test_end, folds):
    root, p03, p02 = snapshot
    config.configure(input_root=root, p03_path=p03, p02_run=p02,
                     train_end_year=train_end, validation_end_year=validation_end,
                     test_end_year=test_end, fold_periods=folds)


def test_two_snapshots_train_and_report_without_touching_test(tmp_path, monkeypatch):
    # configure đổi state toàn tiến trình; khôi phục để không ảnh hưởng test khác.
    for name in ("INPUT_ROOT", "P03_PATH", "P02_RUN", "TRAIN_END_YEAR",
                 "VALIDATION_END_YEAR", "TEST_END_YEAR", "FOLD_PERIODS"):
        monkeypatch.setattr(config, name, getattr(config, name))
    inspected = []
    monkeypatch.setattr(consumer, "inspect_handoff", lambda path: inspected.append(path))
    monkeypatch.setattr(consumer, "candidate_feature_names", lambda _path: FEATURES)
    monkeypatch.setattr(data_checks, "report_suspects",
                        lambda _merged, _root: (pd.DataFrame(), pd.DataFrame()))
    monkeypatch.setattr(data_checks, "report_identity",
                        lambda _merged, _flagged, _root: pd.Series([], dtype=int))

    a = make_snapshot(tmp_path, "snapshot_a", 2018, 2016)
    b = make_snapshot(tmp_path, "snapshot_b", 2026, 2023)
    folds_a = ((2009, 2010, 2011), (2011, 2012, 2014))
    folds_b = ((2014, 2015, 2017), (2017, 2018, 2021))

    set_snapshot(a, train_end=2014, validation_end=2016, test_end=2018, folds=folds_a)
    train_a, _, _, meta_a, valid_a, _, _, valid_meta_a, _ = experiments.load_retrospective_study_data()
    assert meta_a.year.max() == 2014 and valid_meta_a.year.min() == 2015
    assert valid_meta_a.year.max() == 2016
    output_a = tmp_path / "result_a"
    experiments.run_revenue_workflow(output_a)
    model_a_path = output_a / "training_plan.joblib"
    saved_a = model_a_path.read_bytes()
    bundle_a = joblib.load(model_a_path)
    assert bundle_a["data"]["source_versions"] == [{"source_snapshot_id": "snapshot_a", "feature_version": "v1"}]
    assert bundle_a["data"]["counts"] == {"train": len(train_a), "validation": len(valid_a)}
    assert bundle_a["data"]["training_movie_keys"] == data_checks.training_key_evidence(meta_a.movie_key)
    assert bundle_a["revenue"]["folds"]["giai_doan"].tolist() == ["2010-2011", "2012-2014"]

    set_snapshot(b, train_end=2021, validation_end=2023, test_end=2026, folds=folds_b)
    train_b, _, _, meta_b, valid_b, _, _, valid_meta_b, _ = experiments.load_retrospective_study_data()
    assert meta_b.year.max() == 2021 and valid_meta_b.year.min() == 2022
    assert valid_meta_b.year.max() == 2023
    assert len(train_b) > len(train_a)
    assert set(meta_a.movie_key) < set(meta_b.movie_key)
    assert set(valid_meta_a.movie_key) <= set(meta_b.movie_key)
    output_b = tmp_path / "result_b"
    experiments.run_revenue_workflow(output_b, baseline_bundle=model_a_path)
    bundle_b = joblib.load(output_b / "training_plan.joblib")
    assert model_a_path.read_bytes() == saved_a
    assert bundle_b["data"]["source_versions"] == [{"source_snapshot_id": "snapshot_b", "feature_version": "v1"}]
    assert bundle_b["data"]["counts"] == {"train": len(train_b), "validation": len(valid_b)}
    assert bundle_b["data"]["test_used_for_training_or_this_evaluation"] is False
    assert bundle_b["data"]["fold_periods"] == [list(period) for period in folds_b]
    assert bundle_b["revenue"]["folds"]["giai_doan"].tolist() == ["2015-2017", "2018-2021"]
    assert set(bundle_b["roi"]["folds"]["giai_doan"]) == {"2015-2017", "2018-2021"}
    assert all(path == a[2] or path == b[2] for path in inspected)
    for identity in bundle_b["data"]["identity_inputs"].values():
        path = Path(identity["path"])
        assert path.is_relative_to(b[0])
        assert identity["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    for output in (output_a, output_b):
        assert (output / "validation" / "validation_summary.json").exists()
        assert (output / "roi_validation" / "validation_summary.json").exists()
    comparison = json.loads((output_b / "comparison_validation.json").read_text(encoding="utf-8"))
    assert comparison["count"] == len(valid_b)
    assert comparison["validation_year_min"] == 2022
    assert comparison["scope"] == "retrospective_validation_only"
    assert comparison["movie_key_overlap_verified_for_both"] is True
    assert model_a_path.read_bytes() == saved_a
    delivery = importlib.import_module("src.04_box_office_prediction.delivery")
    release = delivery.build_delivery(output_b / "training_plan.joblib", tmp_path / "release_b")
    with zipfile.ZipFile(release) as package:
        manifest = json.loads(package.read("manifest.json"))
        assert manifest["p02_source_versions"] == bundle_b["data"]["source_versions"]
        assert manifest["training_movie_key_evidence"]["count"] == len(train_b)
        assert set(manifest["identity_input_sha256"]) == {"p03_suspects", "silver_kaggle", "gold_movies"}
        assert str(b[0]) not in json.dumps(manifest)
        with package.open("training_plan.joblib") as model_file:
            released_bundle = joblib.load(model_file)
        assert released_bundle["data"]["training_movie_keys"] == bundle_b["data"]["training_movie_keys"]
    with pytest.raises(FileExistsError):
        experiments.run_revenue_workflow(output_b)

    # Tạo lại báo cáo khi cấu hình tiến trình đã đổi; CLI phải chọn đúng
    # snapshot và mốc của bundle, không bỏ qua fingerprint.
    error_analysis = importlib.import_module("src.04_box_office_prediction.error_analysis")
    classification_selection = importlib.import_module("src.04_box_office_prediction.classification_selection")
    set_snapshot(a, train_end=2014, validation_end=2016, test_end=2018, folds=folds_a)
    runtime_args = [
        "--input-root", str(b[0]), "--p03-path", str(b[1]), "--p02-run", str(b[2]),
        "--train-end-year", "2021", "--validation-end-year", "2023", "--test-end-year", "2026",
        "--fold", "2014:2015:2017", "--fold", "2017:2018:2021",
        "--bundle", str(output_b / "training_plan.joblib"),
    ]
    revenue_args = error_analysis.parse_args(runtime_args + ["--output-dir", str(tmp_path / "revenue_again")])
    revenue_table, _ = error_analysis.write_revenue_validation_report(revenue_args.output_dir, revenue_args.bundle)
    assert set(revenue_table["year"]) == {2022, 2023}
    roi_args = classification_selection.parse_args(
        ["--report"] + runtime_args + ["--output-dir", str(tmp_path / "roi_again")]
    )
    roi_table, _ = classification_selection.write_roi_validation_report(roi_args.output_dir, roi_args.bundle)
    assert len(roi_table) == len(valid_b)

    identity_path = data_checks.identity_input_paths(b[0])["silver_kaggle"]
    original_identity = identity_path.read_bytes()
    identity_path.write_bytes(b"changed identity snapshot")
    with pytest.raises(ValueError, match="dinh danh"):
        error_analysis.write_revenue_validation_report(tmp_path / "bad_report", output_b / "training_plan.joblib")
    with pytest.raises(ValueError, match="dinh danh"):
        classification_selection.write_roi_validation_report(tmp_path / "bad_roi", output_b / "training_plan.joblib")
    identity_path.write_bytes(original_identity)

    # Năm phát hành bị cập nhật có thể chuyển một phim train cũ vào validation mới.
    p03 = pd.read_parquet(b[1])
    p03.loc[p03.movie_key.eq(1), "year"] = 2022
    p03.to_parquet(b[1], index=False)
    updated = experiments.load_retrospective_study_data()
    model_comparison = importlib.import_module("src.04_box_office_prediction.model_comparison")
    with pytest.raises(ValueError, match="Bundle baseline:.*trung"):
        model_comparison.compare_bundles(model_a_path, output_b / "training_plan.joblib",
                                         updated[4], updated[5], updated[6], updated[7])

    # Chênh lệch budget P02/P03 trên train phải bị phát hiện thay vì học nhầm nhãn.
    p03 = pd.read_parquet(b[1])
    p03.loc[0, "budget"] *= 2
    p03.to_parquet(b[1], index=False)
    with pytest.raises(ValueError, match="[Nn]gan sach|budget"):
        experiments.load_retrospective_study_data()


@pytest.mark.parametrize("module_name,mode", [
    ("error_analysis", []), ("classification_selection", ["--report"]),
])
def test_report_cli_rejects_incomplete_sources_and_invalid_folds(module_name, mode, tmp_path, monkeypatch):
    for name in ("INPUT_ROOT", "P03_PATH", "P02_RUN", "TRAIN_END_YEAR",
                 "VALIDATION_END_YEAR", "TEST_END_YEAR", "FOLD_PERIODS"):
        monkeypatch.setattr(config, name, getattr(config, name))
    module = importlib.import_module(f"src.04_box_office_prediction.{module_name}")
    before = config.current_config()
    with pytest.raises(SystemExit):
        module.parse_args(mode + ["--input-root", str(tmp_path)])
    with pytest.raises(SystemExit):
        module.parse_args(mode + ["--fold", "invalid"])
    with pytest.raises(SystemExit):
        module.parse_args(mode + ["--train-end-year", "2020", "--validation-end-year", "2022"])
    assert config.current_config() == before
