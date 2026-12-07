# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/index.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Chỉ mục tìm kiếm tương đồng cosine chính xác trên ma trận vector
#            nhúng float32, hỗ trợ lọc thể loại/năm/ngưỡng điểm và lưu/nạp đĩa.
# ==============================================================================

"""Cosine-similarity index over the P06 corpus.

The corpus is ~10,800 x 384 float32 (~16 MB), so an exhaustive matrix product
beats an approximate-nearest-neighbour library on both latency and dependency
count. Because every vector is L2-normalised, cosine similarity is a dot product.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import (
    CORPUS_FILE,
    EMBEDDINGS_FILE,
    EMBEDDING_MODEL,
    INDEX_META_FILE,
    ensure_artifact_dir,
)

RESULT_COLUMNS = ["rank", "movie_key", "title", "release_year", "genres", "score", "overview"]


# [P06-EXACT-INDEX] Tìm kiếm Cosine chính xác (embeddings @ query_vector) + lọc trước & chọn Top-K O(N) bằng np.argpartition
@dataclass
class SemanticIndex:
    """Movie corpus plus its embedding matrix."""

    corpus: pd.DataFrame
    embeddings: np.ndarray
    model_name: str = EMBEDDING_MODEL
    stats: dict = field(default_factory=dict)

    # Kiểm tra tính nhất quán giữa số dòng kho phim và số vector trong ma trận nhúng sau khi khởi tạo.
    def __post_init__(self) -> None:
        if len(self.corpus) != len(self.embeddings):
            raise ValueError(
                f"corpus has {len(self.corpus)} rows but {len(self.embeddings)} vectors"
            )

    # Trả về tổng số phim đang được lập chỉ mục trong đối tượng SemanticIndex.
    def __len__(self) -> int:
        return len(self.corpus)

    # Trả về số chiều của mỗi vector nhúng phim trong chỉ mục.
    @property
    def dimension(self) -> int:
        return int(self.embeddings.shape[1])

    # Tìm Top-K phim gần nhất với vector truy vấn bằng tích vô hướng cosine, có lọc trước theo khóa loại trừ, ngưỡng điểm, thể loại và khoảng năm.
    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 10,
        exclude_movie_key: int | None = None,
        min_score: float | None = None,
        genres_filter: list[str] | None = None,
        year_range: tuple[int, int] | None = None,
    ) -> pd.DataFrame:
        """Return the ``top_k`` nearest movies to a normalised query vector.

        Excluded and below-threshold movies are dropped from the candidate pool
        rather than pushed to the bottom, so a filtered search returns fewer
        than ``top_k`` rows instead of padding with matches the caller rejected.
        """
        scores = self.embeddings @ np.asarray(query_vector, dtype=np.float32)
        eligible = np.ones(len(self), dtype=bool)
        if exclude_movie_key is not None:
            eligible &= self.corpus["movie_key"].to_numpy() != exclude_movie_key
        if min_score is not None:
            eligible &= scores >= min_score
        if year_range is not None:
            min_y, max_y = year_range
            years = pd.to_numeric(self.corpus["release_year"], errors="coerce").to_numpy()
            eligible &= (years >= min_y) & (years <= max_y)
        if genres_filter:
            requested = {g.strip().lower() for g in genres_filter if g and g.strip()}
            if requested:
                genre_series = self.corpus["genres"].fillna("").astype(str)
                genre_mask = np.array(
                    [
                        bool({part.strip().lower() for part in val.split(",") if part.strip()} & requested)
                        for val in genre_series
                    ],
                    dtype=bool,
                )
                eligible &= genre_mask

        pool = np.flatnonzero(eligible)
        if pool.size == 0:
            empty = self.corpus.iloc[:0].copy()
            empty["rank"] = pd.Series(dtype="int64")
            empty["score"] = pd.Series(dtype="float64")
            return empty[RESULT_COLUMNS].reset_index(drop=True)

        top_k = max(1, min(top_k, pool.size))
        selected = pool[np.argpartition(-scores[pool], top_k - 1)[:top_k]]
        candidate_idx = selected[np.argsort(-scores[selected])]

        rows = self.corpus.iloc[candidate_idx].copy()
        rows.insert(0, "rank", np.arange(1, len(rows) + 1))
        rows["score"] = scores[candidate_idx].round(6)
        rows["overview"] = rows["overview"].str.slice(0, 160)
        return rows[RESULT_COLUMNS].reset_index(drop=True)

    # Tính điểm tương đồng cosine cho một danh sách movie_key ứng viên chỉ định và sắp xếp giảm dần.
    def score_candidates(
        self,
        query_vector: np.ndarray,
        candidate_movie_keys: list[int] | np.ndarray,
    ) -> pd.DataFrame:
        """Compute cosine similarities for a designated list of candidate movie keys."""
        query_vec = np.asarray(query_vector, dtype=np.float32)
        candidate_keys = np.asarray(candidate_movie_keys, dtype=np.int64)

        key_to_pos = {int(k): i for i, k in enumerate(self.corpus["movie_key"].to_numpy())}
        valid_positions = []
        valid_keys = []
        for k in candidate_keys:
            pos = key_to_pos.get(int(k))
            if pos is not None:
                valid_positions.append(pos)
                valid_keys.append(int(k))

        if not valid_positions:
            return pd.DataFrame(columns=["movie_key", "score"]).astype(
                {"movie_key": "int64", "score": "float64"}
            )

        candidate_embeddings = self.embeddings[valid_positions]
        scores = (candidate_embeddings @ query_vec).round(6)

        result = pd.DataFrame({"movie_key": valid_keys, "score": scores})
        return result.sort_values("score", ascending=False).reset_index(drop=True)

    # Lưu kho phim (Parquet), ma trận vector nhúng (.npy) và tệp metadata (.json) vào thư mục tạo phẩm.
    def save(self, directory=None) -> dict:
        """Persist corpus, embeddings and metadata to the artifact directory."""
        directory = ensure_artifact_dir() if directory is None else directory
        directory.mkdir(parents=True, exist_ok=True)
        corpus_path = directory / CORPUS_FILE.name
        embeddings_path = directory / EMBEDDINGS_FILE.name
        meta_path = directory / INDEX_META_FILE.name

        self.corpus.to_parquet(corpus_path, index=False)
        np.save(embeddings_path, self.embeddings)
        manifest = {
            "model_name": self.model_name,
            "movies": len(self),
            "dimension": self.dimension,
            "corpus_file": corpus_path.name,
            "embeddings_file": embeddings_path.name,
            "stats": self.stats,
        }
        meta_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return manifest

    # Nạp lại đối tượng SemanticIndex từ các tệp tạo phẩm đã lưu trên đĩa, báo lệnh dựng nếu chưa tồn tại.
    @classmethod
    def load(cls, directory=None) -> "SemanticIndex":
        directory = ensure_artifact_dir() if directory is None else directory
        meta_path = directory / INDEX_META_FILE.name
        if not meta_path.exists():
            # Artifacts are gitignored, so a fresh clone always lands here first.
            raise FileNotFoundError(
                f"No P06 index in {directory}. Build it once with:\n"
                "  .venv/Scripts/python.exe -m src.06_semantic_search.run --rebuild"
            )
        manifest = json.loads(meta_path.read_text(encoding="utf-8"))
        corpus = pd.read_parquet(directory / manifest["corpus_file"])
        embeddings = np.load(directory / manifest["embeddings_file"])
        return cls(
            corpus=corpus,
            embeddings=embeddings,
            model_name=manifest["model_name"],
            stats=manifest.get("stats", {}),
        )

    # Kiểm tra xem tệp metadata của chỉ mục P06 đã tồn tại trong thư mục tạo phẩm hay chưa.
    @staticmethod
    def exists(directory=None) -> bool:
        directory = ensure_artifact_dir() if directory is None else directory
        return (directory / INDEX_META_FILE.name).exists()
