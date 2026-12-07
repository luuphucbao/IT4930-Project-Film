# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/shared/embeddings.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Mã hóa văn bản bằng mô hình SentenceTransformer đóng băng theo cơ chế chia đoạn (chunking) và gộp trung bình có trọng số token.
# ==============================================================================
"""Frozen Transformer encoding shared by semantic, sentiment and ablation."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class EmbeddingConfig:
    embedding_batch_size: int = 32
    device: str = "cpu"


# Chia văn bản dài thành các đoạn token, mã hóa qua SentenceTransformer, gộp trung bình theo trọng số độ dài và chuẩn hóa L2.
def embed_documents(documents: list[str], model_path: str, config: EmbeddingConfig):
    """Encode mọi đoạn token, rồi gom về một embedding cho mỗi document.

    Không chỉ giữ phần đầu của danh sách tag dài. Trung bình có trọng số số
    token giúp đoạn cuối ngắn không có ảnh hưởng ngang đoạn đầy đủ.
    """
    from sentence_transformers import SentenceTransformer
    encoder = SentenceTransformer(model_path, device=config.device)
    tokenizer = encoder.tokenizer
    capacity = encoder.max_seq_length - tokenizer.num_special_tokens_to_add(pair=False)
    if capacity <= 0:
        raise ValueError("Invalid embedding model token capacity")
    # owners[i] chỉ document gốc của chunk i, dùng để gom vectors bên dưới.
    chunks, owners, token_weights = [], [], []
    for index, text in enumerate(documents):
        ids = tokenizer.encode(text, add_special_tokens=False, truncation=False, verbose=False)
        for start in range(0, max(1, len(ids)), capacity):
            chunk = ids[start:start + capacity]
            chunks.append(tokenizer.decode(chunk, skip_special_tokens=True) or " ")
            owners.append(index)
            token_weights.append(max(1, len(chunk)))
    vectors = encoder.encode(chunks, batch_size=config.embedding_batch_size,
                             show_progress_bar=True, convert_to_numpy=True,
                             normalize_embeddings=False)
    # np.add.at cộng nhiều chunks vào đúng document, sau đó chuẩn hóa L2.
    pooled = np.zeros((len(documents), vectors.shape[1]), dtype=np.float64)
    weights = np.zeros(len(documents))
    np.add.at(pooled, owners, vectors * np.asarray(token_weights)[:, None])
    np.add.at(weights, owners, token_weights)
    pooled /= weights[:, None]
    norms = np.linalg.norm(pooled, axis=1, keepdims=True)
    pooled /= np.maximum(norms, 1e-12)
    return pooled.astype(np.float32), {
        "embedding_model": model_path, "embedding_max_seq_length": encoder.max_seq_length,
        "embedding_chunks": len(chunks),
        "embedding_chunk_pooling": "token-count-weighted mean over all token chunks, then L2 normalization",
        "multi_chunk_documents": int((np.bincount(owners, minlength=len(documents)) > 1).sum())}


