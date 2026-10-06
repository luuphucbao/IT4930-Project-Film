"""Consumer-side verification without modifying any P03--P10 implementation."""

from __future__ import annotations

import json
import argparse
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from .runtime import load_completed_run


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
    return {"run_id": manifest["run_id"], "rows": rows, "key_unique": True, "logical_table": "gold_feature_mart", "trusted_franchise_memberships": member_rows, "catalog": catalog, "temporal_audit": audit, "consumer_checks": {"P03": "Artifact can be read for descriptive analysis; not evidence P03 integration was performed.", "P04": "Use only audit-approved features; snapshot is not certified pre-release data.", "P08": "Use published trusted franchise membership and inspect excluded mappings.", "P09": "Snapshot summaries are descriptive fallback; evaluation needs independent cutoff audit.", "P10": "Quality/drift JSON+HTML and feature catalog are readable; preserve WARN/availability labels."}}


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


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a completed P02 handoff without loading all ratings.")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--require-p04", action="store_true", help="Require certified pre-release predictive features; current snapshot refuses this.")
    args = parser.parse_args()
    try:
        result = inspect_handoff(args.run_dir)
        if args.require_p04:
            result["approved_p04_features"] = predictive_feature_names(args.run_dir)
        summary = {key: value for key, value in result.items() if key not in {"catalog", "temporal_audit"}}
        summary["meaningful_features"] = result["catalog"]["actual_feature_count"]
        summary["predictive_status"] = result["temporal_audit"]["predictive_status"]
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, duckdb.Error) as error:
        parser.exit(1, f"Handoff refused: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
