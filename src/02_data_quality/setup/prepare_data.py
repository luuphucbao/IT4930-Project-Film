# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/setup/prepare_data.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Tải xuống và xác minh kích thước, cấu trúc cùng dấu vân tay SHA-256
#            cho bộ dữ liệu nguồn của nhóm mà không ghi đè tệp đầu vào hiện có.
# ==============================================================================

"""Download the supplied group snapshot; never run ingestion or overwrite inputs.

This is setup tooling, not the P02 data-quality implementation. Completed files
are reusable after interruption. Failed partial downloads are retained separately.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import duckdb
import gdown
import pyarrow.parquet as pq
import requests


REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST = Path(__file__).with_name("data_sources.json")
ARTIFACT_DIR = REPO_ROOT / "src/02_data_quality/artifacts/setup"
CHECKSUM_FILE = ARTIFACT_DIR / "download_manifest.json"


# Trả về dấu thời gian UTC hiện tại ở định dạng ISO-8601.
def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


# Tính mã băm SHA-256 của một tệp bằng cách đọc từng khối 1 MB.
def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


# Xác thực và chuyển đổi đường dẫn tương đối thành Path nằm gọn trong thư mục data/.
def confined_path(relative: str) -> Path:
    parts = PurePosixPath(relative).parts
    if (
        not parts
        or parts[0] != "data"
        or len(parts) < 2
        or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", part) or part in {".", ".."} for part in parts)
    ):
        raise ValueError(f"Unsafe data path: {relative!r}")
    path = REPO_ROOT.joinpath(*parts)
    if not path.resolve().is_relative_to((REPO_ROOT / "data").resolve()):
        raise ValueError(f"Data path escapes data/: {relative!r}")
    if not path.resolve().is_relative_to(REPO_ROOT.resolve()):
        raise ValueError(f"Data path escapes the repository: {relative!r}")
    return path


# Nạp tệp data_sources.json phiên bản 1 và kiểm tra hợp lệ đường dẫn, định dạng,
# mã tệp Google Drive cũng như kích thước dương không trùng lặp.
def load_manifest(path: Path) -> dict:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("files"), list):
        raise ValueError("Expected a schema_version=1 data-source manifest.")
    paths = set()
    for entry in manifest["files"]:
        target = confined_path(entry["path"])
        if target.suffix not in {".parquet", ".duckdb"}:
            raise ValueError(f"Unsupported source format: {entry['path']}")
        if entry["path"] in paths:
            raise ValueError(f"Duplicate path: {entry['path']}")
        paths.add(entry["path"])
        if not re.fullmatch(r"[A-Za-z0-9_-]{10,128}", entry["file_id"]):
            raise ValueError("Invalid Google Drive file ID.")
        if not isinstance(entry["size_bytes"], int) or entry["size_bytes"] <= 0:
            raise ValueError("Source file size must be a positive integer.")
    return manifest


# Kiểm tra kích thước tệp nguồn khớp manifest và xác nhận có thể đọc footer
# Parquet hoặc mở catalog DuckDB ở chế độ chỉ đọc.
def validate_source(path: Path, entry: dict) -> None:
    actual_size = path.stat().st_size
    if actual_size != entry["size_bytes"]:
        raise ValueError(f"Size mismatch for {entry['path']}: {actual_size} != {entry['size_bytes']}")
    if entry["path"].endswith(".parquet"):
        # Read only the footer/schema here, not every rating into a DataFrame.
        pq.ParquetFile(path).metadata
    else:
        # Catalog readability does not assert that all external views are usable.
        with duckdb.connect(str(path), read_only=True) as connection:
            connection.execute("SELECT count(*) FROM information_schema.tables").fetchone()


# Ghi dữ liệu JSON an toàn trong phạm vi kho mã bằng cơ chế ghi tệp tạm rồi thay thế nguyên tử.
def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.resolve().is_relative_to(REPO_ROOT.resolve()):
        raise ValueError("Artifact path escapes the repository.")
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


# Tải tệp từ URL xác thực tạm thời của trình kết nối Drive theo luồng 1 MB mà
# không ghi lộ đường dẫn chứa thông tin xác thực vào nhật ký.
def download_authenticated(url: str, target: Path) -> None:
    """Read a temporary URL returned by the user's authenticated Drive connector.

    URLs are credentials: never include them in logs or a tracked manifest.
    """
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".oaiusercontent.com"):
        raise ValueError("Unexpected authenticated download host.")
    try:
        with requests.get(url, stream=True, timeout=(30, 120), allow_redirects=False) as response:
            if response.status_code != 200:
                raise RuntimeError(f"Authenticated download returned HTTP {response.status_code}; refresh the connector file reference.")
            with target.open("xb") as output:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        output.write(chunk)
    except requests.RequestException as error:
        # Requests exception text can contain signed query strings.
        raise RuntimeError(f"Authenticated download failed ({type(error).__name__}); the URL is not logged.") from None


# Xác minh các tệp nguồn hiện có hoặc tải bổ sung tệp còn thiếu qua staging,
# công bố bằng hard-link không ghi đè và cập nhật sổ cái download_manifest.json.
def prepare(manifest_path: Path, verify_only: bool = False, links_path: Path | None = None) -> int:
    manifest = load_manifest(manifest_path)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    if not ARTIFACT_DIR.resolve().is_relative_to(REPO_ROOT.resolve()):
        raise ValueError("Artifact directory escapes the repository.")
    previous = json.loads(CHECKSUM_FILE.read_text(encoding="utf-8")) if CHECKSUM_FILE.exists() else {}
    recorded = {item["path"]: item for item in previous.get("files", [])}
    links = json.loads(links_path.read_text(encoding="utf-8")) if links_path else {}
    report = {
        "schema_version": 1,
        "source_folder_url": manifest["source_folder_url"],
        "source_manifest_sha256": sha256_file(manifest_path),
        "checked_at_utc": utc_now(),
        "checksum_note": "Local SHA256 snapshot fingerprints; not provider-issued hashes.",
        # Preserve all old checksums if this run stops before checking every file.
        "files": list(recorded.values()),
        "current_run_verified_paths": [],
    }
    for index, entry in enumerate(manifest["files"], start=1):
        target = confined_path(entry["path"])
        print(f"[{index}/{len(manifest['files'])}] {entry['path']}", flush=True)
        if target.exists():
            validate_source(target, entry)
            digest = sha256_file(target)
            prior = recorded.get(entry["path"])
            if prior and (
                prior["file_id"] != entry["file_id"]
                or prior["modified_time"] != entry.get("modified_time")
                or prior["sha256"] != digest
            ):
                raise ValueError(f"Existing snapshot changed: {entry['path']}; no file was overwritten.")
            status = "verified_existing" if prior else "adopted_existing_without_provider_hash"
        else:
            if verify_only:
                raise FileNotFoundError(f"Missing source file: {entry['path']}")
            target.parent.mkdir(parents=True, exist_ok=True)
            staging = ARTIFACT_DIR / "downloads" / f"{target.name}.{uuid.uuid4().hex}.part"
            staging.parent.mkdir(parents=True, exist_ok=True)
            print(f"  downloading {entry['size_bytes']:,} bytes from the supplied Drive file", flush=True)
            if entry["file_id"] in links:
                download_authenticated(links[entry["file_id"]], staging)
            else:
                try:
                    result = gdown.download(
                        id=entry["file_id"], output=str(staging), quiet=True,
                        use_cookies=False, resume=False, timeout=(30, 120), retries=2,
                    )
                except gdown.exceptions.DownloadError:
                    raise RuntimeError(f"Public Drive download unavailable for {entry['path']}. Use an authorized connector download or copy the group's existing file locally; do not change sharing permissions.") from None
                if result is None or not staging.exists():
                    raise RuntimeError(f"Download failed: {entry['path']}; partial output is retained under artifacts/setup/downloads/.")
            validate_source(staging, entry)
            digest = sha256_file(staging)
            prior = recorded.get(entry["path"])
            if prior and (
                prior["file_id"] != entry["file_id"]
                or prior["modified_time"] != entry.get("modified_time")
                or prior["sha256"] != digest
            ):
                raise ValueError(f"Downloaded snapshot changed: {entry['path']}; baseline and source destination were preserved.")
            # link() fails if target already exists; it never replaces source data.
            os.link(staging, target)
            staging.unlink()
            status = "downloaded_verified_structure_and_size"
        recorded[entry["path"]] = {**entry, "sha256": digest, "status": status}
        report["files"] = [recorded[path] for path in sorted(recorded)]
        report["current_run_verified_paths"].append(entry["path"])
        write_json(CHECKSUM_FILE, report)
        print(f"  {status}", flush=True)
    print(f"Ready: {len(report['current_run_verified_paths'])} files. Local manifest: {CHECKSUM_FILE}", flush=True)
    return 0


# Giao diện dòng lệnh chuẩn bị và kiểm chứng bộ dữ liệu đầu vào cho phân hệ P02.
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--verify-only", action="store_true", help="Validate existing files without downloading missing inputs.")
    parser.add_argument("--download-links", type=Path, help="Ignored, temporary JSON mapping file IDs to authorized connector download URLs. Never commit this file.")
    args = parser.parse_args()
    try:
        return prepare(args.manifest.resolve(), args.verify_only, args.download_links)
    except (OSError, ValueError, RuntimeError, duckdb.Error) as error:
        print(f"SETUP ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
