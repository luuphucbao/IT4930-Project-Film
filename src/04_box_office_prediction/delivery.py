"""Đóng gói mô hình P04 đã huấn luyện để nhóm sử dụng ở chế độ hồi cứu."""

import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

import joblib

from .predictor import BoxOfficePredictor, DEFAULT_BUNDLE


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = REPO_ROOT / "deliveries" / "p04" / "p04-release-01"
ARCHIVE_NAME = "p04-release-01-team.zip"


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_provenance():
    def git(*args):
        try:
            return subprocess.check_output(
                ["git", *args], cwd=REPO_ROOT, text=True, stderr=subprocess.DEVNULL
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    head = git("rev-parse", "HEAD")
    status = git("status", "--porcelain")
    return {"head": head, "working_tree_dirty": None if status is None else bool(status)}


def _release_bundle(source):
    """Chỉ giữ cấu hình dự đoán; bỏ đường dẫn và bảng thí nghiệm trong bundle gốc."""
    revenue = source["revenue"]
    roi = source["roi"]
    data = source.get("data", {})
    safe_data = {key: data[key] for key in (
        "train_end_year", "validation_end_year", "test_end_year", "fold_periods", "source_versions",
        "training_movie_keys",
        "counts", "test_used_for_training_or_this_evaluation"
    ) if key in data}
    for key in ("p03_analysis", "p02_candidate_features"):
        if key in data:
            safe_data[key] = {"sha256": data[key]["sha256"]}
    if "identity_inputs" in data:
        safe_data["identity_inputs"] = {
            name: {"sha256": entry["sha256"]} for name, entry in data["identity_inputs"].items()
        }
    res = {
        "bundle_format_version": source["bundle_format_version"],
        "mode": source["mode"],
        "data": safe_data,
        "revenue": {key: revenue[key] for key in ("pipeline", "feature_columns", "target")},
        "roi": {key: roi[key] for key in (
            "pipeline", "feature_columns", "method", "score_type", "threshold", "budget_log_median"
        )},
    }
    if "tree_model" in source:
        res["tree_model"] = source["tree_model"]
    return res


def build_delivery(bundle_path=DEFAULT_BUNDLE, output_dir=DEFAULT_OUTPUT, *, overwrite=False):
    """Tạo ZIP và checksum ở thư mục mới từ một bundle joblib tin cậy.

    Không đọc dữ liệu huấn luyện, không đánh giá test và không sửa bundle đầu vào.
    Joblib dùng pickle; chỉ chạy hàm này với bundle do nhóm tin cậy tạo ra.
    """
    bundle_path, output_dir = Path(bundle_path), Path(output_dir)
    if output_dir.exists() and not overwrite:
        raise FileExistsError(f"Thu muc da ton tai: {output_dir}")
    original = BoxOfficePredictor(bundle_path)
    source = original.bundle
    release = _release_bundle(source)
    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / "training_plan.joblib"
    manifest_path = output_dir / "manifest.json"
    readme_path = output_dir / "README.md"
    predictor_path = output_dir / "predictor.py"
    requirements_path = output_dir / "requirements-inference.txt"
    archive_path = output_dir / ARCHIVE_NAME

    joblib.dump(release, model_path)
    shutil.copyfile(Path(__file__).parent / "predictor.py", predictor_path)
    restored = BoxOfficePredictor(model_path)
    example = {"budget_usd": 12_000_000, "runtime_minutes": 110, "release_month": 6,
               "genre_count": 2, "cast_count": 10, "director_count": 1,
               "lead_cast_count": 5, "competition_density_snapshot": None}
    if original.predict_one_raw(example) != restored.predict_one_raw(example):
        raise ValueError("Ket qua bundle ban giao khong khop bundle goc.")

    data = source.get("data", {})
    validation = source.get("roi", {}).get("validation")
    roi_metrics = json.loads(validation.to_json(orient="records"))[0] if validation is not None and len(validation) else None
    manifest = {
        "release_format_version": 1,
        "purpose": "P04 retrospective model delivery",
        "bundle_file": model_path.name,
        "bundle_sha256": sha256(model_path),
        "predictor_sha256": sha256(predictor_path),
        "source_bundle_sha256": sha256(bundle_path),
        "source_bundle_created_at_utc": source.get("created_at_utc"),
        "repository_state_at_export": _git_provenance(),
        "repository_state_note": "State at export only; not proof of the training code revision.",
        "training_input_sha256": {
            key: data.get(key, {}).get("sha256")
            for key in ("p03_analysis", "p02_candidate_features")
        },
        "identity_input_sha256": {
            name: entry.get("sha256") for name, entry in data.get("identity_inputs", {}).items()
        },
        "p02_source_versions": data.get("source_versions"),
        "training_movie_key_evidence": (
            {"scheme": data["training_movie_keys"]["scheme"],
             "count": len(data["training_movie_keys"]["hashes"])}
            if data.get("training_movie_keys") else None
        ),
        "provenance_limit": ("Fingerprints cover selected input and identity files, not the entire handoff. "
                             "Missing metadata in older bundles cannot be reconstructed."),
        "data_split": {key: data.get(key) for key in (
            "train_end_year", "validation_end_year", "test_end_year", "fold_periods", "counts",
            "test_used_for_training_or_this_evaluation"
        )},
        "mode": "retrospective",
        "predictive_status": "NOT_AVAILABLE",
        "p02_feature_status": "CANDIDATE_UNVERIFIED",
        "revenue_target": release["revenue"]["target"],
        "revenue_validation": source["revenue"].get("metrics"),
        "revenue_features": release["revenue"]["feature_columns"],
        "roi_features": release["roi"]["feature_columns"],
        "roi_method": release["roi"]["method"],
        "roi_score_type": release["roi"]["score_type"],
        "roi_threshold": float(release["roi"]["threshold"]),
        "roi_validation": roi_metrics,
        "roi_definition": "(revenue - budget) / budget >= 2.5",
        "training_versions": source.get("versions", {}),
        "dependencies": "See requirements-inference.txt and training_versions; only the recorded environment has been checked.",
        "limitations": [
            "P02 candidates are not certified as available before release.",
            "Validation has been inspected repeatedly and the prior test has been seen.",
            "Regression ROI scores are not probabilities.",
        ],
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    versions = source.get("versions", {})
    requirements_path.write_text("\n".join(
        f"{name}=={versions[key]}" for name, key in (
            ("numpy", "numpy"), ("pandas", "pandas"),
            ("scikit-learn", "scikit_learn"), ("joblib", "joblib")
        ) if key in versions
    ) + "\n", encoding="utf-8")
    readme_path.write_text(
        "# Bàn giao mô hình P04\n\n"
        "ZIP chứa hai pipeline đã huấn luyện, mã dự đoán và manifest; không chứa dữ liệu phim gốc. "
        "Trước khi giải nén, kiểm tra ZIP từ thư mục chứa ZIP và file checksum trong PowerShell:\n\n"
        "```powershell\n$zip = 'p04-release-01-team.zip'\n"
        "$checksum = Get-Content -Raw -Encoding utf8 ($zip + '.sha256.json') | ConvertFrom-Json\n"
        "if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant() -ne $checksum.sha256) { throw 'ZIP checksum mismatch' }\n"
        "```\n\n"
        "Giải nén vào thư mục mới. Trong thư mục đã giải nén, kiểm tra trước khi import "
        "`predictor` hay nạp model:\n\n"
        "```powershell\n$manifest = Get-Content -Raw -Encoding utf8 'manifest.json' | ConvertFrom-Json\n"
        "if ((Get-FileHash 'training_plan.joblib' -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.bundle_sha256) { throw 'Model checksum mismatch' }\n"
        "if ((Get-FileHash 'predictor.py' -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.predictor_sha256) { throw 'Predictor checksum mismatch' }\n"
        "```\n\n"
        "Checksum kiểm tra thay đổi, không xác thực người gửi. "
        "Chỉ nạp file joblib từ nguồn tin cậy vì pickle có thể thực thi mã.\n\n"
        "Phiên bản Python và thư viện đã dùng được ghi trong `manifest.json`. "
        "Cài môi trường trong thư mục đã giải nén bằng "
        "`python -m pip install -r requirements-inference.txt`, sau đó chạy Python:\n\n"
        "```python\nfrom predictor import BoxOfficePredictor\n"
        "predictor = BoxOfficePredictor('training_plan.joblib')\n"
        "movie = {'budget_usd': 12000000, 'runtime_minutes': 110, 'release_month': 6, "
        "'genre_count': 2, 'cast_count': 10, 'director_count': 1, 'lead_cast_count': 5, "
        "'competition_density_snapshot': None}\n"
        "print(predictor.predict_one_raw(movie))\n```\n\n"
        "Ngân sách là USD danh nghĩa, thời lượng tính bằng phút, tháng từ 1 đến 12. "
        "Các số lượng là số nguyên không âm; diễn viên chính tối đa 5. Giá trị thiếu "
        "có thể được điền theo train và được báo trong kết quả. Xem README P04 trong "
        "repository để biết đầy đủ định nghĩa đầu vào và báo cáo.\n\n"
        "Kết quả là hồi cứu: chưa xác minh đặc trưng P02 sẵn có trước công chiếu. "
        "Doanh thu và ROI dùng hai mô hình riêng; điểm ROI không mặc nhiên là xác suất "
        "đã hiệu chỉnh. Validation đã được xem nhiều lần; test cũ đã được xem.\n", encoding="utf-8"
    )
    zip_mode = "w" if overwrite else "x"
    with zipfile.ZipFile(archive_path, zip_mode, compression=zipfile.ZIP_DEFLATED) as archive:
        for path in (model_path, predictor_path, requirements_path, manifest_path, readme_path):
            archive.write(path, arcname=path.name)
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP bi loi CRC.")
    checksum = {"file": archive_path.name, "sha256": sha256(archive_path)}
    (output_dir / (ARCHIVE_NAME + ".sha256.json")).write_text(
        json.dumps(checksum, indent=2) + "\n", encoding="utf-8"
    )
    # Giữ lại ZIP, checksum và hướng dẫn; các file khác chỉ nằm trong ZIP.
    for path in (model_path, predictor_path, requirements_path, manifest_path):
        path.unlink()
    return archive_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", default=str(DEFAULT_BUNDLE), help="Bundle tin cay da huan luyen")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT), help="Thu muc moi chua ban giao")
    args = parser.parse_args()
    print(build_delivery(args.bundle, args.output_dir))


if __name__ == "__main__":
    main()
