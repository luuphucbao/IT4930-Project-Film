# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/setup/inspect_setup.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Kiểm kê môi trường Python, phiên bản thư viện, toàn vẹn tệp nguồn
#            Parquet/DuckDB và xuất báo cáo setup_inventory.json/.md chỉ đọc.
# ==============================================================================

"""Inspect the actual group snapshot without changing any source data.

Outputs are local setup evidence, not completed P02 contracts or feature marts.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Installed Evidently 0.7.23 checks this variable before sending telemetry.
os.environ.setdefault("DO_NOT_TRACK", "1")

import duckdb
import numpy as np
import pandas as pd
import pandera.pandas as pa
import pyarrow.parquet as pq
from evidently import Report
from evidently.presets import DataDriftPreset
from pandera.typing import Series

from prepare_data import ARTIFACT_DIR, CHECKSUM_FILE, DEFAULT_MANIFEST, REPO_ROOT, confined_path, load_manifest, sha256_file, write_json
from build_local_catalog import catalog_spec, verify_catalog


# Thực thi lệnh git tại thư mục gốc kho mã và trả về chuỗi kết quả đầu ra.
def git_value(*args: str) -> str:
    result = subprocess.run(["git", "-C", str(REPO_ROOT), *args], capture_output=True, text=True, check=True)
    return result.stdout.strip()


# Chạy kiểm tra nhanh tương thích API của Pandera và Evidently trên dữ liệu
# giả lập để xác nhận môi trường hoạt động và tắt telemetry.
def smoke_libraries() -> dict:
    # Explicitly synthetic samples: verify API compatibility, not project quality.
    class EnvironmentProbe(pa.DataFrameModel):
        movie_key: Series[int] = pa.Field(unique=True)
        rating: Series[float] = pa.Field(ge=0.5, le=5.0)

    valid = pd.DataFrame({"movie_key": [1, 2], "rating": [3.5, 5.0]})
    EnvironmentProbe.validate(valid, lazy=True)
    invalid = pd.DataFrame({"movie_key": [1, 1], "rating": [3.5, 99.0]})
    try:
        EnvironmentProbe.validate(invalid, lazy=True)
    except pa.errors.SchemaErrors:
        invalid_rejected = True
    else:
        raise RuntimeError("Pandera API probe did not reject a deliberately invalid synthetic sample.")
    reference = pd.DataFrame({"synthetic_value": np.linspace(0, 1, 200)})
    current = pd.DataFrame({"synthetic_value": np.linspace(0, 2, 200)})
    result = Report([DataDriftPreset()]).run(reference_data=reference, current_data=current)
    output = ARTIFACT_DIR / "SYNTHETIC_environment_probe.html"
    result.save_html(str(output))
    return {
        "sample_kind": "synthetic API probe, not a real-data experiment",
        "pandera_valid_sample_passed": True,
        "pandera_invalid_sample_rejected": invalid_rejected,
        "evidently_report_saved": output.name,
        "telemetry_disabled": os.environ.get("DO_NOT_TRACK") is not None,
    }


# Mở tệp DuckDB nguồn ở chế độ chỉ đọc, kiểm tra khả năng truy vấn từng bảng/view
# và đối chiếu SHA-256 trước-sau để đảm bảo tệp không bị thay đổi.
def inspect_database(path: Path) -> dict:
    report = {"path": path.relative_to(REPO_ROOT).as_posix(), "read_only": True, "catalog_opened": False, "relations": []}
    before = sha256_file(path)
    try:
        with duckdb.connect(str(path), read_only=True) as connection:
            connection.execute("SET memory_limit = '2GB'")
            report["catalog_opened"] = True
            relations = connection.execute("SELECT table_schema, table_name, table_type FROM information_schema.tables ORDER BY table_schema, table_name").fetchall()
            for schema, name, kind in relations:
                identifier = '"' + schema.replace('"', '""') + '"."' + name.replace('"', '""') + '"'
                item = {"schema": schema, "name": name, "kind": kind}
                try:
                    item["rows"] = connection.execute(f"SELECT count(*) FROM {identifier}").fetchone()[0]
                    item["queryable"] = True
                except duckdb.Error as error:
                    item["queryable"] = False
                    item["error"] = str(error)
                report["relations"].append(item)
    except duckdb.Error as error:
        report["error"] = str(error)
    report["sha256_before"] = before
    report["sha256_after"] = sha256_file(path)
    report["source_unchanged"] = before == report["sha256_after"]
    return report


# Kiểm kê toàn bộ tệp nguồn theo manifest, cơ sở dữ liệu gốc, catalog cục bộ và
# phiên bản thư viện rồi ghi báo cáo setup_inventory.json và setup_inventory.md.
def inspect(manifest_path: Path, local_catalog: Path | None = None) -> dict:
    manifest = load_manifest(manifest_path)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    problems = []
    warnings = []
    ledger = json.loads(CHECKSUM_FILE.read_text(encoding="utf-8")) if CHECKSUM_FILE.exists() else {}
    baseline = {entry["path"]: entry for entry in ledger.get("files", [])}
    if sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        problems.append("Use isolated .venv with Python 3.12 for this Windows lockfile.")
    if ledger.get("source_manifest_sha256") != sha256_file(manifest_path):
        problems.append("Download ledger is missing or does not match the source manifest.")
    for entry in manifest["files"]:
        path = confined_path(entry["path"])
        item = {"path": entry["path"], "file_id": entry["file_id"], "expected_bytes": entry["size_bytes"]}
        if not path.exists():
            item["status"] = "missing"
            problems.append(f"Missing {entry['path']}")
        else:
            item["actual_bytes"] = path.stat().st_size
            item["sha256"] = sha256_file(path)
            prior = baseline.get(entry["path"])
            if not prior or prior.get("sha256") != item["sha256"] or prior.get("file_id") != entry["file_id"]:
                problems.append(f"Snapshot baseline missing or changed: {entry['path']}")
            if item["actual_bytes"] != item["expected_bytes"]:
                item["status"] = "size_mismatch"
                problems.append(f"Size mismatch {entry['path']}")
            elif path.suffix == ".parquet":
                try:
                    parquet = pq.ParquetFile(path)
                    item.update({
                        "status": "footer_readable",
                        "rows": parquet.metadata.num_rows,
                        "row_groups": parquet.metadata.num_row_groups,
                        "schema": [{"name": field.name, "type": str(field.type), "nullable": field.nullable} for field in parquet.schema_arrow],
                    })
                except Exception as error:
                    item["status"] = "unreadable"
                    item["error"] = str(error)
                    problems.append(f"Unreadable {entry['path']}")
            else:
                item["status"] = "present"
        files.append(item)
    database_path = REPO_ROOT / "data/movie_lakehouse.duckdb"
    database = inspect_database(database_path) if database_path.exists() else {"catalog_opened": False, "error": "missing source DB"}
    if not database["catalog_opened"] or not database.get("source_unchanged", False):
        problems.append("Source DuckDB catalog unavailable or changed.")
    local_database = None
    local_verified = False
    spec = {}
    if local_catalog is not None:
        try:
            local_catalog = local_catalog.resolve()
            if not local_catalog.is_relative_to(ARTIFACT_DIR.resolve()) or local_catalog.suffix != ".duckdb":
                raise ValueError("Local catalog must be under ignored artifacts/setup/.")
            spec, _ = catalog_spec(manifest_path)
            mapped = verify_catalog(local_catalog, spec)
            local_database = {"path": local_catalog.relative_to(REPO_ROOT).as_posix(), "read_only": True, "relations": mapped, "local_only": True}
            local_verified = True
        except (OSError, ValueError, KeyError, duckdb.Error) as error:
            problems.append(f"Local catalog verification failed: {error}")
    for relation in database.get("relations", []):
        if relation.get("queryable", False):
            continue
        # Only this precise missing-external-file failure can be worked around.
        # Other query failures, changed sources and wrong mappings remain errors.
        match = re.fullmatch(r'IO Error: No files found that match the pattern "([^"]+)"\s*', relation.get("error", ""))
        entry = spec.get(relation["name"])
        expected_suffix = "/" + entry["path"].relative_to(REPO_ROOT).as_posix() if entry else None
        if local_verified and relation["schema"] == "main" and relation["kind"] == "VIEW" and match and re.match(r"^[A-Za-z]:/", match.group(1)) and expected_suffix and match.group(1).endswith(expected_suffix):
            warnings.append(f"Source view {relation['name']} has a missing absolute external path; verified local catalog provides its unchanged Parquet.")
        else:
            problems.append(f"Source relation {relation['name']} cannot be queried; no verified workaround for this error.")
    versions = {name: importlib.metadata.version(name) for name in ["duckdb", "pandas", "pyarrow", "numpy", "pandera", "evidently", "pytest", "gdown"]}
    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "branch": git_value("branch", "--show-current"),
        "commit": git_value("rev-parse", "HEAD"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "isolated_venv": sys.prefix != sys.base_prefix,
        "versions": versions,
        "files": files,
        "database": database,
        "local_database": local_database,
        "local_catalog_ready": local_verified,
        "environment_probe": smoke_libraries(),
        "problems": problems,
        "warnings": warnings,
        "scope_note": "Footer/schema inspection and API smoke checks only; full P02 contracts, leakage tests and feature marts are not implemented.",
    }
    write_json(ARTIFACT_DIR / "setup_inventory.json", report)
    lines = ["# Kiểm kê setup P02 — kết quả máy chạy", "", f"- Python: {report['python']}", f"- Branch: `{report['branch']}`", f"- Commit lúc kiểm kê: `{report['commit']}`", f"- Môi trường riêng: {report['isolated_venv']}", "- Kiểm tra footer không chứng minh toàn bộ dữ liệu hợp lệ.", "- Các mẫu Pandera/Evidently ở đây là dữ liệu giả lập để kiểm tra API.", "", "| File | Số dòng từ footer | Trạng thái |", "|---|---:|---|"]
    lines.extend(f"| `{file['path']}` | {file.get('rows', '—')} | {file['status']} |" for file in files)
    lines.extend(["", "## DuckDB nguồn", "", f"- Mở read-only: {database['catalog_opened']}", f"- Hash nguồn không đổi: {database.get('source_unchanged', False)}", "", "| Relation | Số dòng | Query được |", "|---|---:|---|"])
    lines.extend(f"| `{relation['schema']}.{relation['name']}` | {relation.get('rows', '—')} | {relation.get('queryable', False)} |" for relation in database.get("relations", []))
    if local_database:
        lines.extend(["", "## Catalog local riêng", "", f"- Path: `{local_database['path']}`", f"- Mapping và counts đã kiểm: {len(local_database['relations'])} views", "- DB nguồn vẫn giữ nguyên; file local phải tạo lại nếu di chuyển checkout."])
    lines.extend(["", "## Cảnh báo nguồn", ""] + ([f"- {warning}" for warning in warnings] or ["Không có cảnh báo đường dẫn nguồn."]))
    lines.extend(["", "## Vấn đề cần xử lý", ""] + ([f"- {problem}" for problem in problems] or ["Không phát hiện vấn đề trong phạm vi kiểm tra setup."]))
    (ARTIFACT_DIR / "setup_inventory.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"files": len(files), "database_catalog_opened": database["catalog_opened"], "source_relations_queryable": sum(bool(r.get("queryable")) for r in database.get("relations", [])), "local_relations_verified": len(local_database["relations"]) if local_database else 0, "source_path_warnings": len(warnings), "problems": problems, "versions": versions, "report": str(ARTIFACT_DIR / "setup_inventory.json")}, ensure_ascii=False, indent=2))
    return report


# Giao diện dòng lệnh chạy kiểm kê môi trường setup và trả về mã thoát theo cờ strict.
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--local-catalog", type=Path, help="Verify a separate local catalog; retain known source-path errors as warnings.")
    parser.add_argument("--strict", action="store_true", help="Fail if setup inspection detects unavailable/mismatched source files or DB relations.")
    args = parser.parse_args()
    report = inspect(args.manifest.resolve(), args.local_catalog)
    return 1 if args.strict and report["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
