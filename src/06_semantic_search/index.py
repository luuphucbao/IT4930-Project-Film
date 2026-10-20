"""Cosine-similarity index over the P06 corpus.

The corpus is ~8.700 x 384 float32 (~13 MB), so an exhaustive matrix product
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


@dataclass
class SemanticIndex:
    """Movie corpus plus its embedding matrix."""

    corpus: pd.DataFrame
    embeddings: np.ndarray
    model_name: str = EMBEDDING_MODEL
    stats: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if len(self.corpus) != len(self.embeddings):
            raise ValueError(
                f"corpus has {len(self.corpus)} rows but {len(self.embeddings)} vectors"
            )

    def __len__(self) -> int:
        return len(self.corpus)

    @property
    def dimension(self) -> int:
        return int(self.embeddings.shape[1])

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 10,
        exclude_movie_key: int | None = None,
        min_score: float | None = None,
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

    @staticmethod
    def exists(directory=None) -> bool:
        directory = ensure_artifact_dir() if directory is None else directory
        return (directory / INDEX_META_FILE.name).exists()
