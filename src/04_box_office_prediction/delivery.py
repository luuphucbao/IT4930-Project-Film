# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/delivery.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Đóng gói bundle mô hình P04 đã huấn luyện thành gói bàn giao ZIP kèm checksum
#            SHA-256, kiểm chứng chạy độc lập (isolated Python -I) và xuất bản bản tinh chỉnh.
# ==============================================================================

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


# Tính mã băm SHA-256 dạng thập lục phân cho một tệp theo từng khối 1 MB.
def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# Thu thập mã commit HEAD và trạng thái bẩn của working tree Git để ghi nguồn gốc bản bàn giao.
def _git_provenance():
    # Chạy lệnh con git trong thư mục gốc repo và trả về kết quả đã cắt khoảng trắng hoặc None nếu
    # lỗi.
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


# Lược bỏ đường dẫn cục bộ và bảng thí nghiệm, chỉ giữ lại các thành phần tối thiểu cần thiết cho
# suy luận và giải thích.
def _release_bundle(source):
    """Chỉ giữ cấu hình dự đoán; bỏ đường dẫn và bảng thí nghiệm trong bundle gốc."""
    if source.get("bundle_format_version") == 2:
        release = {key: source[key] for key in (
            "bundle_format_version", "mode", "model_version", "feature_builder", "preprocessor",
            "feature_columns", "transformed_feature_names", "explanation_background", "revenue",
            "intervals", "roi_models", "budget_log_median", "data", "versions")}
        if source.get("sparse_input_model"):
            release["sparse_input_model"] = _release_bundle(source["sparse_input_model"])
        for key in ("base_feature_columns", "blockbuster_refinement"):
            if key in source:
                release[key] = source[key]
        return release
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


# Tạo thư mục bàn giao chứa mô hình tinh gọn, tệp nén ZIP và checksum SHA-256 từ bundle joblib tin
# cậy.
def build_delivery(bundle_path=DEFAULT_BUNDLE, output_dir=DEFAULT_OUTPUT, *, overwrite=False, selected=False):
    """Tạo ZIP và checksum ở thư mục mới từ một bundle joblib tin cậy.

    Không đọc dữ liệu huấn luyện, không đánh giá test và không sửa bundle đầu vào.
    Joblib dùng pickle; chỉ chạy hàm này với bundle do nhóm tin cậy tạo ra.
    """
    bundle_path, output_dir = Path(bundle_path), Path(output_dir)
    if output_dir.exists() and not overwrite:
        raise FileExistsError(f"Thu muc da ton tai: {output_dir}")
    original = BoxOfficePredictor(bundle_path)
    source = original.bundle
    if source.get("bundle_format_version") == 2:
        return _build_enriched_delivery(original, output_dir, overwrite=overwrite, selected=selected)
    if selected:
        raise ValueError("Ban chon ban giao Commit 3 phai la bundle v2; truyen --bundle ro rang.")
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


# Đóng gói bundle v2 tự chứa, kiểm tra tương đương round-trip trước khi nén ZIP và xác minh chạy độc
# lập.
def _build_enriched_delivery(original, output_dir, *, overwrite=False, selected=False):
    """Bundle v2 tự chứa runtime tối thiểu; kiểm tra round-trip trước khi ZIP."""
    import io
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = io.BytesIO()
    release = _release_bundle(original.bundle)
    joblib.dump(release, payload, compress=3)
    model_bytes = payload.getvalue()
    restored_bundle = joblib.load(io.BytesIO(model_bytes))
    # Dùng đúng mẫu số và cùng bộ xử lý đã fit để kiểm tra việc lược bundle.
    restored = BoxOfficePredictor.__new__(BoxOfficePredictor)
    restored.bundle = restored_bundle
    restored._validate_bundle()
    example = {"year": release["data"]["train_end_year"], "budget_usd": 12_000_000,
               "runtime_minutes": 110, "release_month": 6, "genre": "Action",
               "mpaa": "PG-13", "country": "United States", "original_language": "en"}
    if original.predict_one_raw(example) != restored.predict_one_raw(example):
        raise ValueError("Ket qua bundle v2 sau dong goi khong khop.")
    runtime_dir = Path(__file__).parent
    predictor_bytes = (runtime_dir / "predictor.py").read_bytes()
    report = original.bundle.get("report", {})
    report_path = original.bundle_path.with_name("model_selection.json")
    if report_path.is_file():
        verified_report = json.loads(report_path.read_text(encoding="utf-8"))
        if verified_report.get("verification", {}).get("bundle_sha256") == sha256(original.bundle_path):
            report = verified_report
    acceptance = report.get("acceptance", {})
    manifest = {
        "release_format_version": 2, "bundle_file": "training_plan.joblib",
        "bundle_sha256": hashlib.sha256(model_bytes).hexdigest(),
        "predictor_sha256": hashlib.sha256(predictor_bytes).hexdigest(),
        "source_bundle_sha256": sha256(original.bundle_path),
        "model_version": release["model_version"], "mode": "retrospective",
        "data_split": release["data"], "training_versions": release["versions"],
        "roi_definitions": {"breakeven": 0.0, "high_roi": 1.0, "blockbuster": 2.5},
        "selection_status": "selected_for_group_handoff" if selected else "research_candidate",
        "performance_acceptance": {key: acceptance.get(key) for key in (
            "regression", "classification_all_thresholds", "performance_passed")},
        "validation_metrics": {
            "revenue": report.get("regression", {}).get("deployed_validation"),
            "classification": {task: record.get("deployed_validation") for task, record in report.get("classification", {}).items()},
        },
        "remaining_performance_checks": [row for row in report.get("acceptance_comparisons", {}).get("checks", []) if not row["passed"]],
        "tree_shap_output": "Actual tree raw output, before smearing, calibration and monotone projection.",
        "limitations": report.get("limitations", []),
    }
    if release.get("blockbuster_refinement"):
        manifest["blockbuster_refinement"] = {
            "source_version": release["blockbuster_refinement"]["source_model_version"],
            "checkpoint_sha256": release["blockbuster_refinement"]["checkpoint_sha256"],
            "explanation_scope": release["blockbuster_refinement"]["explanation_scope"],
            "legacy_numeric_policy": "Use original classifier/decision rule when studio context is absent.",
        }
    if release.get("sparse_input_model"):
        manifest["input_profiles"] = {
            "complete": release["model_version"],
            "sparse": release["sparse_input_model"]["model_version"],
            "selection": "Explicit metadata profile, not selection using a movie's revenue.",
        }
    dependencies = "\n".join([
        "numpy>=1.26.0,<3.0.0", "pandas>=2.2.0,<3.0.0", "scikit-learn>=1.4.0,<2.0.0",
        "scipy>=1.12.0", "joblib>=1.3.2", "lightgbm>=4.3.0", "catboost>=1.2.3", "shap>=0.45.0,<1.0.0", ""])
    readme = (
        ("# Bàn giao P04 — mô hình được chọn, bundle v2\n\n" if selected else "# Bàn giao ứng viên P04 — bundle v2\n\n") +
        "Kiểm tra SHA-256 ZIP rồi giải nén toàn bộ vào thư mục mới. Chỉ nạp joblib từ nguồn tin cậy.\n\n"
        "```bash\npython -m pip install -r requirements-inference.txt\n```\n\n"
        "```python\nfrom predictor import BoxOfficePredictor\n"
        "p = BoxOfficePredictor('training_plan.joblib')\n"
        f"movie = {example!r}\n"
        "print(p.predict_one_raw(movie))\n"
        "tree, X, names = p.get_tree_explainer_bundle('revenue')\n"
        "# import shap; explanation = shap.TreeExplainer(tree)(X)\n```\n\n"
        "Các namespace src/ trong ZIP là runtime đi kèm, không cần P01/P02/P03 hay dữ liệu gốc. "
        "Ngân sách/doanh thu là USD danh nghĩa. year bắt buộc; năm chưa có CPI cần cpi_multiplier. "
        "high_roi_score dùng ROI >= 1; prob_blockbuster dùng ROI >= 2.5. "
        "expected_roi_pct là ROI suy ra từ doanh thu điểm, không phải mô hình lợi nhuận ròng. "
        "Khoảng P10/P90 được đánh giá coverage thực nghiệm; không bảo đảm 80% cho tương lai. "
        "SHAP giải thích raw output của cây, trước hiệu chỉnh. "
        "Đây là mô hình hồi cứu. Việc chọn bàn giao không đồng nghĩa đạt toàn bộ tiêu chí hiệu năng; "
        "xem performance_acceptance, validation_metrics và remaining_performance_checks trong manifest. "
        "Các chỉ số và tiêu chí còn thiếu trong manifest được lấy từ báo cáo của chính bundle, "
        "không gán sẵn theo một bộ dữ liệu.\n"
    )
    archive_path = output_dir / ARCHIVE_NAME
    with zipfile.ZipFile(archive_path, "w" if overwrite else "x", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("training_plan.joblib", model_bytes)
        archive.writestr("predictor.py", predictor_bytes)
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False))
        archive.writestr("README.md", readme)
        archive.writestr("requirements-inference.txt", dependencies)
        archive.writestr("src/__init__.py", "")
        archive.writestr("src/04_box_office_prediction/__init__.py", "")
        for name in ("models.py", "preprocessing.py", "history_audit.py"):
            archive.write(runtime_dir / name, arcname="src/04_box_office_prediction/" + name)
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP v2 bi loi CRC.")
    checksum = {"file": archive_path.name, "sha256": sha256(archive_path)}
    (output_dir / (ARCHIVE_NAME + ".sha256.json")).write_text(json.dumps(checksum, indent=2) + "\n", encoding="utf-8")
    (output_dir / "README.md").write_text(readme, encoding="utf-8")
    return archive_path


# Giải nén ZIP bàn giao vào thư mục tạm, đối chiếu checksum và kiểm thử dự báo cùng TreeSHAP trong
# tiến trình Python -I cô lập.
def verify_standalone_delivery(archive_path, predictor, movie):
    """Kiểm tra ZIP và TreeSHAP trong Python -I, không thấy dữ liệu repo."""
    import sys
    import tempfile
    archive_path = Path(archive_path)
    expected = json.loads(archive_path.with_name(archive_path.name + ".sha256.json").read_text(encoding="utf-8"))
    if expected["sha256"] != sha256(archive_path):
        raise ValueError("Checksum ZIP ban giao khong khop.")
    with tempfile.TemporaryDirectory(prefix="verify-", dir=archive_path.parent) as tmp:
        root = Path(tmp).resolve()
        if not root.is_relative_to(archive_path.parent.resolve()):
            raise ValueError("Thu muc kiem tra phai nam trong staging ban giao.")
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                if not (root/member.filename).resolve().is_relative_to(root):
                    raise ValueError("Duong dan ngoai ZIP staging.")
            manifest=json.loads(archive.read("manifest.json"))
            if hashlib.sha256(archive.read("training_plan.joblib")).hexdigest()!=manifest["bundle_sha256"]:
                raise ValueError("Checksum model trong ZIP khong khop.")
            archive.extractall(root)
        script = """
import sys,json,shap,numpy as np
sys.path.insert(0,'.')
from predictor import BoxOfficePredictor
p=BoxOfficePredictor('training_plan.joblib')
movie=json.loads(sys.argv[1])
checks={}
for task in ('revenue','breakeven','roi','blockbuster'):
    tree,X,names=p.get_tree_explainer_bundle(task)
    X=X.iloc[:3]
    e=shap.TreeExplainer(tree)(X)
    margin=tree.predict(X,raw_score=True) if hasattr(tree,'booster_') else np.asarray(tree.predict(X,prediction_type='RawFormulaVal')).reshape(-1)
    error=float(np.max(np.abs(e.values.sum(axis=1)+e.base_values-margin)))
    np.testing.assert_allclose(e.values.sum(axis=1)+e.base_values,margin,atol=1e-6,rtol=1e-6)
    checks[task]={'passed':True,'movies':len(X),'max_abs_additivity_error':error}
result={'prediction':p.predict_one_raw(movie),'tree_shap':checks}
if p.bundle.get('sparse_input_model'):
    sparse=p.for_input_profile('sparse')
    sparse_checks={}
    for task in ('revenue','breakeven','roi','blockbuster'):
        tree,X,names=sparse.get_tree_explainer_bundle(task)
        X=X.iloc[:3]
        e=shap.TreeExplainer(tree)(X)
        margin=tree.predict(X,raw_score=True) if hasattr(tree,'booster_') else np.asarray(tree.predict(X,prediction_type='RawFormulaVal')).reshape(-1)
        np.testing.assert_allclose(e.values.sum(axis=1)+e.base_values,margin,atol=1e-6,rtol=1e-6)
        sparse_checks[task]={'passed':True,'features':len(names)}
    result['sparse_prediction']=sparse.predict_one_raw(movie)
    result['sparse_tree_shap']=sparse_checks
print(json.dumps(result,allow_nan=False))
"""
        result=subprocess.run([sys.executable,"-I","-X","utf8","-c",script,json.dumps(movie)],
            cwd=root,capture_output=True,text=True,encoding="utf-8",check=True)
        evidence=json.loads(result.stdout)
        if evidence["prediction"]!=predictor.predict_one_raw(movie):
            raise ValueError("Ket qua ZIP standalone khong khop model nguon.")
        if predictor.bundle.get("sparse_input_model") and evidence.get("sparse_prediction") != predictor.for_input_profile("sparse").predict_one_raw(movie):
            raise ValueError("Sparse profile trong ZIP khong khop model nguon.")
    return {"standalone_zip_round_trip":True,"tree_shap":evidence["tree_shap"],
            "archive_sha256":sha256(archive_path),"model_sha256":manifest["bundle_sha256"],
            "sparse_tree_shap": evidence.get("sparse_tree_shap"),
            "scope":"Isolated Python -I in extracted ZIP, same installed environment, no source datasets."}


# Kiểm tra chốt bảo toàn hiệu năng của bản tinh chỉnh hãng phim, cập nhật tài liệu validation/biểu
# đồ và đóng gói lại bản bàn giao.
def publish_studio_refinement(bundle_path, output_dir=DEFAULT_OUTPUT):
    """Xuất bundle đã qua chốt bảo toàn, cập nhật số liệu và hình của bản chọn."""
    from copy import deepcopy
    from datetime import datetime, timezone
    import numpy as np
    import pandas as pd
    from . import run_all, experiments, models, error_analysis, classification_selection

    bundle_path, output_dir = Path(bundle_path), Path(output_dir)
    docs = REPO_ROOT / "docs/04_p04"
    document_path = docs / "ket_qua_validation.json"
    document = json.loads(document_path.read_text(encoding="utf-8"))
    candidate = BoxOfficePredictor(bundle_path)
    if not candidate.bundle.get("blockbuster_refinement"):
        raise ValueError("Can bundle co blockbuster_refinement da duoc nghiem thu.")
    stage = bundle_path.parent
    reference = BoxOfficePredictor(stage / "reference.joblib")
    report = json.loads((stage / "model_selection.json").read_text(encoding="utf-8"))
    raw, y, _, meta, valid, vy, _, vm, _, ctx = experiments.load_retrospective_study_data(enriched=True)
    features, prediction, labels, report = run_all.evaluate_bundle(candidate, valid, vy, report)
    reference_features = reference.feature_builder.transform(valid)
    previous_prediction = reference.predict(reference_features)
    protected = ["revenue_usd", "revenue_usd_p10", "revenue_usd_p90", "prob_breakeven", "prob_high_roi", "is_high_roi"]
    pd.testing.assert_frame_equal(previous_prediction[protected], prediction[protected])
    acceptance = report["acceptance_comparisons"]
    remaining = [r for r in acceptance["checks"] if not r["passed"]]
    old_report = json.loads((stage / "reference_report.json").read_text(encoding="utf-8"))
    guard = run_all.replacement_guard(report, old_report)
    if not guard["replace_reference"]:
        raise ValueError("Bao cao khong dat chot bao toan ket qua.")
    report["acceptance"].update(default_uses_candidate=True, all_commit3_gates_passed=bool(report["acceptance"]["performance_passed"]))
    candidate.bundle["data"]["performance_acceptance"] = {
        "passed": acceptance["passed"], "total": acceptance["total"], "remaining_checks": [r["name"] for r in remaining]}
    candidate.bundle["report"] = report
    joblib.dump(candidate.bundle, bundle_path, compress=3)
    report["verification"].update(bundle_sha256=sha256(bundle_path), default_is_candidate=True,
                                  default_predictor_works=True, stage_only=False,
                                  note="Studio refinement promoted after preserving all previously passed checks.")
    run_all.write_json(stage / "model_selection.json", report)
    selected = BoxOfficePredictor(bundle_path)
    # Use the recorded same-snapshot baseline predictions. Refresh the selected model's scores.
    bank = None
    bank_path = None
    for path in sorted((Path(__file__).parent / "artifacts/pipeline").glob("*/benchmark-*.joblib")):
        item = joblib.load(path)
        current = item.get("families", {}).get("Selected GBDT", {})
        if (len(item.get("actual_log", [])) == len(vy) and np.allclose(item["actual_log"], vy)
                and np.array_equal(item["years"], vm.year.to_numpy())
                and np.allclose(current.get("log_revenue", []), prediction.predicted_log_revenue)):
            bank, bank_path = deepcopy(item), path
            break
    if bank is None:
        bank = run_all.benchmark(raw, y, meta, valid, vy, vm, ctx["parameters"], report, selected)
    bank["families"]["Selected GBDT"].update(
        log_revenue=prediction.predicted_log_revenue.to_numpy(), probability=prediction.prob_blockbuster.to_numpy(),
        classification_method="Calibrated studio CatBoost blend with preserved parent ROI probabilities",
        selection="Studio configuration/calibration/threshold selected on train; release guard on repeatedly inspected validation.",
        train_oof_blockbuster_ap=None)
    bank["notes"].append("Baseline family predictions reused for the same target/year snapshot; selected classifier refreshed. Selected OOF AP is not inferred from an individual component.")
    comparison = run_all.bootstrap_benchmark(bank)
    importance = document["pipeline"]["feature_importance"]
    figures = stage / "figures"
    scenarios = run_all.generate_extended_publication_figures(selected, features, vy, vm, figures,
                                                              bank=bank, comparison=comparison, importance=importance)
    figure_checks = run_all.validate_figure_files(figures)
    archive = build_delivery(bundle_path, stage / "release", overwrite=True, selected=True)
    standalone = verify_standalone_delivery(archive, selected,
        {"year": int(vm.year.median()), "budget_usd": 12_000_000, "runtime_minutes": 110, "release_month": 6,
         "genre": "Action", "company": "Warner Bros."})
    revenue_table = error_analysis.revenue_error_table(selected, features, vy, vm)
    revenue_summary = error_analysis.summarize_revenue_errors(revenue_table)
    roi_table = classification_selection.roi_validation_table(selected, features, labels["blockbuster"], vm, task="blockbuster")
    roi_summary = classification_selection.summarize_roi_validation(roi_table)
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read("manifest.json"))
    document["previous_selected_model"] = document["selected_model"]
    document["selected_model"] = {
        "study": "studio_refinement_train_oof", "model_version": selected.bundle["model_version"],
        "archive": (output_dir / ARCHIVE_NAME).relative_to(REPO_ROOT).as_posix(), "archive_sha256": sha256(archive),
        "source_bundle_sha256": sha256(bundle_path), "release_model_sha256": manifest["bundle_sha256"],
        "default_predictor_uses_selected_model": True, "performance_acceptance_passed": bool(report["acceptance"]["performance_passed"]),
        "all_commit3_gates_passed": bool(report["acceptance"]["all_commit3_gates_passed"]),
        "acceptance_comparisons": {"passed": acceptance["passed"], "total": acceptance["total"]},
        "results_key": "commit3_candidate", "remaining_checks": remaining, "mode": "retrospective",
        "pre_release_verified": False, "independent_test_evaluation_performed": False,
    }
    report["verification"].update(standalone)
    report["verification"]["bundle_sha256"] = sha256(bundle_path)
    document["commit3_candidate"] = report
    document["revenue"] = {"split": "validation", "overall": revenue_summary}
    document["roi"] = {"split": "validation", "roi_cutoff": 2.5, **roi_summary}
    document["pipeline"].update(model_comparison=comparison, scenarios=scenarios, figures=figure_checks)
    document["pipeline"]["selected_model_refresh"] = {
        "kind": "Studio classifier only; revenue and intervals preserved",
        "baseline_bank": str(bank_path.relative_to(REPO_ROOT)) if bank_path else None,
        "baseline_bank_sha256": sha256(bank_path) if bank_path else None,
        "selected_inputs": len(features.columns), "new_studio_tree_features": 117, "release_guard": guard}
    document["studio_refinement_release"] = {
        "published_at": datetime.now(timezone.utc).isoformat(), "standalone": standalone, "guard": guard,
        "protected_outputs_exact": protected, "legacy_numeric_fallback": True,
        "tree_shap_scope": candidate.bundle["blockbuster_refinement"]["explanation_scope"],
        "source_checkpoint_sha256": candidate.bundle["blockbuster_refinement"]["checkpoint_sha256"],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    training = Path(__file__).parent / "artifacts/training"
    training.mkdir(parents=True, exist_ok=True)
    for directory in (docs / "figures", Path(__file__).parent / "outputs/figures"):
        directory.mkdir(parents=True, exist_ok=True)
        for name in run_all.FIGURES:
            shutil.copy2(figures / name, directory / name)
    for name in (ARCHIVE_NAME, ARCHIVE_NAME + ".sha256.json", "README.md"):
        destination = output_dir / name
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        shutil.copy2(stage / "release" / name, temporary)
        temporary.replace(destination)
    shutil.copy2(bundle_path, training / "training_plan.joblib")
    run_all.write_json(training / "model_selection.json", report)
    revenue_table.to_csv(training / "validation_predictions.csv", index=False)
    roi_table.to_csv(training / "roi_predictions.csv", index=False)
    run_all.write_json(document_path, document)
    actual = BoxOfficePredictor()
    pd.testing.assert_frame_equal(actual.predict(features), prediction)
    print("PUBLISHED", actual.bundle["model_version"], acceptance["passed"], "/", acceptance["total"], flush=True)
    return document


# Điểm vào CLI phân tích tham số dòng lệnh và thực thi quy trình đóng gói bàn giao P04.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", default=str(DEFAULT_BUNDLE), help="Bundle tin cay da huan luyen")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT), help="Thu muc moi chua ban giao")
    parser.add_argument("--overwrite", action="store_true", help="Cap nhat cac tep ban giao trong thu muc da co")
    parser.add_argument("--selected", action="store_true", help="Danh dau la model duoc chon ban giao; khong thay gate hieu nang")
    parser.add_argument("--publish-studio-refinement", action="store_true", help="Cập nhật bản studio đã nghiệm thu, số liệu và hình")
    args = parser.parse_args()
    if args.publish_studio_refinement:
        publish_studio_refinement(args.bundle, args.output_dir)
    else:
        print(build_delivery(args.bundle, args.output_dir, overwrite=args.overwrite, selected=args.selected))


if __name__ == "__main__":
    main()
