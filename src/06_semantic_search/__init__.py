# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/__init__.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Khởi tạo gói tìm kiếm phim theo ngữ nghĩa P06 và xuất khẩu các lớp,
#            hàm, hằng số công khai phục vụ phân hệ P09 (Hybrid) và P10 (Web).
# ==============================================================================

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
