"""Shared source provenance and publication boundaries for every P02 module.

Parquet inputs are queried through an in-memory catalog. No helper writes to
the shared source database. Completed runs are immutable and independently
verifiable; failed runs retain diagnostics without a completion marker.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import uuid

import duckdb
import pyarrow.parquet as pq

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_ROOT = Path(__file__).resolve().parent
ARTIFACT_ROOT = MODULE_ROOT / "artifacts"
LEGACY_REQUIRED_OUTPUTS = {
    "quality/summary.json", "quality/quarantine.json", "quality/report.html",
    "features/movie_features_snapshot.parquet", "features/feature_catalog.json",
    "features/temporal_audit.json", "features/feature_store.duckdb",
    "features/trusted_franchise_membership.parquet",
    "drift/summary.json", "drift/report.html",
    "drift/reference_manifest.json", "drift/current_manifest.json",
}
REQUIRED_OUTPUTS = LEGACY_REQUIRED_OUTPUTS | {
    "features/p04_candidate_allowlist.json", "features/p04_candidate_features.parquet",
    "drift/ratings/summary.json", "drift/ratings/report.html",
    "drift/ratings/reference_manifest.json", "drift/ratings/current_manifest.json",
}


def validate_publication_gates(results: dict) -> None:
    for key in ("quality", "features"):
        if results.get(key, {}).get("status") not in {"PASS", "WARN"}:
            raise ValueError(f"Missing, unexecuted or failed quality/feature gate: {key}.")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def json_default(value):
    if isinstance(value, Path):
        return value.as_posix()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"Not JSON serializable: {type(value).__name__}")


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False, default=json_default) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def sql_identifier(value: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_]*", value):
        raise ValueError("Invalid SQL identifier.")
    return '"' + value + '"'


def sql_literal(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def artifact_path(root: Path, relative: str) -> Path:
    parts = PurePosixPath(relative).parts
    if not parts or any(part in {".", ".."} or not re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts):
        raise ValueError(f"Unsafe artifact path: {relative!r}")
    result = root.joinpath(*parts).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError("Artifact path escapes its run.")
    return result


@dataclass(frozen=True)
class RuntimeConfig:
    repo_root: Path = REPO_ROOT
    memory_limit: str = "2GB"
    threads: int = 2
    sample_rows: int = 2000
    drift_min_samples: int = 100
    feature_version: str = "1.1.0"

    def __post_init__(self):
        if not re.fullmatch(r"[1-9][0-9]*(?:MB|GB)", self.memory_limit):
            raise ValueError("Memory limit must be a positive MB/GB value.")
        if not 1 <= self.threads <= 16 or not 1 <= self.sample_rows <= 10000 or self.drift_min_samples < 2:
            raise ValueError("Invalid runtime bounds.")

    @property
    def artifact_root(self) -> Path:
        return self.repo_root.resolve() / "src/02_data_quality/artifacts"


class SourceSnapshot:
    """One verified registry and snapshot ID shared by quality/features/drift."""

    def __init__(self, config: RuntimeConfig, manifest_path: Path | None = None, ledger_path: Path | None = None):
        self.config = config
        self.root = config.repo_root.resolve()
        self.manifest_path = manifest_path or self.root / "src/02_data_quality/setup/data_sources.json"
        self.ledger_path = ledger_path or config.artifact_root / "setup/download_manifest.json"
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.ledger = json.loads(self.ledger_path.read_text(encoding="utf-8"))
        if self.manifest.get("schema_version") != 1:
            raise ValueError("Unsupported source manifest version.")
        if self.ledger.get("source_manifest_sha256") != sha256_file(self.manifest_path):
            raise ValueError("Source manifest differs from the verified snapshot ledger.")
        self.entries = self.manifest.get("files", [])
        if not self.entries or len({item["path"] for item in self.entries}) != len(self.entries):
            raise ValueError("Empty or duplicate source registry.")
        self.baseline = {item["path"]: item for item in self.ledger["files"]}
        for entry in self.entries:
            self.source_path(entry["path"])
            prior = self.baseline.get(entry["path"])
            if not prior or any(prior.get(field) != entry.get(field) for field in ("file_id", "size_bytes", "modified_time")):
                raise ValueError(f"Source provenance changed: {entry['path']}")
        canonical = [{"path": entry["path"], "sha256": self.baseline[entry["path"]]["sha256"]} for entry in sorted(self.entries, key=lambda item: item["path"])]
        self.snapshot_id = hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()

    def source_path(self, relative: str) -> Path:
        parts = PurePosixPath(relative).parts
        if not parts or parts[0] != "data" or len(parts) < 2:
            raise ValueError("Sources must be confined to data/.")
        path = artifact_path(self.root, relative)
        if path.suffix not in {".parquet", ".duckdb"}:
            raise ValueError("Unsupported source extension.")
        if not path.is_relative_to((self.root / "data").resolve()):
            raise ValueError("Source path escapes data/.")
        return path

    def verify(self) -> list[dict]:
        verified = []
        for entry in self.entries:
            path = self.source_path(entry["path"])
            if path.stat().st_size != entry["size_bytes"] or sha256_file(path) != self.baseline[entry["path"]]["sha256"]:
                raise ValueError(f"Source bytes changed: {entry['path']}")
            verified.append({**entry, "sha256": self.baseline[entry["path"]]["sha256"]})
        return verified

    def connect(self) -> duckdb.DuckDBPyConnection:
        connection = duckdb.connect(":memory:")
        connection.execute(f"SET memory_limit = {sql_literal(self.config.memory_limit)}")
        connection.execute(f"SET threads = {self.config.threads}")
        connection.execute("SET preserve_insertion_order = false")
        try:
            for entry in self.entries:
                if entry["path"].startswith(("data/02_silver/", "data/03_gold/")):
                    path = self.source_path(entry["path"])
                    pq.ParquetFile(path).metadata
                    connection.execute(f"CREATE VIEW {sql_identifier(path.stem)} AS SELECT * FROM read_parquet({sql_literal(path.as_posix())})")
        except Exception:
            connection.close()
            raise
        return connection


def code_provenance(root: Path) -> dict:
    def git(*args):
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True)
        return result.stdout.strip()

    source_paths = list((root / "src/02_data_quality").rglob("*.py")) + list((root / "src/02_data_quality").rglob("*.sql"))
    code_hashes = {path.relative_to(root).as_posix(): sha256_file(path) for path in sorted(source_paths) if "artifacts" not in path.parts}
    lock = root / "requirements-p02.lock"
    return {"git_head": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"), "working_tree_status": git("status", "--short"), "source_code_sha256": code_hashes, "lock_sha256": sha256_file(lock)}


class RunPublication:
    def __init__(self, config: RuntimeConfig, run_id: str | None = None):
        self.config = config
        self.run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:10]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}", self.run_id) or self.run_id == "setup":
            raise ValueError("Invalid or reserved run ID.")
        root = config.artifact_root.resolve()
        if not root.is_relative_to(config.repo_root.resolve()):
            raise ValueError("Artifact root escapes the repository.")
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / (self.run_id + ".incomplete")
        self.final_path = root / self.run_id
        if self.final_path.exists():
            raise FileExistsError("A completed run with this ID already exists.")
        self.path.mkdir(exist_ok=False)
        write_json(self.path / "run_state.json", {"run_id": self.run_id, "status": "INCOMPLETE", "created_at_utc": utc_now()})

    def fail(self, reason: str) -> None:
        write_json(self.path / "run_state.json", {"run_id": self.run_id, "status": "FAILED", "reason": reason, "checked_at_utc": utc_now()})

    def publish(self, snapshot: SourceSnapshot, results: dict, provenance: dict) -> Path:
        validate_publication_gates(results)
        # Recheck the complete snapshot immediately before publication.
        sources = snapshot.verify()
        write_json(self.path / "run_state.json", {"run_id": self.run_id, "status": "READY", "checked_at_utc": utc_now()})
        outputs = []
        for path in sorted(self.path.rglob("*")):
            if path.is_symlink() or not path.resolve().is_relative_to(self.path.resolve()):
                raise ValueError("Run output contains a link outside its publication boundary.")
            if path.is_file() and path.name not in {"manifest.json", "COMPLETED.json"}:
                outputs.append({"path": path.relative_to(self.path).as_posix(), "size_bytes": path.stat().st_size, "sha256": sha256_file(path)})
        if not REQUIRED_OUTPUTS <= {item["path"] for item in outputs}:
            raise ValueError("Required feature/quality/drift artifacts are missing; refusing publication.")
        manifest = {"schema_version": 1, "run_id": self.run_id, "source_snapshot_id": snapshot.snapshot_id, "feature_version": self.config.feature_version, "published_at_utc": utc_now(), "source_files": sources, "source_files_unchanged": True, "code": provenance, "config": {"memory_limit": self.config.memory_limit, "threads": self.config.threads, "sample_rows": self.config.sample_rows, "drift_min_samples": self.config.drift_min_samples}, "results": results, "outputs": outputs, "limitations": ["Offline snapshot feature store; no historical observation timestamps for certified pre-release prediction.", "Source DuckDB absolute-path issue is preserved; runtime queries supplied Parquet through an in-memory catalog."]}
        manifest["artifact_contract_version"] = 2
        write_json(self.path / "manifest.json", manifest)
        # Rename within the same filesystem; never replace an earlier run.
        os.rename(self.path, self.final_path)
        try:
            db_path = self.final_path / "features/feature_store.duckdb"
            with duckdb.connect(str(db_path), read_only=True) as connection:
                connection.execute("SELECT count(*) FROM gold_feature_mart").fetchone()
            write_json(self.final_path / "COMPLETED.json", {"run_id": self.run_id, "manifest_sha256": sha256_file(self.final_path / "manifest.json"), "completed_at_utc": utc_now()})
        except Exception:
            # A renamed but incomplete run remains unreadable by consumers.
            self.path = self.final_path
            raise
        self.path = self.final_path
        return self.final_path


def load_completed_run(path: Path) -> dict:
    """Consumer boundary: refuse incomplete, modified, or unsafe artifacts."""
    path = path.resolve()
    if (path / "SUPERSEDED.json").exists():
        raise ValueError("This development run was superseded; use the published replacement.")
    marker_path = path / "COMPLETED.json"
    if not marker_path.is_file():
        raise ValueError("Run has no completion marker; consumers must not use it.")
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    manifest_path = path / "manifest.json"
    if sha256_file(manifest_path) != marker.get("manifest_sha256"):
        raise ValueError("Run manifest checksum mismatch.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or manifest.get("run_id") != marker.get("run_id"):
        raise ValueError("Unsupported or inconsistent run manifest.")
    validate_publication_gates(manifest.get("results", {}))
    paths = set()
    for item in manifest["outputs"]:
        if item["path"] in paths:
            raise ValueError("Duplicate artifact registry entry.")
        paths.add(item["path"])
        output = artifact_path(path, item["path"])
        if not output.is_file() or output.stat().st_size != item["size_bytes"] or sha256_file(output) != item["sha256"]:
            raise ValueError(f"Artifact checksum mismatch: {item['path']}")
    contract = manifest.get("artifact_contract_version", 1)
    if contract not in {1, 2}:
        raise ValueError("Unsupported artifact contract version.")
    required = REQUIRED_OUTPUTS if contract == 2 else LEGACY_REQUIRED_OUTPUTS
    if not required <= paths:
        raise ValueError("Required feature/quality/drift artifacts are missing in manifest.")
    return manifest
