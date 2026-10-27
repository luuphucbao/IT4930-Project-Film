"""Ranking, self-exclusion, candidate scoring and persistence for the cosine index."""

import importlib

import numpy as np
import pandas as pd
import pytest

index_module = importlib.import_module("src.06_semantic_search.index")

DIM = 384


def unit(*values: float) -> np.ndarray:
    """Pad a short vector to 384 dims and normalise it."""
    vector = np.zeros(DIM, dtype=np.float32)
    vector[: len(values)] = values
    return vector / np.linalg.norm(vector)


def make_corpus(titles: list[str]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "movie_key": list(range(1, len(titles) + 1)),
            "title": titles,
            "release_year": [2010 + i for i in range(len(titles))],
            "genres": ["Drama" if i % 2 == 0 else "Sci-Fi" for i in range(len(titles))],
            "overview": [f"Overview of {title}" for title in titles],
        }
    )


@pytest.fixture
def index():
    corpus = make_corpus(["Alpha", "Beta", "Gamma"])
    embeddings = np.vstack([unit(1, 0), unit(0.9, 0.1), unit(0, 1)]).astype(np.float32)
    return index_module.SemanticIndex(corpus=corpus, embeddings=embeddings, model_name="stub")


def test_search_returns_nearest_first(index):
    results = index.search(unit(1, 0), top_k=3)
    assert list(results["title"]) == ["Alpha", "Beta", "Gamma"]
    assert list(results["rank"]) == [1, 2, 3]
    assert results["score"].is_monotonic_decreasing


def test_search_respects_top_k(index):
    assert len(index.search(unit(1, 0), top_k=2)) == 2
    # Asking for more than the corpus holds returns the corpus, not an error.
    assert len(index.search(unit(1, 0), top_k=99)) == 3


def test_search_excludes_the_seed_movie(index):
    results = index.search(unit(1, 0), top_k=3, exclude_movie_key=1)
    assert 1 not in set(results["movie_key"])
    assert results.iloc[0]["title"] == "Beta"


def test_min_score_filters_weak_matches(index):
    # Beta sits at cos = 0.99388, Gamma at 0.0, so only Alpha clears 0.995.
    strict = index.search(unit(1, 0), top_k=3, min_score=0.995)
    assert list(strict["title"]) == ["Alpha"]


def test_search_with_genres_filter(index):
    scifi_only = index.search(unit(1, 0), top_k=3, genres_filter=["Sci-Fi"])
    assert len(scifi_only) == 1
    assert scifi_only.iloc[0]["title"] == "Beta"


def test_search_with_year_range(index):
    # Alpha=2010, Beta=2011, Gamma=2012
    early = index.search(unit(1, 0), top_k=3, year_range=(2010, 2011))
    assert list(early["title"]) == ["Alpha", "Beta"]


def test_score_candidates_for_p09(index):
    # Pass candidate movie keys [3, 2]
    scores_df = index.score_candidates(unit(1, 0), [3, 2])
    assert list(scores_df["movie_key"]) == [2, 3]  # Beta (cos ~0.99) ranked above Gamma (cos ~0.0)
    assert scores_df.iloc[0]["score"] > scores_df.iloc[1]["score"]

    # Unknown movie key is safely ignored
    empty_res = index.score_candidates(unit(1, 0), [999])
    assert empty_res.empty


def test_filtering_everything_out_returns_an_empty_frame(index):
    results = index.search(unit(1, 0), top_k=3, min_score=1.5)
    assert results.empty
    assert list(results.columns) == index_module.RESULT_COLUMNS


def test_result_columns_are_the_p09_handoff_contract(index):
    assert list(index.search(unit(1, 0), top_k=1).columns) == index_module.RESULT_COLUMNS
    assert "text" not in index_module.RESULT_COLUMNS


def test_overview_is_truncated_in_results(index):
    index.corpus.loc[0, "overview"] = "x" * 500
    assert len(index.search(unit(1, 0), top_k=1).iloc[0]["overview"]) == 160


def test_mismatched_corpus_and_embeddings_are_rejected():
    with pytest.raises(ValueError, match="corpus has 3 rows but 2 vectors"):
        index_module.SemanticIndex(corpus=make_corpus(["A", "B", "C"]), embeddings=np.zeros((2, DIM)))


def test_save_and_load_roundtrip(index, tmp_path):
    manifest = index.save(tmp_path)
    assert manifest["movies"] == 3
    assert manifest["dimension"] == DIM
    assert manifest["model_name"] == "stub"

    restored = index_module.SemanticIndex.load(tmp_path)
    assert len(restored) == 3
    assert list(restored.corpus["title"]) == ["Alpha", "Beta", "Gamma"]
    np.testing.assert_allclose(restored.embeddings, index.embeddings)


def test_exists_detects_a_missing_index(tmp_path):
    assert not index_module.SemanticIndex.exists(tmp_path)
    index_module.SemanticIndex(corpus=make_corpus(["A"]), embeddings=np.zeros((1, DIM))).save(tmp_path)
    assert index_module.SemanticIndex.exists(tmp_path)


def test_load_without_artifacts_says_how_to_build(tmp_path):
    # A fresh clone has no artifacts/ because the directory is gitignored.
    with pytest.raises(FileNotFoundError, match="run --rebuild"):
        index_module.SemanticIndex.load(tmp_path)
