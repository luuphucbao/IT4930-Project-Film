import importlib
import json
from pathlib import Path
import zipfile

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

delivery = importlib.import_module("src.02_data_quality.export_delivery")
runtime = importlib.import_module("src.02_data_quality.runtime")
consumer = importlib.import_module("src.02_data_quality.consumer")
features = importlib.import_module("src.02_data_quality.features")


@pytest.fixture
def published_run(tmp_path):
    folder = tmp_path / "source-run"
    folder.mkdir()
    movie = pa.table({"movie_key": [1, 2], "source_snapshot_id": ["fixture", "fixture"],
                      "feature_version": ["1.1.0", "1.1.0"],
                      **{name: [1.0, None] for name in features.P04_CANDIDATE_FEATURES}})
    member = pa.table({"movie_key": [1], "franchise_name": ["Fixture franchise"],
                       "source_snapshot_id": ["fixture"], "feature_version": ["1.1.0"]})
    (folder / "features").mkdir()
    pq.write_table(movie, folder / "features/movie_features_snapshot.parquet")
    pq.write_table(movie, folder / "features/p04_candidate_features.parquet")
    pq.write_table(member, folder / "features/trusted_franchise_membership.parquet")
    with duckdb.connect(str(folder / "features/feature_store.duckdb")) as c:
        c.register("fixture_movie", movie)
        c.register("fixture_member", member)
        c.execute("CREATE TABLE gold_feature_mart AS SELECT * FROM fixture_movie")
        c.execute("CREATE TABLE p04_candidate_features AS SELECT * FROM fixture_movie")
        c.execute("CREATE TABLE trusted_franchise_membership AS SELECT * FROM fixture_member")
    runtime.write_json(folder / "features/feature_catalog.json", {"actual_feature_count": 11})
    runtime.write_json(folder / "features/temporal_audit.json", {"predictive_status": "NOT_AVAILABLE", "approved_p04_features": []})
    runtime.write_json(folder / "features/p04_candidate_allowlist.json", {
        "status": "CANDIDATE_UNVERIFIED", "p04_approved": False, "approved_p04_features": [],
        "approved_p04_allowlist": [], "candidate_features": features.P04_CANDIDATE_FEATURES,
        "columns": movie.column_names, "source_snapshot_id": "fixture", "feature_version": "1.1.0", "row_count": 2})
    quality = {"status": "WARN", "fatal_failures": 0, "warning_checks": 1,
               "checks": [{"table": "silver_ratings", "check_id": "invalid_id", "status": "WARN",
                           "severity": "WARN", "violation_count": 1, "rows_checked": 100,
                           "bounded_examples": [{"user_id": "PRIVATE_USER_ABC", "path": "C:/private/data"}],
                           "detail": "PRIVATE_DETAIL", "row_examples": ["PRIVATE_ROW"],
                           "metrics": {"null_rate": .01, "sample": ["PRIVATE_SAMPLE"], "user_id": 999}}]}
    runtime.write_json(folder / "quality/summary.json", quality)
    runtime.write_json(folder / "quality/quarantine.json", {"examples": ["PRIVATE_QUARANTINE"]})
    (folder / "quality/report.html").write_text("PRIVATE_ORIGINAL_HTML", encoding="utf-8")
    for relative in runtime.REQUIRED_OUTPUTS:
        path = folder / relative
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}" if path.suffix == ".json" else "<html>Aggregate drift</html>", encoding="utf-8")
    for relative, value in (("pipeline.log", "PRIVATE_LOG"), ("run_state.json", "PRIVATE_STATE"),
                            ("private_notes.txt", "PRIVATE_NOTES"), ("ratings.parquet", "PRIVATE_RAW_RATINGS")):
        (folder / relative).write_text(value, encoding="utf-8")
    outputs = [{"path": p.relative_to(folder).as_posix(), "size_bytes": p.stat().st_size,
                "sha256": runtime.sha256_file(p)} for p in sorted(folder.rglob("*")) if p.is_file()]
    manifest = {"schema_version": 1, "artifact_contract_version": 2, "run_id": "source-run",
                "source_snapshot_id": "fixture", "feature_version": "1.1.0", "source_files_unchanged": True,
                "source_files": [{"path": "data/02_silver/silver_movie.parquet", "sha256": "fixturehash"}],
                "code": {"git_head": "fixture", "working_tree_status": "PRIVATE_WORKING_TREE C:/private/docs"},
                "config": {"threads": 2}, "outputs": outputs,
                "results": {"quality": quality, "features": {"status": "WARN", "actual_feature_count": 11},
                            "drift": {"status": "WARN"}}}
    runtime.write_json(folder / "manifest.json", manifest)
    runtime.write_json(folder / "COMPLETED.json", {"run_id": "source-run", "manifest_sha256": runtime.sha256_file(folder / "manifest.json")})
    return folder


def test_sanitized_delivery_extracts_and_reads_independently(published_run, tmp_path):
    before = {p.relative_to(published_run).as_posix(): runtime.sha256_file(p) for p in published_run.rglob("*") if p.is_file()}
    result = delivery.export_delivery(published_run, tmp_path / "team.zip", staging_root=tmp_path / "staging")
    extracted = tmp_path / "extracted"
    with zipfile.ZipFile(result["archive"]) as archive:
        assert all(name.startswith(result["delivery_run_id"] + "/") for name in archive.namelist())
        assert not any(name.endswith(("pipeline.log", "run_state.json", "private_notes.txt", "ratings.parquet")) for name in archive.namelist())
        archive.extractall(extracted)
    run = extracted / result["delivery_run_id"]
    manifest = runtime.load_completed_run(run)
    assert manifest["artifact_contract_version"] == 2
    assert consumer.inspect_handoff(run)["rows"] == 2
    assert manifest["delivery"]["origin_manifest_sha256"] == before["manifest.json"]
    assert "working_tree_status" not in manifest["code"]
    assert manifest["results"]["quality"]["checks"][0]["violation_count"] == 1
    for path in run.rglob("*"):
        if path.suffix in {".json", ".html"}:
            assert "PRIVATE_" not in path.read_text(encoding="utf-8")
    quality = json.loads((run / "quality/summary.json").read_text())
    assert quality["checks"][0]["metrics"] == {"null_rate": .01}
    assert "bounded_examples" not in quality["checks"][0]
    with duckdb.connect(str(run / "features/feature_store.duckdb"), read_only=True) as c:
        assert c.execute("SELECT count(*) FROM gold_feature_mart").fetchone()[0] == 2
    checksum = json.loads(Path(result["checksum"]).read_text())
    assert checksum["sha256"] == runtime.sha256_file(Path(result["archive"]))
    assert result["size_bytes"] < delivery.MAX_ARCHIVE_BYTES
    after = {p.relative_to(published_run).as_posix(): runtime.sha256_file(p) for p in published_run.rglob("*") if p.is_file()}
    assert before == after


def test_export_refuses_overwrite(published_run, tmp_path):
    output = tmp_path / "team.zip"
    output.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        delivery.export_delivery(published_run, output, staging_root=tmp_path / "staging")
    assert output.read_bytes() == b"existing"


def test_tampered_source_run_refused(published_run, tmp_path):
    (published_run / "quality/summary.json").write_text('{"changed":true}', encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        delivery.export_delivery(published_run, tmp_path / "team.zip", staging_root=tmp_path / "staging")
    assert not (tmp_path / "team.zip").exists()


def test_export_refuses_output_inside_original_run(published_run):
    with pytest.raises(ValueError, match="original run"):
        delivery.export_delivery(published_run, published_run / "team.zip")


def test_unknown_required_artifact_is_not_copied(published_run, tmp_path, monkeypatch):
    monkeypatch.setattr(delivery, "REQUIRED_OUTPUTS", runtime.REQUIRED_OUTPUTS | {"private_required.txt"})
    with pytest.raises(ValueError, match="explicit delivery allowlist"):
        delivery.export_delivery(published_run, tmp_path / "team.zip", staging_root=tmp_path / "staging")


def test_archive_bound_refused_before_output(published_run, tmp_path, monkeypatch):
    monkeypatch.setattr(delivery, "MAX_ARCHIVE_BYTES", 1)
    with pytest.raises(ValueError, match="95 MB"):
        delivery.export_delivery(published_run, tmp_path / "team.zip", staging_root=tmp_path / "staging")
    assert not (tmp_path / "team.zip").exists()


@pytest.mark.parametrize("failure", ["copy", "sidecar", "publish_sidecar"])
def test_publication_failure_leaves_no_partial_and_retry_succeeds(published_run, tmp_path, monkeypatch, failure):
    output = tmp_path / "team.zip"
    original_hash = runtime.sha256_file(published_run / "manifest.json")
    with monkeypatch.context() as patch:
        if failure == "copy":
            def broken_copy(source, target, *args, **kwargs):
                target.write(b"partial")
                raise OSError("injected copy failure")
            patch.setattr(delivery.shutil, "copyfileobj", broken_copy)
        elif failure == "sidecar":
            def broken_dump(value, stream, *args, **kwargs):
                stream.write("partial")
                raise OSError("injected sidecar write failure")
            patch.setattr(delivery.json, "dump", broken_dump)
        else:
            original_link = delivery.os.link
            def broken_link(source, destination):
                if str(destination).endswith(".sha256.json"):
                    raise OSError("injected sidecar publication failure")
                original_link(source, destination)
            patch.setattr(delivery.os, "link", broken_link)
        with pytest.raises(OSError, match="injected"):
            delivery.export_delivery(published_run, output, staging_root=tmp_path / "staging")
    assert not output.exists()
    assert not output.with_name(output.name + ".sha256.json").exists()
    assert not list(tmp_path.glob(".p02_delivery_*"))
    assert runtime.sha256_file(published_run / "manifest.json") == original_hash
    result = delivery.export_delivery(published_run, output, staging_root=tmp_path / "staging")
    assert runtime.sha256_file(output) == result["sha256"]


def test_concurrent_sidecar_preserved_on_publication_failure(published_run, tmp_path, monkeypatch):
    output = tmp_path / "team.zip"
    checksum = output.with_name(output.name + ".sha256.json")
    original_link = delivery.os.link
    def racing_link(source, destination):
        if Path(destination) == checksum:
            checksum.write_text("concurrent existing sidecar", encoding="utf-8")
        original_link(source, destination)
    monkeypatch.setattr(delivery.os, "link", racing_link)
    with pytest.raises(FileExistsError):
        delivery.export_delivery(published_run, output, staging_root=tmp_path / "staging")
    assert not output.exists()
    assert checksum.read_text() == "concurrent existing sidecar"
