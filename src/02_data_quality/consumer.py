# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/consumer.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Cung cấp các hàm kiểm tra và xác minh bàn giao dữ liệu phía người
#            tiêu thụ (P03–P10) cho kho đặc trưng, danh mục thương hiệu và hợp
#            đồng đặc trưng ứng viên P04.
# ==============================================================================

"""Consumer-side verification without modifying any P03--P10 implementation."""

from __future__ import annotations

import json
import argparse
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from .runtime import load_completed_run
from .features import P04_CANDIDATE_FEATURES


# Đối chiếu chính sách, lược đồ Parquet, độ hạt khóa và giá trị thực tế của 11
# đặc trưng ứng viên hồi cứu P04 với kho đặc trưng vật lý trong DuckDB.
def _inspect_candidates(path: Path, manifest: dict, connection) -> dict:
    """Explicit retrospective candidate contract; never a predictive approval."""
    policy = json.loads((path / "features/p04_candidate_allowlist.json").read_text(encoding="utf-8"))
    expected = ["movie_key", "source_snapshot_id", "feature_version"] + P04_CANDIDATE_FEATURES
    if (policy.get("status") != "CANDIDATE_UNVERIFIED" or policy.get("p04_approved") is not False
            or policy.get("approved_p04_features") != [] or policy.get("approved_p04_allowlist") != []
            or policy.get("candidate_features") != P04_CANDIDATE_FEATURES or policy.get("columns") != expected
            or policy.get("source_snapshot_id") != manifest["source_snapshot_id"]
            or policy.get("feature_version") != manifest["feature_version"]):
        raise ValueError("P04 candidate policy, approval or version differs.")
    parquet = path / "features/p04_candidate_features.parquet"
    if pq.ParquetFile(parquet).schema_arrow.names != expected:
        raise ValueError("P04 candidate schema differs from the 11-feature contract.")
    connection.execute("CREATE TEMP TABLE _handoff_candidates AS SELECT * FROM read_parquet(?)", [str(parquet)])
    rows, keys, null_keys = connection.execute("SELECT count(*), count(DISTINCT movie_key), count(*) FILTER(WHERE movie_key IS NULL) FROM _handoff_candidates").fetchone()
    if rows != keys or null_keys or rows != policy.get("row_count"):
        raise ValueError("P04 candidate grain or policy count differs.")
    if connection.execute("SELECT count(*) FROM _handoff_candidates WHERE source_snapshot_id IS DISTINCT FROM ? OR feature_version IS DISTINCT FROM ?", [manifest["source_snapshot_id"], manifest["feature_version"]]).fetchone()[0]:
        raise ValueError("P04 candidate row metadata differs.")
    projection = ",".join(expected)
    for table in ("gold_feature_mart", "p04_candidate_features"):
        if connection.execute(f"SELECT count(*) FROM ((SELECT {projection} FROM _handoff_candidates EXCEPT ALL SELECT {projection} FROM {table}) UNION ALL (SELECT {projection} FROM {table} EXCEPT ALL SELECT {projection} FROM _handoff_candidates))").fetchone()[0]:
            raise ValueError("P04 candidate values differ from the physical feature store.")
    return policy


# Kiểm tra toàn vẹn bàn giao của một phiên chạy P02 đã hoàn tất giữa DuckDB,
# Parquet, bảng thành viên thương hiệu tin cậy và hợp đồng ứng viên.
def inspect_handoff(run_dir: Path) -> dict:
    manifest = load_completed_run(run_dir)
    path = Path(run_dir).resolve()
    parquet = path / "features/movie_features_snapshot.parquet"
    catalog = json.loads((path / "features/feature_catalog.json").read_text(encoding="utf-8"))
    audit = json.loads((path / "features/temporal_audit.json").read_text(encoding="utf-8"))
    membership = path / "features/trusted_franchise_membership.parquet"
    with duckdb.connect(str(path / "features/feature_store.duckdb"), read_only=True) as connection:
        rows, keys = connection.execute("SELECT count(*), count(DISTINCT movie_key) FROM gold_feature_mart").fetchone()
        if rows != keys or rows != pq.ParquetFile(parquet).metadata.num_rows:
            raise ValueError("Feature DB/Parquet grain or count differs.")
        versions = connection.execute("SELECT DISTINCT source_snapshot_id, feature_version FROM gold_feature_mart").fetchall()
        if versions != [(manifest["source_snapshot_id"], manifest["feature_version"])]:
            raise ValueError("Feature row metadata differs from the run manifest.")
        member_rows, member_keys = connection.execute("SELECT count(*), count(DISTINCT (movie_key, franchise_name)) FROM trusted_franchise_membership").fetchone()
        if member_rows != member_keys or member_rows != pq.ParquetFile(membership).metadata.num_rows:
            raise ValueError("Franchise membership DB/Parquet grain or count differs.")
        mismatches = connection.execute("""SELECT count(*) FROM trusted_franchise_membership f
          LEFT JOIN gold_feature_mart m USING(movie_key)
          WHERE m.movie_key IS NULL OR f.franchise_name IS NULL OR trim(f.franchise_name)=''
            OR f.source_snapshot_id IS DISTINCT FROM ? OR f.feature_version IS DISTINCT FROM ?""",
          [manifest["source_snapshot_id"], manifest["feature_version"]]).fetchone()[0]
        if mismatches:
            raise ValueError("Franchise membership identity or version differs.")
        if manifest.get("artifact_contract_version", 1) >= 2:
            _inspect_candidates(path, manifest, connection)
    return {"run_id": manifest["run_id"], "rows": rows, "key_unique": True, "logical_table": "gold_feature_mart", "trusted_franchise_memberships": member_rows, "catalog": catalog, "temporal_audit": audit, "consumer_checks": {"P03": "Artifact can be read for descriptive analysis; not evidence P03 integration was performed.", "P04": "Use only audit-approved features; snapshot is not certified pre-release data.", "P08": "Use published trusted franchise membership and inspect excluded mappings.", "P09": "Snapshot summaries are descriptive fallback; evaluation needs independent cutoff audit.", "P10": "Quality/drift JSON+HTML and feature catalog are readable; preserve WARN/availability labels."}}


# Trả về danh sách đặc trưng dự báo tiền phát hành đã được kiểm toán cho P04;
# từ chối nếu trạng thái kiểm toán thời gian chưa đạt VERIFIED.
def predictive_feature_names(run_dir: Path) -> list[str]:
    load_completed_run(run_dir)
    audit = json.loads((Path(run_dir) / "features/temporal_audit.json").read_text(encoding="utf-8"))
    # Source observation times are required; candidate lists never count as approval.
    if audit.get("predictive_status") != "VERIFIED":
        raise ValueError("Historical availability is not verified. Refusing P04 pre-release predictive features.")
    approved = audit.get("approved_p04_features", [])
    if not approved:
        raise ValueError("P04 feature allowlist is empty.")
    return approved


# Đọc và xác minh danh sách 11 đặc trưng ứng viên hồi cứu P04 theo cơ chế tự chọn
# (opt-in) trên các phiên chạy có phiên bản hợp đồng artifact từ 2 trở lên.
def candidate_feature_names(run_dir: Path) -> list[str]:
    """Opt-in retrospective X only. Missing availability evidence stays denied."""
    manifest = load_completed_run(run_dir)
    if manifest.get("artifact_contract_version", 1) < 2:
        raise ValueError("This legacy run has no explicit P04 candidate contract.")
    path = Path(run_dir).resolve()
    with duckdb.connect(str(path / "features/feature_store.duckdb"), read_only=True) as connection:
        policy = _inspect_candidates(path, manifest, connection)
    return list(policy["candidate_features"])


# Giao diện dòng lệnh xác minh gói bàn giao P02 và in báo cáo tóm tắt JSON.
def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a completed P02 handoff without loading all ratings.")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--require-p04", action="store_true", help="Require certified pre-release predictive features; current snapshot refuses this.")
    parser.add_argument("--p04-candidates", action="store_true", help="Opt into 11 unverified retrospective candidates; does not certify pre-release prediction.")
    args = parser.parse_args()
    if args.require_p04 and args.p04_candidates:
        parser.error("Select certified prediction or retrospective candidates, not both.")
    try:
        result = inspect_handoff(args.run_dir)
        if args.require_p04:
            result["approved_p04_features"] = predictive_feature_names(args.run_dir)
        if args.p04_candidates:
            result["p04_candidate_features"] = candidate_feature_names(args.run_dir)
            result["p04_candidate_status"] = "CANDIDATE_UNVERIFIED"
        summary = {key: value for key, value in result.items() if key not in {"catalog", "temporal_audit"}}
        summary["meaningful_features"] = result["catalog"]["actual_feature_count"]
        summary["predictive_status"] = result["temporal_audit"]["predictive_status"]
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, duckdb.Error) as error:
        parser.exit(1, f"Handoff refused: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
