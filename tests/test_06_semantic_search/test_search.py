"""Query facade behaviour, exercised with a stub encoder (no torch needed)."""

import importlib

import numpy as np
import pytest

index_module = importlib.import_module("src.06_semantic_search.index")
search_module = importlib.import_module("src.06_semantic_search.search")
embedder_module = importlib.import_module("src.06_semantic_search.embedder")

DIM = 384


def unit(*values: float) -> np.ndarray:
    vector = np.zeros(DIM, dtype=np.float32)
    vector[: len(values)] = values
    return vector / np.linalg.norm(vector)


class StubEmbedder:
    """Maps a query string to a fixed vector so ranking stays hand-checkable."""

    model_name = "stub"

    def __init__(self, vectors: dict[str, np.ndarray]):
        self.vectors = vectors

    def encode_query(self, text: str) -> np.ndarray:
        return self.vectors[text]


@pytest.fixture
def engine():
    import pandas as pd

    corpus = pd.DataFrame(
        {
            "movie_key": [1, 2, 3],
            "title": ["Alpha", "Beta", "Gamma"],
            "release_year": [2026, 2026, 2026],
            "genres": ["Drama", "Comedy", "Horror"],
            "overview": ["a", "b", "c"],
        }
    )
    embeddings = np.vstack([unit(1, 0), unit(0.9, 0.1), unit(0, 1)]).astype(np.float32)
    index = index_module.SemanticIndex(corpus=corpus, embeddings=embeddings, model_name="stub")
    return search_module.SemanticSearchEngine(index, StubEmbedder({"space": unit(1, 0)}))


def test_search_text_ranks_the_matching_movie_first(engine):
    assert list(engine.search_text("space", top_k=3)["title"]) == ["Alpha", "Beta", "Gamma"]


def test_search_similar_to_movie_drops_the_seed(engine):
    results = engine.search_similar_to_movie(movie_key=1, top_k=3)
    assert 1 not in set(results["movie_key"])
    assert results.iloc[0]["title"] == "Beta"


def test_seed_vector_returns_the_stored_embedding(engine):
    movie_key, vector = engine.seed_vector(movie_key=2)
    assert movie_key == 2
    np.testing.assert_allclose(vector, engine.index.embeddings[1])


def test_seed_vector_rejects_unknown_movie_key(engine):
    with pytest.raises(KeyError, match="not in the corpus"):
        engine.seed_vector(movie_key=999)


def test_seed_vector_requires_a_seed(engine):
    with pytest.raises(ValueError, match="title or movie_key"):
        engine.seed_vector()


def test_resolve_title_prefers_exact_then_substring(engine):
    assert int(engine.resolve_title("Beta")["movie_key"]) == 2
    assert int(engine.resolve_title("bet")["movie_key"]) == 2
    with pytest.raises(KeyError, match="no corpus movie"):
        engine.resolve_title("Nonexistent")


def test_default_top_k_matches_the_reported_retrieval_depth():
    assert search_module.DEFAULT_TOP_K == 50


def test_encode_documents_flags_a_wrong_embedding_width():
    class WrongWidth:
        def encode(self, texts, **kwargs):
            return np.zeros((len(texts), 128), dtype=np.float32)

    embedder = embedder_module.Embedder()
    embedder._model = WrongWidth()
    with pytest.raises(ValueError, match="produced 128 dimensions, expected 384"):
        embedder.encode_documents(["x"], show_progress=False)


def test_missing_sentence_transformers_gives_an_install_hint():
    import builtins

    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name.startswith("sentence_transformers"):
            raise ImportError("blocked for test")
        return real_import(name, *args, **kwargs)

    builtins.__import__ = blocked
    try:
        with pytest.raises(RuntimeError, match="requirements-p06.in"):
            embedder_module.load_model()
    finally:
        builtins.__import__ = real_import
