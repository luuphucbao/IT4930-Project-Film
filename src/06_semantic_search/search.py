"""Query facade for P06 — the entry point P09 and P10 consume.

Stage 1 of the two-stage hybrid recommender: given a free-text description or a
seed movie, retrieve the Top-K semantically nearest candidates.
"""

from __future__ import annotations

import re
import numpy as np
import pandas as pd

from .config import DEFAULT_TOP_K
from .corpus import corpus_stats, load_corpus
from .embedder import Embedder
from .index import SemanticIndex


class SemanticSearchEngine:
    """Pairs a :class:`SemanticIndex` with the encoder that produced it."""

    def __init__(self, index: SemanticIndex, embedder: Embedder | None = None):
        self.index = index
        self._embedder = embedder

    def __len__(self) -> int:
        return len(self.index)

    @property
    def dimension(self) -> int:
        return self.index.dimension

    @property
    def embedder(self) -> Embedder:
        if self._embedder is None:
            self._embedder = Embedder(self.index.model_name)
        return self._embedder

    # ---------------------------------------------------------------- builders

    @classmethod
    def build(
        cls,
        embedder: Embedder | None = None,
        show_progress: bool = True,
        save: bool = True,
    ) -> "SemanticSearchEngine":
        """Load the corpus, encode it and return a ready-to-query engine."""
        corpus = load_corpus()
        embedder = embedder or Embedder()
        embeddings = embedder.encode_documents(corpus["text"].tolist(), show_progress=show_progress)
        index = SemanticIndex(
            corpus=corpus,
            embeddings=embeddings,
            model_name=embedder.model_name,
            stats=corpus_stats(corpus),
        )
        if save:
            index.save()
        return cls(index, embedder)

    @classmethod
    def load(cls, embedder: Embedder | None = None) -> "SemanticSearchEngine":
        """Reopen a previously saved index without re-encoding the corpus."""
        return cls(SemanticIndex.load(), embedder)

    # ----------------------------------------------------------------- queries

    def search_text(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        genres_filter: list[str] | None = None,
        year_range: tuple[int, int] | None = None,
    ) -> pd.DataFrame:
        """Retrieve the ``top_k`` movies nearest to a free-text query."""
        return self.index.search(
            self.embedder.encode_query(query),
            top_k=top_k,
            genres_filter=genres_filter,
            year_range=year_range,
        )

    def search_similar_to_movie(
        self,
        title: str | None = None,
        movie_key: int | None = None,
        release_year: int | None = None,
        top_k: int = DEFAULT_TOP_K,
        min_score: float | None = None,
        genres_filter: list[str] | None = None,
        year_range: tuple[int, int] | None = None,
    ) -> pd.DataFrame:
        """Retrieve the ``top_k`` movies nearest to a seed movie, seed excluded."""
        seed_key, seed_vector = self.seed_vector(
            title=title, movie_key=movie_key, release_year=release_year
        )
        return self.index.search(
            seed_vector,
            top_k=top_k,
            exclude_movie_key=seed_key,
            min_score=min_score,
            genres_filter=genres_filter,
            year_range=year_range,
        )

    def seed_vector(
        self,
        title: str | None = None,
        movie_key: int | None = None,
        release_year: int | None = None,
    ) -> tuple[int, np.ndarray]:
        """Resolve a seed movie to its ``(movie_key, embedding)`` pair."""
        if movie_key is None and not title:
            raise ValueError("pass either title or movie_key")
        if movie_key is None:
            movie_key = int(self.resolve_title(title, release_year=release_year)["movie_key"])
        position = self._position_of(movie_key)
        if position is None:
            raise KeyError(f"movie_key {movie_key} is not in the corpus")
        return movie_key, self.index.embeddings[position]

    def resolve_title(self, title: str, release_year: int | None = None) -> pd.Series:
        """Find a corpus movie by exact, then case-insensitive substring title match.

        Supports disambiguation by year via ``release_year`` or syntax ``"Title (YYYY)"``.
        """
        clean_title = title.strip()
        parsed_year = release_year
        m = re.match(r"^(.*?)\s*\((\d{4})\)$", clean_title)
        if m:
            clean_title = m.group(1).strip()
            parsed_year = int(m.group(2))

        titles = self.index.corpus["title"]
        exact = self.index.corpus[titles.str.casefold() == clean_title.casefold()]
        candidates = exact

        if candidates.empty:
            candidates = self.index.corpus[titles.str.contains(clean_title, case=False, regex=False)]

        if candidates.empty:
            raise KeyError(f"no corpus movie matches title {title!r}")

        if parsed_year is not None:
            matched_year = candidates[candidates["release_year"] == parsed_year]
            if not matched_year.empty:
                return matched_year.iloc[0]

        # Prioritize entries with enriched plot/tags if multiple matches exist
        if len(candidates) > 1:
            if "omdb_plot" in candidates.columns:
                has_enr = candidates[candidates["omdb_plot"].str.len() > 0]
                if not has_enr.empty:
                    return has_enr.iloc[0]

        return candidates.iloc[0]

    def _position_of(self, movie_key: int) -> int | None:
        matches = np.flatnonzero(self.index.corpus["movie_key"].to_numpy() == movie_key)
        return int(matches[0]) if matches.size else None


# Alias conforming to BTL Project Specification
SemanticMovieRetriever = SemanticSearchEngine
