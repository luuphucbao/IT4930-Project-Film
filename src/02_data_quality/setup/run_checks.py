# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/setup/run_checks.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Chạy bộ kiểm thử hồi quy P02 và kiểm thử nền P01 trên catalog cục bộ
#            kèm kiểm tra SQL metadata lớp Bronze, ghi bằng chứng test_results.json.
# ==============================================================================

"""Run P02 regressions and P01 baseline without writing the supplied database.

P01's metadata test loads every Bronze column, including 32M ratings, into
pandas. Deselect only that test and check its exact NULL predicates with SQL
over all 18 Bronze files instead. This is disclosed in the evidence report.
"""

from __future__ import annotations

import importlib
import os
import sys

os.environ.setdefault("DO_NOT_TRACK", "1")

import duckdb
import pytest

from build_local_catalog import DEFAULT_OUTPUT, catalog_spec, verify_catalog
from prepare_data import ARTIFACT_DIR, DEFAULT_MANIFEST, REPO_ROOT, confined_path, load_manifest, sha256_file, utc_now, write_json


class TestEvidence:
    # Khởi tạo bộ đếm kết quả kiểm thử pytest (đạt, lỗi, bỏ qua, lỗi thu thập, loại trừ).
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.errors = 0
        self.deselected = 0

    # Hook pytest ghi nhận số ca kiểm thử đạt, thất bại, bỏ qua hoặc lỗi thiết lập.
    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            self.passed += int(report.passed)
            self.failed += int(report.failed)
        self.skipped += int(report.skipped)
        self.errors += int(report.failed and report.when != "call")

    # Hook pytest cộng dồn số lỗi phát sinh trong giai đoạn thu thập ca kiểm thử.
    def pytest_collectreport(self, report):
        self.errors += int(report.failed)

    # Hook pytest ghi nhận số ca kiểm thử bị loại trừ bởi bộ lọc -k.
    def pytest_deselected(self, items):
        self.deselected += len(items)


# Xác minh nguồn bất biến, kiểm tra SQL metadata trên các tệp Bronze, thực thi
# pytest P01/P02 với catalog cục bộ và xuất báo cáo tổng hợp test_results.json.
def main() -> int:
    os.chdir(REPO_ROOT)
    sys.path.insert(0, str(REPO_ROOT))
    manifest = load_manifest(DEFAULT_MANIFEST)
    before = {entry["path"]: sha256_file(confined_path(entry["path"])) for entry in manifest["files"]}
    spec, _ = catalog_spec(DEFAULT_MANIFEST)
    verify_catalog(DEFAULT_OUTPUT, spec)
    metadata_checks = []
    with duckdb.connect(":memory:") as connection:
        connection.execute("SET memory_limit = '2GB'")
        connection.execute("SET threads = 2")
        for entry in manifest["files"]:
            if not entry["path"].startswith("data/01_bronze/"):
                continue
            path = confined_path(entry["path"]).as_posix().replace("'", "''")
            result = connection.execute(f"SELECT count(*), count(*) FILTER (WHERE _ingested_at IS NULL), count(*) FILTER (WHERE _source_file IS NULL) FROM read_parquet('{path}')").fetchone()
            metadata_checks.append({"path": entry["path"], "rows": result[0], "ingested_at_nulls": result[1], "source_file_nulls": result[2], "passed": result[1] == 0 and result[2] == 0})
    # Override only this Python process; do not edit P01 code or the source DB.
    config = importlib.import_module("src.01_data_pipeline.config")
    config.DUCKDB_PATH = DEFAULT_OUTPUT
    connection_module = importlib.import_module("src.01_data_pipeline.connection")
    connection_module.DUCKDB_PATH = ":memory:"
    evidence = TestEvidence()
    # The delivery boundary is part of P02's public artifact contract.
    targets = ["tests/test_01_pipeline", "tests/test_02_setup", "tests/test_02_quality",
               "tests/test_02_features", "tests/test_02_runtime", "tests/test_02_drift",
               "tests/test_02_delivery"]
    exit_code = int(pytest.main(targets + ["-q", "-k", "not test_metadata_columns_format"], plugins=[evidence]))
    unchanged = all(sha256_file(confined_path(path)) == digest for path, digest in before.items())
    passed = exit_code == 0 and all(item["passed"] for item in metadata_checks) and unchanged
    report = {
        "checked_at_utc": utc_now(), "pytest_exit_code": exit_code,
        "pytest": vars(evidence), "baseline_catalog": DEFAULT_OUTPUT.relative_to(REPO_ROOT).as_posix(),
        "connection_utility_database": ":memory:",
        "deselection_reason": "P01 test_metadata_columns_format loads all 32M Bronze ratings into pandas; its metadata NULL checks are performed by full-file SQL instead.",
        "bronze_metadata_sql": metadata_checks, "source_files_unchanged": unchanged,
        "scope": "P02 setup/quality/features/runtime/drift/delivery regressions + P01 tests with alternate local catalog. Not the unmodified default pytest command. Real-data P02 acceptance is recorded in a completed run manifest separately.",
        "passed": passed,
    }
    write_json(ARTIFACT_DIR / "test_results.json", report)
    print(f"Regression checks passed={passed}; source files unchanged={unchanged}; SQL metadata files={len(metadata_checks)}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
