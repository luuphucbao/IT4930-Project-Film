# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/setup/build_local_catalog.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Tạo và xác minh catalog DuckDB cục bộ chứa các view trỏ tới tệp
#            Parquet Silver/Gold bất biến mà không chỉnh sửa cơ sở dữ liệu nguồn.
# ==============================================================================

"""Create a machine-local catalog over the group's unchanged Silver/Gold files.

The supplied DB contains views tied to the P01 author's D: drive. This helper
does not alter that DB, rebuild ingestion, or transform any Parquet values.
Regenerate this ignored local catalog after moving the checkout to another path.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from prepare_data import ARTIFACT_DIR, CHECKSUM_FILE, DEFAULT_MANIFEST, REPO_ROOT, confined_path, load_manifest, sha256_file, utc_now, write_json


DEFAULT_OUTPUT = ARTIFACT_DIR / "movie_lakehouse_local.duckdb"


# Đối chiếu manifest nguồn, sổ cái SHA-256 và danh sách view của DuckDB gốc để
# tạo đặc tả ánh xạ tên bảng sang tệp Parquet cùng số dòng chuẩn.
def catalog_spec(manifest_path: Path) -> tuple[dict, dict]:
    manifest = load_manifest(manifest_path)
    ledger = json.loads(CHECKSUM_FILE.read_text(encoding="utf-8"))
    if ledger.get("source_manifest_sha256") != sha256_file(manifest_path):
        raise ValueError("Verify the data snapshot before building the local catalog.")
    baseline = {entry["path"]: entry for entry in ledger["files"]}
    source = REPO_ROOT / "data/movie_lakehouse.duckdb"
    source_sha = sha256_file(source)
    if source_sha != baseline["data/movie_lakehouse.duckdb"]["sha256"]:
        raise ValueError("Source DB changed; the local catalog was not built.")
    with duckdb.connect(str(source), read_only=True) as connection:
        original = connection.execute("SELECT table_schema, table_name, table_type FROM information_schema.tables").fetchall()
    spec = {}
    for entry in manifest["files"]:
        if entry["path"].startswith(("data/02_silver/", "data/03_gold/")):
            path = confined_path(entry["path"])
            if sha256_file(path) != baseline[entry["path"]]["sha256"]:
                raise ValueError(f"Source Parquet changed: {entry['path']}")
            name = path.stem
            if name in spec or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
                raise ValueError("Ambiguous or invalid relation name in manifest.")
            spec[name] = {"path": path, "rows": pq.ParquetFile(path).metadata.num_rows}
    if {(schema, name, kind) for schema, name, kind in original} != {("main", name, "VIEW") for name in spec}:
        raise ValueError("Original catalog relations do not match the Silver/Gold file manifest.")
    return spec, {"source_catalog_sha256": source_sha, "source_manifest_sha256": sha256_file(manifest_path)}


# Mở catalog cục bộ ở chế độ chỉ đọc để xác minh đầy đủ định nghĩa view, đường
# dẫn Parquet chính xác và tổng số dòng khớp với footer Parquet.
def verify_catalog(path: Path, spec: dict) -> list[dict]:
    with duckdb.connect(str(path), read_only=True) as connection:
        relations = connection.execute("SELECT table_schema, table_name, table_type FROM information_schema.tables").fetchall()
        if set(relations) != {("main", name, "VIEW") for name in spec}:
            raise ValueError("Local catalog has unexpected or missing relations.")
        definitions = dict(connection.execute("SELECT view_name, sql FROM duckdb_views() WHERE NOT internal AND schema_name = 'main'").fetchall())
        results = []
        for name, entry in sorted(spec.items()):
            # Require the complete controlled definition, not just matching counts.
            pattern = r"CREATE VIEW (?:main\.)?\"?" + re.escape(name) + r"\"? AS SELECT \* FROM read_parquet\('((?:[^']|'')*)'\);"
            match = re.fullmatch(pattern, definitions.get(name, ""))
            if not match or Path(match.group(1).replace("''", "'")).resolve() != entry["path"].resolve():
                raise ValueError(f"Local view points to the wrong file or has an unexpected definition: {name}")
            rows = connection.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
            if rows != entry["rows"]:
                raise ValueError(f"Row count differs from Parquet footer: {name}")
            results.append({"name": name, "path": entry["path"].relative_to(REPO_ROOT).as_posix(), "rows": rows, "mapping_verified": True})
        return results


# Khởi tạo hoặc xác minh catalog DuckDB cục bộ thông qua tệp tạm rồi công bố
# nguyên tử bằng hard-link, đồng thời xuất báo cáo local_catalog_report.json.
def build(manifest_path: Path, output: Path) -> dict:
    output = output.resolve()
    if not output.is_relative_to(ARTIFACT_DIR.resolve()) or output.suffix != ".duckdb":
        raise ValueError("The local catalog must be a .duckdb file under ignored artifacts/setup/.")
    spec, evidence = catalog_spec(manifest_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        results = verify_catalog(output, spec)
        status = "verified_existing_local_catalog"
    else:
        staging = output.with_name(f"{output.stem}.{uuid.uuid4().hex}.staging.duckdb")
        with duckdb.connect(str(staging)) as connection:
            for name, entry in sorted(spec.items()):
                literal = entry["path"].as_posix().replace("'", "''")
                connection.execute(f'CREATE VIEW "{name}" AS SELECT * FROM read_parquet(\'{literal}\')')
        # Connection is closed before verification and atomic publication.
        results = verify_catalog(staging, spec)
        if sha256_file(REPO_ROOT / "data/movie_lakehouse.duckdb") != evidence["source_catalog_sha256"]:
            raise ValueError("Source DB changed during setup; local catalog was not published.")
        os.link(staging, output)
        staging.unlink()
        status = "created_local_catalog"
    source_unchanged = sha256_file(REPO_ROOT / "data/movie_lakehouse.duckdb") == evidence["source_catalog_sha256"]
    if not source_unchanged:
        raise ValueError("Source DB changed during local-catalog verification.")
    report = {"checked_at_utc": utc_now(), "status": status, "catalog_path": output.relative_to(REPO_ROOT).as_posix(), "source_catalog_unchanged": source_unchanged, "source_catalog_queryable_on_this_machine": False, "reason": "Supplied views reference the P01 author's absolute D: paths.", "local_catalog_ready": True, "local_only": True, "relations": results, **evidence}
    write_json(ARTIFACT_DIR / "local_catalog_report.json", report)
    print(json.dumps({"status": status, "relations": len(results), "source_unchanged": source_unchanged, "local_only": True, "catalog": str(output)}, indent=2))
    return report


# Giao diện dòng lệnh xây dựng hoặc kiểm tra catalog DuckDB cục bộ cho bước setup.
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        build(args.manifest.resolve(), args.output)
    except (OSError, ValueError, duckdb.Error) as error:
        print(f"LOCAL CATALOG ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
