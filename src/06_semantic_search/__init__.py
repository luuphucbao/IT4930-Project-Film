"""P06: content-based semantic movie retrieval over Sentence-BERT embeddings.

Provides candidate retrieval for the Two-Stage Hybrid Recommender (P09)
and interactive exploration for Streamlit Web Platform (P10).
"""

from .config import DEFAULT_TOP_K, EMBEDDING_DIM, EMBEDDING_MODEL
from .corpus import compose_text, corpus_stats, load_corpus
from .embedder import Embedder
from .index import SemanticIndex
from .search import SemanticMovieRetriever, SemanticSearchEngine

__all__ = [
    "DEFAULT_TOP_K",
    "EMBEDDING_DIM",
    "EMBEDDING_MODEL",
    "Embedder",
    "SemanticIndex",
    "SemanticMovieRetriever",
    "SemanticSearchEngine",
    "compose_text",
    "corpus_stats",
    "load_corpus",
]
