"""Kiểm tra gói bàn giao bằng mô hình và dữ liệu giả."""

import hashlib
import importlib
import json
import os
import subprocess
import sys
import zipfile

import joblib
import numpy as np
import pandas as pd
import pytest
import sklearn
from sklearn.linear_model import LogisticRegression, Ridge


delivery = importlib.import_module("src.04_box_office_prediction.delivery")


def test_delivery_is_self_contained_and_preserves_predictions(tmp_path):
    X = pd.DataFrame({"budget_log1p": np.log1p([1e6, 2e6, 4e6, 8e6])})
    revenue = Ridge().fit(X, np.log1p([2e6, 3e6, 10e6, 18e6]))
    roi = LogisticRegression().fit(X, [0, 0, 1, 1])
    bundle = {
        "bundle_format_version": 1, "mode": "retrospective",
        "revenue": {"pipeline": revenue, "feature_columns": list(X), "target": "log1p(revenue)"},
        "roi": {"pipeline": roi, "feature_columns": list(X), "method": "logistic",
                "score_type": "xac_suat_logistic", "threshold": 0.4, "budget_log_median": 15.0},
        "data": {"train_end_year": 2001, "validation_end_year": 2009,
                 "counts": {"train": 4, "validation": 2},
                 "test_used_for_training_or_this_evaluation": False,
                 "p03_analysis": {"path": r"C:\Users\private\input.parquet", "sha256": "x"},
                 "p02_candidate_features": {"path": r"D:\private\p02.parquet", "sha256": "y"}},
        "versions": {"numpy": np.__version__, "pandas": pd.__version__,
                     "scikit_learn": sklearn.__version__, "joblib": joblib.__version__},
    }
    source = tmp_path / "source.joblib"
    joblib.dump(bundle, source)
    original_hash = delivery.sha256(source)
    output = tmp_path / "release"
    archive = delivery.build_delivery(source, output)
    checksum = json.loads((output / (archive.name + ".sha256.json")).read_text(encoding="utf-8"))
    assert checksum["sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
    assert delivery.sha256(source) == original_hash
    extracted = tmp_path / "unpacked"
    with zipfile.ZipFile(archive) as zf:
        assert set(zf.namelist()) == {"training_plan.joblib", "predictor.py", "requirements-inference.txt", "manifest.json", "README.md"}
        assert zf.testzip() is None
        zf.extractall(extracted)
    manifest = json.loads((extracted / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["bundle_sha256"] == delivery.sha256(extracted / "training_plan.joblib")
    assert manifest["predictor_sha256"] == delivery.sha256(extracted / "predictor.py")
    assert "private" not in json.dumps(manifest)
    released_data = joblib.load(extracted / "training_plan.joblib")["data"]
    assert released_data["train_end_year"] == manifest["data_split"]["train_end_year"] == 2001
    assert released_data["validation_end_year"] == manifest["data_split"]["validation_end_year"] == 2009
    assert released_data["counts"] == {"train": 4, "validation": 2}
    assert released_data["p03_analysis"] == {"sha256": "x"}
    assert released_data["p02_candidate_features"] == {"sha256": "y"}
    assert manifest["training_input_sha256"] == {"p03_analysis": "x", "p02_candidate_features": "y"}
    assert "private" not in json.dumps(released_data)
    assert manifest["predictive_status"] == "NOT_AVAILABLE"
    # Python được chạy ở thư mục giải nén để chứng minh không cần import P01–P03.
    script = ("import json, sys; sys.path.insert(0, '.'); from predictor import BoxOfficePredictor; "
              "p=BoxOfficePredictor('training_plan.joblib'); "
              "print(json.dumps(p.predict_one_raw({'budget_usd': 2000000})))")
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run([sys.executable, "-I", "-c", script], cwd=extracted,
                            env=env, capture_output=True, text=True, check=True)
    assert json.loads(result.stdout)["prediction"]["mode"] == "retrospective"
    with pytest.raises(FileExistsError):
        delivery.build_delivery(source, output)
    assert checksum["sha256"] == delivery.sha256(archive)


def test_sha256_delivery_integrity():
    zip_path = delivery.DEFAULT_OUTPUT / delivery.ARCHIVE_NAME
    chk_path = delivery.DEFAULT_OUTPUT / (delivery.ARCHIVE_NAME + ".sha256.json")
    assert zip_path.exists()
    assert chk_path.exists()
    actual_hash = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    expected_hash = json.loads(chk_path.read_text(encoding="utf-8"))["sha256"]
    assert actual_hash == expected_hash
    with zipfile.ZipFile(zip_path) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read("manifest.json"))
        assert hashlib.sha256(archive.read("training_plan.joblib")).hexdigest() == manifest["bundle_sha256"]
        assert hashlib.sha256(archive.read("predictor.py")).hexdigest() == manifest["predictor_sha256"]
        source = delivery.DEFAULT_BUNDLE.parent.parent.parent / "predictor.py"
        assert archive.read("predictor.py") == source.read_bytes()


@pytest.mark.parametrize("corruption", ["zip_checksum", "model_checksum"])
def test_default_predictor_rejects_corrupted_release(tmp_path, monkeypatch, corruption):
    """Sửa bản sao; checksum ngoài đúng vẫn phải phát hiện model bên trong sai."""
    predictor = importlib.import_module("src.04_box_office_prediction.predictor")
    source = delivery.DEFAULT_OUTPUT / delivery.ARCHIVE_NAME
    copied = tmp_path / source.name
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(copied, "w") as changed:
        for name in original.namelist():
            payload = original.read(name)
            if corruption == "model_checksum" and name == "training_plan.joblib":
                payload += b"tampered"
            changed.writestr(name, payload)
    checksum = "0" * 64 if corruption == "zip_checksum" else delivery.sha256(copied)
    copied.with_name(copied.name + ".sha256.json").write_text(json.dumps({"sha256": checksum}), encoding="utf-8")
    monkeypatch.setattr(predictor, "DEFAULT_DELIVERY", copied)
    monkeypatch.setattr(predictor, "DEFAULT_BUNDLE", tmp_path / "absent/training_plan.joblib")
    with pytest.raises(ValueError, match="Checksum ZIP" if corruption == "zip_checksum" else "Checksum model"):
        predictor.BoxOfficePredictor()


def test_real_delivery_default_predictor_without_training_or_source_datasets(tmp_path):
    """Clone tối thiểu chỉ có runtime và gói Git, chạy Python -I ngoài repo thật."""
    import shutil
    predictor = importlib.import_module("src.04_box_office_prediction.predictor")
    source = delivery.DEFAULT_OUTPUT / delivery.ARCHIVE_NAME
    release = tmp_path / "deliveries/p04/p04-release-01"
    release.mkdir(parents=True)
    for path in (source, source.with_name(source.name + ".sha256.json")):
        shutil.copyfile(path, release / path.name)
    with zipfile.ZipFile(source) as archive:
        for name in archive.namelist():
            if name.startswith("src/") and name.endswith(".py"):
                path = tmp_path / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.read(name))
        runtime = tmp_path / "src/04_box_office_prediction/predictor.py"
        runtime.write_bytes(archive.read("predictor.py"))
    movie = {"year": 2009, "budget_usd": 25_000_000, "release_month": 7}
    script = """
import importlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
m=importlib.import_module('src.04_box_office_prediction.predictor')
assert not m.DEFAULT_BUNDLE.parent.exists()
assert not Path('data').exists()
p=m.BoxOfficePredictor()
result=p.predict_one_raw(json.loads(sys.argv[1]))
assert not m.DEFAULT_BUNDLE.parent.exists()
print(json.dumps(result,allow_nan=False))
"""
    result = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", script, json.dumps(movie)],
                            cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(result.stdout) == predictor.BoxOfficePredictor().predict_one_raw(movie)
