"""Regression checks for setup safety; every source and output is temporary."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest


@pytest.fixture
def helper(tmp_path, monkeypatch):
    source = (
        Path(__file__).resolve().parents[2]
        / "src/02_data_quality/setup/prepare_data.py"
    )
    spec = importlib.util.spec_from_file_location("p02_prepare_data_under_test", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    artifacts = tmp_path / "src/02_data_quality/artifacts/setup"
    monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(module, "ARTIFACT_DIR", artifacts)
    monkeypatch.setattr(module, "CHECKSUM_FILE", artifacts / "download_manifest.json")

    def forbidden_network(*args, **kwargs):
        pytest.fail("This test must not invoke a live network request")

    monkeypatch.setattr(module.gdown, "download", forbidden_network)
    monkeypatch.setattr(module.requests, "get", forbidden_network)
    return module


def source_file(helper, name="movie", values=(1, 2)):
    path = helper.REPO_ROOT / "data/02_silver" / f"{name}.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table({"movie_key": list(values)}), path)
    entry = {
        "path": path.relative_to(helper.REPO_ROOT).as_posix(),
        "file_id": f"fixture_{name}_file_id",
        "size_bytes": path.stat().st_size,
        "modified_time": "2026-09-26T00:00:00Z",
    }
    return path, entry


def manifest_file(helper, entries):
    path = helper.REPO_ROOT / "fixture_manifest.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "source_folder_url": "https://drive.google.com/drive/folders/fixture",
                "files": entries,
            }
        ),
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize(
    "relative",
    [
        "../outside.parquet",
        "data/../outside.parquet",
        "/data/movie.parquet",
        "C:/data/movie.parquet",
        "data/C:/movie.parquet",
        "data/movie.parquet:alternate_stream",
        r"data\..\outside.parquet",
        r"\\server\share\movie.parquet",
    ],
)
def test_confined_path_rejects_unsafe_paths(helper, relative):
    with pytest.raises(ValueError, match="Unsafe data path"):
        helper.confined_path(relative)


def test_existing_different_size_is_never_overwritten(helper):
    path, entry = source_file(helper)
    original = path.read_bytes()
    entry["size_bytes"] += 1
    manifest = manifest_file(helper, [entry])

    with pytest.raises(ValueError, match="Size mismatch"):
        helper.prepare(manifest)

    assert path.read_bytes() == original
    assert not helper.CHECKSUM_FILE.exists()


def test_interrupted_verification_keeps_all_previous_checksums(helper):
    sources = [source_file(helper, name) for name in ("first", "second", "third")]
    manifest = manifest_file(helper, [entry for _, entry in sources])
    assert helper.prepare(manifest, verify_only=True) == 0
    previous = json.loads(helper.CHECKSUM_FILE.read_text(encoding="utf-8"))
    expected = {item["path"]: item["sha256"] for item in previous["files"]}
    # Verification updates the first file before the second fails. Its ledger
    # must still retain the second and third files from the earlier full run.
    second, _ = sources[1]
    second.write_bytes(b"interrupted fixture")

    with pytest.raises(ValueError, match="Size mismatch"):
        helper.prepare(manifest, verify_only=True)

    after = json.loads(helper.CHECKSUM_FILE.read_text(encoding="utf-8"))
    assert {item["path"]: item["sha256"] for item in after["files"]} == expected
    assert sources[0][0].exists()
    assert sources[2][0].exists()
    assert second.read_bytes() == b"interrupted fixture"


def test_verify_only_missing_source_does_not_download(helper):
    path, entry = source_file(helper)
    path.unlink()
    manifest = manifest_file(helper, [entry])

    with pytest.raises(FileNotFoundError, match="Missing source file"):
        helper.prepare(manifest, verify_only=True)

    assert not path.exists()
    assert not (helper.ARTIFACT_DIR / "downloads").exists()


def test_downloaded_html_is_not_published_as_parquet(helper, monkeypatch):
    path, entry = source_file(helper)
    # Same byte size makes the Parquet footer check, rather than size alone,
    # catch a permission/login HTML response masquerading as a download.
    html = b"<html>permission required</html>"
    invalid = html + b" " * (entry["size_bytes"] - len(html))
    path.unlink()
    manifest = manifest_file(helper, [entry])

    def download_at_network_seam(**kwargs):
        assert kwargs["id"] == entry["file_id"]
        assert kwargs["use_cookies"] is False
        staging = Path(kwargs["output"])
        assert staging.is_relative_to(helper.ARTIFACT_DIR)
        staging.write_bytes(invalid)
        return str(staging)

    monkeypatch.setattr(helper.gdown, "download", download_at_network_seam)

    with pytest.raises(pa.ArrowInvalid):
        helper.prepare(manifest)

    assert not path.exists()
    assert not helper.CHECKSUM_FILE.exists()
    partials = list((helper.ARTIFACT_DIR / "downloads").glob("*.part"))
    assert len(partials) == 1
    assert partials[0].read_bytes() == invalid


def test_successful_download_and_rerun_preserve_source_hash(helper, monkeypatch):
    path, entry = source_file(helper)
    payload = path.read_bytes()
    expected_hash = helper.sha256_file(path)
    path.unlink()
    manifest = manifest_file(helper, [entry])
    calls = []

    def download_at_network_seam(**kwargs):
        calls.append(kwargs["id"])
        staging = Path(kwargs["output"])
        staging.write_bytes(payload)
        return str(staging)

    monkeypatch.setattr(helper.gdown, "download", download_at_network_seam)
    assert helper.prepare(manifest) == 0
    assert helper.prepare(manifest) == 0
    assert calls == [entry["file_id"]]
    assert helper.sha256_file(path) == expected_hash
    assert path.read_bytes() == payload
    ledger = json.loads(helper.CHECKSUM_FILE.read_text(encoding="utf-8"))
    assert ledger["files"][0]["sha256"] == expected_hash
    assert ledger["files"][0]["status"] == "verified_existing"


def test_redownload_rejects_changed_valid_parquet_before_publication(helper, monkeypatch):
    path, entry = source_file(helper)
    # Fixed-width uncompressed values produce equally sized, readable files.
    # This defeats the size/footer gates and exercises the retained SHA baseline.
    pq.write_table(pa.table({"movie_key": [1, 2]}), path, compression="NONE")
    entry["size_bytes"] = path.stat().st_size
    manifest = manifest_file(helper, [entry])
    assert helper.prepare(manifest, verify_only=True) == 0
    original_hash = helper.sha256_file(path)
    alternate = helper.REPO_ROOT / "alternate_fixture.parquet"
    pq.write_table(pa.table({"movie_key": [91, 92]}), alternate, compression="NONE")
    assert alternate.stat().st_size == entry["size_bytes"]
    assert helper.sha256_file(alternate) != original_hash
    assert pq.ParquetFile(alternate).metadata.num_rows == 2
    payload = alternate.read_bytes()
    path.unlink()

    def download_at_network_seam(**kwargs):
        staging = Path(kwargs["output"])
        staging.write_bytes(payload)
        return str(staging)

    monkeypatch.setattr(helper.gdown, "download", download_at_network_seam)

    with pytest.raises(ValueError, match="Downloaded snapshot changed"):
        helper.prepare(manifest)

    assert not path.exists()
    ledger = json.loads(helper.CHECKSUM_FILE.read_text(encoding="utf-8"))
    assert ledger["files"][0]["sha256"] == original_hash


@pytest.mark.parametrize(
    "url",
    [
        "http://files.oaiusercontent.com/example",
        "https://example.com/download",
        "https://evil-oaiusercontent.com/download",
        "https://files.oaiusercontent.com.evil.example/download",
    ],
)
def test_authenticated_links_reject_invalid_hosts_without_network(helper, url):
    target = helper.REPO_ROOT / "download.part"

    with pytest.raises(ValueError, match="Unexpected authenticated download host"):
        helper.download_authenticated(url, target)

    assert not target.exists()
