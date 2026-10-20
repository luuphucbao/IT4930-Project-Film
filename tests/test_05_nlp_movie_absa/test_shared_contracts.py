"""Shared normalization, input contracts and read-only source checks."""

import importlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
tags = importlib.import_module("src.05_nlp_movie_absa.studies.semantic.tag_filter")
loader = importlib.import_module("src.05_nlp_movie_absa.shared.data_loader")
contracts = importlib.import_module("src.05_nlp_movie_absa.shared.contracts")


def test_normalization_preserves_meaning():
    assert tags.soft_normalize("  NOT   good!  ") == "not good!"
    assert tags.soft_normalize("Mindfuck / sci-fi") == "mindfuck / sci-fi"
    assert tags.soft_normalize(None) == ""
    assert tags.soft_normalize("ＭＡＳＴＥＲＰＩＥＣＥ") == "masterpiece"


def test_missing_db_is_not_created(tmp_path):
    path = tmp_path / "missing.duckdb"
    try:
        with loader.connect_read_only(path):
            pass
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("Missing source must fail")
    assert not path.exists()


def test_missing_columns_fail_clearly():
    class Frame:
        columns = ["tag"]

    try:
        contracts.require_columns(Frame(), {"tag", "movie_key"})
    except ValueError as exc:
        assert "movie_key" in str(exc)
    else:
        raise AssertionError("Invalid contract must fail")
