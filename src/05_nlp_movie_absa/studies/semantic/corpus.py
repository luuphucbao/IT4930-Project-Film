# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/corpus.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Xây dựng kho văn bản cấp phim dùng chung, chia tập train/test tách biệt và tạo mã băm SHA-256 kiểm chứng tính bất biến cho các mô hình chủ đề.
# ==============================================================================
"""A shared movie-level corpus and disjoint split for all topic models."""
from __future__ import annotations
import hashlib
import numpy as np
import pandas as pd
from ...shared.normalization import soft_normalize as normalize_tag
from ...shared.contracts import require_columns


# Chuẩn hóa, khử trùng lặp và gộp các tag theo từng phim thành kho văn bản chung, có tùy chọn lấy mẫu tối đa theo seed cố định.
def build_corpus(tags: pd.DataFrame, max_documents: int = 5000, seed: int = 42) -> pd.DataFrame:
    require_columns(tags, {"movielens_movie_id", "tag"})
    if max_documents < 0:
        raise ValueError("max_documents must be nonnegative; 0 means all films")
    frame = tags[["movielens_movie_id", "tag"]].copy()
    mapping = {v: normalize_tag(str(v)) for v in frame.tag.dropna().unique()}
    frame["text"] = frame.tag.map(mapping).fillna("")
    frame = frame[frame.movielens_movie_id.notna() & frame.text.ne("")]
    rows = (frame[["movielens_movie_id", "text"]].drop_duplicates()
            .sort_values(["movielens_movie_id", "text"])
            .groupby("movielens_movie_id").text.agg(" ".join).rename("text").reset_index())
    rows = rows.rename(columns={"movielens_movie_id": "document_id"})
    if max_documents and len(rows) > max_documents:
        rows = rows.sample(n=max_documents, random_state=seed).sort_values("document_id")
    return rows.reset_index(drop=True)


# Chia ngẫu nhiên kho văn bản phim thành hai tập train và test tách biệt hoàn toàn theo tỷ lệ và seed cho trước.
def split_corpus(corpus: pd.DataFrame, test_fraction: float = .2, seed: int = 42) -> pd.DataFrame:
    if len(corpus) < 10 or not 0 < test_fraction < 1:
        raise ValueError("Need at least 10 documents and 0 < test_fraction < 1")
    indices = np.random.default_rng(seed).permutation(len(corpus))
    n_test = max(1, round(len(corpus) * test_fraction))
    if n_test >= len(corpus) - 1:
        raise ValueError("At least two training documents are required")
    result = corpus.copy()
    result["split"] = "train"
    result.loc[indices[:n_test], "split"] = "test"
    return result


# Tính mã băm SHA-256 trên toàn bộ nội dung (document_id, text, split) của kho văn bản để khóa phiên bản dữ liệu.
def corpus_digest(corpus: pd.DataFrame) -> str:
    content = corpus[["document_id", "text", "split"]].to_json(orient="records", force_ascii=False)
    return hashlib.sha256(content.encode()).hexdigest()
