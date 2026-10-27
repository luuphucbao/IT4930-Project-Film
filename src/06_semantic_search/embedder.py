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


class Embedder:
    """Encodes movie documents and free-text queries into a shared vector space."""

    def __init__(self, model_name: str = EMBEDDING_MODEL, batch_size: int = 64):
        self.model_name = model_name
        self.batch_size = batch_size
        self._model = None

    @property
    def model(self):
        if self._model is None:
            self._model = load_model(self.model_name)
        return self._model

    @property
    def dimension(self) -> int:
        return int(self.model.get_sentence_embedding_dimension())

    def encode_documents(self, texts: list[str], show_progress: bool = True) -> np.ndarray:
        """Encode corpus documents as L2-normalised float32 vectors."""
        return self._encode(texts, show_progress)

    def encode_query(self, text: str) -> np.ndarray:
        """Encode a single search query as one L2-normalised vector."""
        return self._encode([text], show_progress=False)[0]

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


def encode_corpus(frame: pd.DataFrame, embedder: Embedder | None = None) -> np.ndarray:
    """Encode the ``text`` column of a corpus frame."""
    embedder = embedder or Embedder()
    return embedder.encode_documents(frame["text"].tolist())
