# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/export_delivery.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Xuất gói bàn giao ZIP đã biên tập loại bỏ dữ liệu thô nhạy cảm từ
#            một phiên chạy P02 đã xác minh kèm tệp kiểm chứng SHA-256 độc lập.
# ==============================================================================

"""Export a verified P02 run as a redacted, independently readable team ZIP.

Only named publication artifacts cross this boundary. Source datasets, bounded
row diagnostics, working-tree paths and run logs are never included.
"""
from __future__ import annotations

import argparse
import copy
import html
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import uuid
import zipfile

from .consumer import inspect_handoff
from .runtime import (ARTIFACT_ROOT, LEGACY_REQUIRED_OUTPUTS, REQUIRED_OUTPUTS, artifact_path,
                      load_completed_run, sha256_file, utc_now, write_json)


COPY_ALLOWLIST = frozenset({
    "features/movie_features_snapshot.parquet", "features/feature_catalog.json",
    "features/temporal_audit.json", "features/feature_store.duckdb",
    "features/trusted_franchise_membership.parquet",
    "features/p04_candidate_allowlist.json", "features/p04_candidate_features.parquet",
    "drift/summary.json", "drift/report.html", "drift/evidently_report.html",
    "drift/reference_manifest.json", "drift/current_manifest.json",
    "drift/ratings/summary.json", "drift/ratings/report.html",
    "drift/ratings/reference_manifest.json", "drift/ratings/current_manifest.json",
    "drift/ratings/evidently_report.html",
})
REGENERATED_OUTPUTS = frozenset({"quality/summary.json", "quality/quarantine.json", "quality/report.html"})
MAX_ARCHIVE_BYTES = 95_000_000
CHECK_FIELDS = frozenset({"name", "table", "check_id", "status", "severity", "count",
                         "denominator", "rows_checked", "violation_count", "scope", "dimension"})


# Sao chép, kiểm tra CRC/SHA-256 và công bố đồng thời cặp tệp ZIP cùng sidecar
# checksum bằng hard-link độc quyền, tự động hoàn tác nếu xảy ra lỗi.
def _publish_pair(archive: Path, output: Path, checksum_path: Path, checksum: dict) -> None:
    """Prepare and validate both files before exclusive publication on one volume.

    Hard links fail if the destination exists on Windows and POSIX. A failed
    second publication rolls back only the link created by this invocation.
    """
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".p02_delivery_", dir=output.parent) as temporary:
        staged_archive = Path(temporary) / output.name
        staged_checksum = Path(temporary) / checksum_path.name
        with staged_archive.open("xb") as target, archive.open("rb") as source:
            shutil.copyfileobj(source, target)
        with staged_checksum.open("x", encoding="utf-8") as stream:
            json.dump(checksum, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
        if sha256_file(staged_archive) != checksum["sha256"] or staged_archive.stat().st_size != checksum["size_bytes"]:
            raise ValueError("Prepared delivery archive checksum differs")
        with zipfile.ZipFile(staged_archive) as zipped:
            if zipped.testzip() is not None:
                raise ValueError("Prepared delivery ZIP failed CRC validation")
        if json.loads(staged_checksum.read_text(encoding="utf-8")) != checksum:
            raise ValueError("Prepared delivery sidecar differs")
        published = []
        try:
            for source, destination in ((staged_archive, output), (staged_checksum, checksum_path)):
                os.link(source, destination)
                published.append((source, destination))
        except BaseException:
            for source, destination in reversed(published):
                # Preserve a concurrent replacement: only unlink our own inode.
                if destination.exists() and os.path.samefile(source, destination):
                    destination.unlink()
            raise


# Lọc đệ quy từ điển chỉ số, chỉ giữ lại giá trị số hữu hạn/boolean và loại bỏ
# mọi trường chứa mẫu dòng, văn bản thô hoặc đường dẫn nhạy cảm.
def _numeric_metrics(value):
    """Keep aggregate numbers only; never pass text, lists or row-shaped samples."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)) and math.isfinite(value):
        return value
    if isinstance(value, dict):
        return {key: filtered for key, item in value.items()
                if isinstance(key, str) and not any(word in key.lower() for word in ("example", "sample", "detail", "user", "path", "raw"))
                and (filtered := _numeric_metrics(item)) is not None}
    return None


# Biên tập báo cáo chất lượng dữ liệu gốc, chỉ giữ lại kết quả kiểm tra tổng hợp
# và chỉ số số học đã lọc để phù hợp bàn giao cho nhóm.
def sanitize_quality(original: dict) -> dict:
    checks = []
    for check in original.get("checks", []):
        safe = {key: value for key, value in check.items() if key in CHECK_FIELDS
                and isinstance(value, (str, int, float, bool))}
        if "metrics" in check:
            safe["metrics"] = _numeric_metrics(check["metrics"])
        checks.append(safe)
    summary = {key: original[key] for key in (
        "status", "fatal_failures", "warning_checks", "contract_version", "checked_at_utc", "sample_rows"
    ) if key in original}
    summary.update({"checks": checks, "redacted": True,
                    "redaction_policy": "Aggregate check evidence only; row examples, raw details and sample records omitted. Sources and original run unchanged.",
                    "outputs": {"summary": "summary.json", "quarantine": "quarantine.json", "html": "report.html"}})
    return summary


# Trích xuất phần tóm tắt an toàn của kết quả đặc trưng hoặc trôi dữ liệu, chỉ
# giữ lại số liệu tổng hợp và đường dẫn nằm trong danh sách cho phép.
def _result_summary(original: dict, allowed_paths: set[str]) -> dict:
    safe = {key: original[key] for key in (
        "status", "actual_feature_count", "implemented_feature_count", "row_count",
        "asof_status", "eligible_features", "evidently_status"
    ) if key in original}
    if "diagnostics" in original:
        safe["diagnostics"] = _numeric_metrics(original["diagnostics"])
    for key in ("summary", "report"):
        if original.get(key) in allowed_paths:
            safe[key] = original[key]
    if "output_paths" in original:
        safe["output_paths"] = {key: value for key, value in original["output_paths"].items() if value in allowed_paths}
    return safe


# [P02-DELIVERY-EXPORT] Đóng gói ZIP bàn giao kiểm chứng SHA-256, loại bỏ dòng thô nhạy cảm & chống giả mạo
def export_delivery(run_dir: Path, output: Path, staging_root: Path | None = None) -> dict:
    """Return archive/checksum paths; refuse tampered runs and existing outputs."""
    run_dir, output = Path(run_dir).resolve(), Path(output).resolve()
    checksum_path = output.with_name(output.name + ".sha256.json")
    if output.suffix.lower() != ".zip":
        raise ValueError("Delivery output must be a .zip file")
    if output.is_relative_to(run_dir) or checksum_path.is_relative_to(run_dir):
        raise ValueError("Delivery output must not modify the original run")
    if output.exists() or checksum_path.exists():
        raise FileExistsError("Delivery archive/checksum already exists; refusing overwrite")
    origin = load_completed_run(run_dir)
    inspect_handoff(run_dir)
    origin_manifest_hash = sha256_file(run_dir / "manifest.json")
    origin_marker_hash = sha256_file(run_dir / "COMPLETED.json")
    published_paths = {entry["path"] for entry in origin["outputs"]}
    copied_paths = published_paths & COPY_ALLOWLIST
    deliverable_paths = copied_paths | REGENERATED_OUTPUTS
    required = REQUIRED_OUTPUTS if origin.get("artifact_contract_version", 1) == 2 else LEGACY_REQUIRED_OUTPUTS
    if not required <= deliverable_paths:
        raise ValueError("Required outputs are not in the explicit delivery allowlist")
    origin_quality = json.loads((run_dir / "quality/summary.json").read_text(encoding="utf-8"))
    quality = sanitize_quality(origin_quality)
    delivery_id = "delivery-" + uuid.uuid4().hex[:20]
    stage_root = Path(staging_root or ARTIFACT_ROOT).resolve()
    stage_root.mkdir(parents=True, exist_ok=True)
    if stage_root.is_relative_to(run_dir):
        raise ValueError("Delivery staging must not modify the original run")
    with tempfile.TemporaryDirectory(prefix="delivery_stage_", dir=stage_root) as temporary:
        stage = Path(temporary).resolve()
        if not stage.is_relative_to(stage_root):
            raise ValueError("Delivery staging escaped its root")
        delivery = stage / delivery_id
        delivery.mkdir()
        for relative in sorted(copied_paths):
            source, target = artifact_path(run_dir, relative), artifact_path(delivery, relative)
            if source.is_symlink():
                raise ValueError("Delivery refuses artifact symlinks")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        write_json(delivery / "quality/summary.json", quality)
        quarantine = [{**check, "redacted": True} for check in quality["checks"] if check.get("status") != "PASS"]
        write_json(delivery / "quality/quarantine.json", {"redacted": True, "scope": "aggregate metadata only; original source rows retained", "checks": quarantine})
        escaped = html.escape(json.dumps(quality, ensure_ascii=False, indent=2, allow_nan=False))
        (delivery / "quality/report.html").write_text(
            "<!doctype html><html lang='vi'><meta charset='utf-8'><title>P02 Team Quality</title>"
            "<body><h1>P02 — Aggregate quality evidence</h1><p>Row examples and raw details removed for team delivery.</p><pre>"
            + escaped + "</pre></body></html>", encoding="utf-8")
        # Preserve relative supplied provenance, never private working-tree text.
        sources = []
        for item in origin.get("source_files", []):
            relative = item["path"]
            artifact_path(delivery, relative)
            if not relative.startswith("data/"):
                raise ValueError("Source provenance path must be relative to data/")
            sources.append({key: item[key] for key in ("path", "file_id", "size_bytes", "modified_time", "sha256") if key in item})
        code = {key: copy.deepcopy(origin.get("code", {}).get(key)) for key in
                ("git_head", "branch", "source_code_sha256", "lock_sha256") if key in origin.get("code", {})}
        for relative in code.get("source_code_sha256", {}):
            artifact_path(delivery, relative)
        outputs = [{"path": path.relative_to(delivery).as_posix(), "size_bytes": path.stat().st_size,
                    "sha256": sha256_file(path)} for path in sorted(delivery.rglob("*")) if path.is_file()]
        manifest = {key: copy.deepcopy(origin[key]) for key in (
            "schema_version", "artifact_contract_version", "source_snapshot_id", "feature_version", "source_files_unchanged", "config"
        ) if key in origin}
        manifest.update({"run_id": delivery_id, "published_at_utc": utc_now(), "source_files": sources,
                         "code": code, "outputs": outputs,
                         "results": {"quality": quality, **{name: _result_summary(origin.get("results", {}).get(name, {}), deliverable_paths) for name in ("features", "drift")}},
                         "delivery": {"origin_run_id": origin["run_id"], "origin_manifest_sha256": origin_manifest_hash,
                                      "exporter_sha256": sha256_file(Path(__file__)),
                                      "origin_completed_sha256": origin_marker_hash,
                                      "redactions": ["quality row examples/raw details/samples", "quality HTML rebuilt", "quarantine aggregate metadata only", "manifest working_tree_status", "unallowlisted artifacts/logs/run_state/raw source data"],
                                      "source_verification": "Original completed-run provenance retained; exporter verifies artifact checksums, not source datasets afresh."},
                         "limitations": ["Sanitized derivative of a verified P02 run; not a new data pipeline execution.", "Snapshot candidates remain unverified for pre-release prediction."]})
        write_json(delivery / "manifest.json", manifest)
        write_json(delivery / "COMPLETED.json", {"run_id": delivery_id, "manifest_sha256": sha256_file(delivery / "manifest.json"), "completed_at_utc": utc_now()})
        load_completed_run(delivery)
        handoff = inspect_handoff(delivery)
        files = [path for path in sorted(delivery.rglob("*")) if path.is_file()]
        if sum(path.stat().st_size for path in files) >= MAX_ARCHIVE_BYTES:
            raise ValueError("Delivery contents exceed the 95 MB bound")
        archive = stage / "delivery.zip"
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as zipped:
            for path in files:
                zipped.write(path, path.relative_to(stage).as_posix())
        if archive.stat().st_size >= MAX_ARCHIVE_BYTES:
            raise ValueError("Delivery archive exceeds the 95 MB bound")
        load_completed_run(run_dir)
        if sha256_file(run_dir / "manifest.json") != origin_manifest_hash or sha256_file(run_dir / "COMPLETED.json") != origin_marker_hash:
            raise ValueError("Original publication changed during delivery export")
        checksum = {"archive": output.name, "sha256": sha256_file(archive), "size_bytes": archive.stat().st_size,
                    "delivery_run_id": delivery_id, "manifest_sha256": sha256_file(delivery / "manifest.json"),
                    "origin_run_id": origin["run_id"], "origin_manifest_sha256": origin_manifest_hash,
                    "exporter_sha256": sha256_file(Path(__file__))}
        _publish_pair(archive, output, checksum_path, checksum)
    return {"archive": str(output), "checksum": str(checksum_path), "delivery_run_id": delivery_id,
            "size_bytes": checksum["size_bytes"], "sha256": checksum["sha256"], "rows": handoff["rows"], "status": "PASS"}


# Giao diện dòng lệnh đóng gói tệp ZIP bàn giao P02 và in thông tin kiểm chứng.
def main() -> int:
    parser = argparse.ArgumentParser(description="Create a verified, redacted P02 team delivery ZIP")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = export_delivery(args.run_dir, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
