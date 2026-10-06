"""Check exact local view mappings using only temporary source fixtures."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def catalog_fixture(tmp_path, monkeypatch):
    setup = Path(__file__).resolve().parents[2] / "src/02_data_quality/setup"
    prepare = load_module("p02_prepare_catalog_fixture", setup / "prepare_data.py")
    artifacts = tmp_path / "src/02_data_quality/artifacts/setup"
    ledger_path = artifacts / "download_manifest.json"
    for name, value in {
        "REPO_ROOT": tmp_path,
        "ARTIFACT_DIR": artifacts,
        "CHECKSUM_FILE": ledger_path,
    }.items():
        monkeypatch.setattr(prepare, name, value)
    # The catalog helper imports prepare_data by its script-local module name.
    # Restore sys.modules automatically after each test, including on failure.
    monkeypatch.setitem(sys.modules, "prepare_data", prepare)
    catalog = load_module("p02_local_catalog_under_test", setup / "build_local_catalog.py")
    parquet = tmp_path / "data/03_gold/dim_movie.parquet"
    parquet.parent.mkdir(parents=True)
    pq.write_table(pa.table({"movie_key": [1, 2]}), parquet)
    source_db = tmp_path / "data/movie_lakehouse.duckdb"
    with duckdb.connect(str(source_db)) as con:
        literal = parquet.as_posix().replace("'", "''")
        con.execute(f"CREATE VIEW dim_movie AS SELECT * FROM read_parquet('{literal}')")
    manifest = tmp_path / "fixture_manifest.json"
    entries = [
        {
            "path": file.relative_to(tmp_path).as_posix(),
            "file_id": f"fixture_source_{index}",
            "size_bytes": file.stat().st_size,
            "modified_time": "2026-09-26T00:00:00Z",
        }
        for index, file in enumerate((parquet, source_db))
    ]
    manifest.write_text(
        json.dumps({"schema_version": 1, "source_folder_url": "fixture", "files": entries}),
        encoding="utf-8",
    )
    artifacts.mkdir(parents=True)
    ledger_path.write_text(
        json.dumps(
            {
                "source_manifest_sha256": prepare.sha256_file(manifest),
                "files": [
                    {**entry, "sha256": prepare.sha256_file(tmp_path / entry["path"])}
                    for entry in entries
                ],
            }
        ),
        encoding="utf-8",
    )
    return catalog, manifest, parquet, source_db, artifacts


def write_catalog(path, parquet):
    with duckdb.connect(str(path)) as con:
        literal = parquet.as_posix().replace("'", "''")
        con.execute(f"CREATE VIEW dim_movie AS SELECT * FROM read_parquet('{literal}')")


def test_verify_catalog_accepts_exact_mapping(catalog_fixture):
    helper, manifest, parquet, _, artifacts = catalog_fixture
    output = artifacts / "valid.duckdb"
    write_catalog(output, parquet)
    spec, _ = helper.catalog_spec(manifest)

    assert helper.verify_catalog(output, spec) == [
        {
            "name": "dim_movie",
            "path": "data/03_gold/dim_movie.parquet",
            "rows": 2,
            "mapping_verified": True,
        }
    ]


def test_verify_catalog_rejects_wrong_file_even_with_equal_counts(catalog_fixture):
    helper, manifest, parquet, _, artifacts = catalog_fixture
    wrong = artifacts / "wrong.parquet"
    pq.write_table(pa.table({"movie_key": [91, 92]}), wrong)
    assert pq.ParquetFile(wrong).metadata.num_rows == pq.ParquetFile(parquet).metadata.num_rows
    output = artifacts / "wrong_mapping.duckdb"
    write_catalog(output, wrong)
    spec, _ = helper.catalog_spec(manifest)

    with pytest.raises(ValueError, match="wrong file or has an unexpected definition"):
        helper.verify_catalog(output, spec)


def test_build_is_idempotent_and_preserves_sources(catalog_fixture):
    helper, manifest, parquet, source_db, artifacts = catalog_fixture
    source_hashes = {path: helper.sha256_file(path) for path in (parquet, source_db)}
    output = artifacts / "local.duckdb"

    first = helper.build(manifest, output)
    output_hash = helper.sha256_file(output)
    second = helper.build(manifest, output)

    assert first["status"] == "created_local_catalog"
    assert second["status"] == "verified_existing_local_catalog"
    assert first["relations"] == second["relations"]
    assert first["local_catalog_ready"] and second["local_catalog_ready"]
    assert first["source_catalog_unchanged"] and second["source_catalog_unchanged"]
    assert helper.sha256_file(output) == output_hash
    assert {path: helper.sha256_file(path) for path in source_hashes} == source_hashes
