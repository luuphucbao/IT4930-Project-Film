# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/embedder.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Lớp bao bọc bộ mã hóa Sentence-BERT nạp lười (lazy-import) để chuyển
#            văn bản phim và truy vấn tự do thành vector chuẩn hóa L2 384 chiều.
# ==============================================================================

"""Sentence-BERT encoder wrapper.

``sentence-transformers`` pulls in torch, so it is imported lazily: the corpus
builder and the test suite stay runnable before the model weights exist.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import EMBEDDING_DIM, EMBEDDING_MODEL

_INSTALL_HINT = (
    "sentence-transformers is not installed. Run:\n"
    "  .venv/Scripts/python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu\n"
    "  .venv/Scripts/python.exe -m pip install -r requirements.txt"
)


# Nạp mô hình SentenceTransformer theo tên cấu hình, báo hướng dẫn cài đặt nếu thiếu thư viện.
def load_model(model_name: str = EMBEDDING_MODEL):
    """Load a SentenceTransformer, with an actionable error when deps are missing."""
    try:
        from sentence_transformers import SentenceTransformer
        from transformers.utils import logging as transformers_logging
    except ImportError as error:  # pragma: no cover - depends on local env
        raise RuntimeError(_INSTALL_HINT) from error
    # The weight-loading bar would otherwise interleave with the demo output.
    transformers_logging.disable_progress_bar()
    return SentenceTransformer(model_name)


# [P06-SBERT-EMBEDDER] Mã hóa văn bản bằng Sentence-BERT all-MiniLM-L6-v2 (384 chiều float32) chuẩn hóa L2 cho tích vô hướng Cosine
class Embedder:
    """Encodes movie documents and free-text queries into a shared vector space."""

    # Khởi tạo bộ mã hóa với tên mô hình Sentence-BERT và kích thước lô xử lý.
    def __init__(self, model_name: str = EMBEDDING_MODEL, batch_size: int = 64):
        self.model_name = model_name
        self.batch_size = batch_size
        self._model = None

    # Nạp lười và trả về thực thể mô hình SentenceTransformer dùng chung trong đối tượng.
    @property
    def model(self):
        if self._model is None:
            self._model = load_model(self.model_name)
        return self._model

    # Trả về số chiều vector nhúng của mô hình Sentence-BERT đang nạp.
    @property
    def dimension(self) -> int:
        return int(self.model.get_sentence_embedding_dimension())

    # Mã hóa danh sách văn bản kho phim thành mảng vector float32 đã chuẩn hóa L2.
    def encode_documents(self, texts: list[str], show_progress: bool = True) -> np.ndarray:
        """Encode corpus documents as L2-normalised float32 vectors."""
        return self._encode(texts, show_progress)

    # Mã hóa một câu truy vấn tìm kiếm đơn lẻ thành vector float32 chuẩn hóa L2.
    def encode_query(self, text: str) -> np.ndarray:
        """Encode a single search query as one L2-normalised vector."""
        return self._encode([text], show_progress=False)[0]

    # Thực thi mã hóa văn bản qua Sentence-BERT, ép kiểu float32 và kiểm tra đúng số chiều 384.
    def _encode(self, texts: list[str], show_progress: bool) -> np.ndarray:
        vectors = self.model.encode(
            texts,
            batch_size=self.batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=show_progress,
        )
        vectors = np.asarray(vectors, dtype=np.float32)
        if vectors.shape[1] != EMBEDDING_DIM:
            raise ValueError(
                f"{self.model_name} produced {vectors.shape[1]} dimensions, "
                f"expected {EMBEDDING_DIM} as stated in the P06 report."
            )
        return vectors


# Mã hóa toàn bộ cột văn bản `text` của DataFrame kho phim thành ma trận vector nhúng.
def encode_corpus(frame: pd.DataFrame, embedder: Embedder | None = None) -> np.ndarray:
    """Encode the ``text`` column of a corpus frame."""
    embedder = embedder or Embedder()
    return embedder.encode_documents(frame["text"].tolist())
