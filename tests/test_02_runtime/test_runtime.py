import importlib
import json
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

runtime = importlib.import_module("src.02_data_quality.runtime")
consumer = importlib.import_module("src.02_data_quality.consumer")


@pytest.fixture
def snapshot(tmp_path):
    source = tmp_path / "data/02_silver/silver_movie.parquet"
    source.parent.mkdir(parents=True)
    pq.write_table(pa.table({"tmdb_id": [1, 2]}), source)
    manifest = tmp_path / "source_manifest.json"
    entry = {"path": "data/02_silver/silver_movie.parquet", "file_id": "fixture_movie_id", "size_bytes": source.stat().st_size, "modified_time": "fixture"}
    manifest.write_text(json.dumps({"schema_version": 1, "files": [entry]}), encoding="utf-8")
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps({"source_manifest_sha256": runtime.sha256_file(manifest), "files": [{**entry, "sha256": runtime.sha256_file(source)}]}), encoding="utf-8")
    config = runtime.RuntimeConfig(repo_root=tmp_path)
    return runtime.SourceSnapshot(config, manifest, ledger), source


def feature_fixture(publication, snapshot):
    folder = publication.path / "features"
    folder.mkdir()
    with duckdb.connect(str(folder / "feature_store.duckdb")) as con:
        con.execute("CREATE TABLE gold_feature_mart(movie_key BIGINT)")
        con.execute("INSERT INTO gold_feature_mart VALUES(1)")
    (folder / "feature_catalog.json").write_text("{}", encoding="utf-8")
    for relative in runtime.REQUIRED_OUTPUTS:
        path = publication.path / relative
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture", encoding="utf-8")
    return {"quality": {"status": "WARN"}, "features": {"status": "PASS"}, "drift": {"status": "WARN"}}


def consumer_fixture(publication, snapshot, bad_membership=False):
    """Small synthetic handoff with real Parquet/physical DuckDB artifacts."""
    results = feature_fixture(publication, snapshot)
    folder = publication.path / "features"
    feature_version = snapshot.config.feature_version
    columns = {"movie_key": [1], "source_snapshot_id": [snapshot.snapshot_id], "feature_version": [feature_version]}
    columns.update({name: [1.0] for name in consumer.P04_CANDIDATE_FEATURES})
    movie = pa.table(columns)
    member = pa.table({"movie_key": [2 if bad_membership else 1], "franchise_name": ["fixture franchise"], "source_snapshot_id": [snapshot.snapshot_id], "feature_version": [feature_version]})
    pq.write_table(movie, folder / "movie_features_snapshot.parquet")
    pq.write_table(member, folder / "trusted_franchise_membership.parquet")
    pq.write_table(movie, folder / "p04_candidate_features.parquet")
    with duckdb.connect(str(folder / "feature_store.duckdb")) as con:
        con.register("movie_fixture", movie)
        con.register("member_fixture", member)
        con.execute("CREATE OR REPLACE TABLE gold_feature_mart AS SELECT * FROM movie_fixture")
        con.execute("CREATE TABLE trusted_franchise_membership AS SELECT * FROM member_fixture")
        con.execute("CREATE TABLE p04_candidate_features AS SELECT * FROM movie_fixture")
    runtime.write_json(folder / "feature_catalog.json", {"actual_feature_count": 1})
    runtime.write_json(folder / "temporal_audit.json", {"predictive_status": "NOT_AVAILABLE", "approved_p04_features": []})
    runtime.write_json(folder / "p04_candidate_allowlist.json", {
        "status": "CANDIDATE_UNVERIFIED", "p04_approved": False,
        "approved_p04_features": [], "approved_p04_allowlist": [],
        "candidate_features": consumer.P04_CANDIDATE_FEATURES,
        "columns": list(columns), "source_snapshot_id": snapshot.snapshot_id,
        "feature_version": feature_version, "row_count": 1,
    })
    return results


def test_source_hash_change_detected(snapshot):
    registry, source = snapshot
    registry.verify()
    pq.write_table(pa.table({"tmdb_id": [91, 92]}), source)
    with pytest.raises(ValueError, match="Source bytes changed"):
        registry.verify()


def test_memory_source_connection_preserves_file(snapshot):
    registry, source = snapshot
    before = source.read_bytes()
    with registry.connect() as con:
        assert con.execute("SELECT count(*) FROM silver_movie").fetchone()[0] == 2
        con.execute("CREATE TEMP TABLE derived AS SELECT * FROM silver_movie")
    assert source.read_bytes() == before


def test_publication_and_modified_output_refused(snapshot):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config, "fixture")
    results = feature_fixture(publication, registry)
    output = publication.publish(registry, results, {"git_head": "fixture"})
    assert runtime.load_completed_run(output)["source_files_unchanged"]
    (output / "features/feature_catalog.json").write_text('{"tampered": true}', encoding="utf-8")
    with pytest.raises(ValueError, match="Artifact checksum mismatch"):
        runtime.load_completed_run(output)


def test_failed_quality_cannot_publish(snapshot):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config, "failed")
    results = feature_fixture(publication, registry)
    results["quality"]["status"] = "FAIL"
    with pytest.raises(ValueError, match="failed quality/feature"):
        publication.publish(registry, results, {})
    assert not (publication.path / "COMPLETED.json").exists()
    with pytest.raises(ValueError, match="completion marker"):
        runtime.load_completed_run(publication.path)


def test_source_changed_before_publication_refused(snapshot):
    registry, source = snapshot
    publication = runtime.RunPublication(registry.config, "source-change")
    results = feature_fixture(publication, registry)
    source.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Source bytes changed"):
        publication.publish(registry, results, {})
    assert not (publication.path / "COMPLETED.json").exists()


@pytest.mark.parametrize("relative", ["../secret", "/absolute", "C:/outside", "features/../../outside", "features/x:stream"])
def test_artifact_paths_confined(tmp_path, relative):
    with pytest.raises(ValueError):
        runtime.artifact_path(tmp_path, relative)


def test_completed_run_not_overwritten(snapshot):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config, "repeat")
    publication.publish(registry, feature_fixture(publication, registry), {})
    with pytest.raises(FileExistsError):
        runtime.RunPublication(registry.config, "repeat")


@pytest.mark.parametrize("status", [None, "NOT_RUN", "UNKNOWN", "INCOMPLETE"])
def test_unexecuted_gate_refuses_publication(snapshot, status):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config)
    results = feature_fixture(publication, registry)
    results["features"]["status"] = status
    with pytest.raises(ValueError, match="unexecuted"):
        publication.publish(registry, results, {})
    assert not (publication.path / "COMPLETED.json").exists()


def test_missing_required_output_refuses_publication(snapshot):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config)
    results = feature_fixture(publication, registry)
    (publication.path / "features/temporal_audit.json").unlink()
    with pytest.raises(ValueError, match="Required.*artifacts"):
        publication.publish(registry, results, {})


def test_consumer_reads_portable_bundle_but_blocks_p04(snapshot):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config, "consumer")
    output = publication.publish(registry, consumer_fixture(publication, registry), {})
    handoff = consumer.inspect_handoff(output)
    assert handoff["rows"] == handoff["trusted_franchise_memberships"] == 1
    assert consumer.candidate_feature_names(output) == consumer.P04_CANDIDATE_FEATURES
    with pytest.raises(ValueError, match="Historical availability"):
        consumer.predictive_feature_names(output)


def test_consumer_refuses_membership_outside_movie_grain(snapshot):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config, "bad-member")
    output = publication.publish(registry, consumer_fixture(publication, registry, True), {})
    with pytest.raises(ValueError, match="membership identity"):
        consumer.inspect_handoff(output)


def test_superseded_prototype_cannot_be_consumed(snapshot):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config, "superseded")
    output = publication.publish(registry, feature_fixture(publication, registry), {})
    runtime.write_json(output / "SUPERSEDED.json", {"reason": "Synthetic replaced prototype"})
    with pytest.raises(ValueError, match="superseded"):
        runtime.load_completed_run(output)


def _reseal(output):
    """Model a producer publishing a new manifest, not circumvent checksum tests."""
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    for entry in manifest["outputs"]:
        path = output / entry["path"]
        entry.update(size_bytes=path.stat().st_size, sha256=runtime.sha256_file(path))
    runtime.write_json(output / "manifest.json", manifest)
    runtime.write_json(output / "COMPLETED.json", {"run_id": manifest["run_id"], "manifest_sha256": runtime.sha256_file(output / "manifest.json")})


def test_candidate_policy_cannot_silently_certify_prediction(snapshot):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config)
    output = publication.publish(registry, consumer_fixture(publication, registry), {})
    policy_path = output / "features/p04_candidate_allowlist.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    policy["p04_approved"] = True
    runtime.write_json(policy_path, policy)
    _reseal(output)
    with pytest.raises(ValueError, match="candidate policy"):
        consumer.candidate_feature_names(output)


def test_contract_v1_still_readable_without_candidate_artifacts(snapshot):
    registry, _ = snapshot
    publication = runtime.RunPublication(registry.config)
    output = publication.publish(registry, consumer_fixture(publication, registry), {})
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    manifest.pop("artifact_contract_version")
    manifest["outputs"] = [entry for entry in manifest["outputs"] if entry["path"] in runtime.LEGACY_REQUIRED_OUTPUTS]
    runtime.write_json(output / "manifest.json", manifest)
    _reseal(output)
    assert consumer.inspect_handoff(output)["rows"] == 1
    with pytest.raises(ValueError, match="legacy run"):
        consumer.candidate_feature_names(output)
