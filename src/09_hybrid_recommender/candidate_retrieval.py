"""Stage 1: Multi-Channel Candidate Retrieval Engine.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

import numpy as np

from .config import (
    STAGE1_CANDIDATE_POOL_SIZE,
    STAGE1_METADATA_LIMIT,
    STAGE1_P05_LIMIT,
    STAGE1_P06_LIMIT,
    STAGE1_P08_LIMIT,
)
from .corpus_bridge import MovieMetadata, UnifiedMovieCatalog


@dataclass
class CandidateMovie:
    movie_key: int
    title: str
    release_year: Optional[int]
    channels: Set[str] = field(default_factory=set)
    p06_sim: float = 0.0
    p05_sim: float = 0.0
    cowatch_score: float = 0.0
    cowatch_lift: float = 1.0
    svd_score: float = 3.5
    bayesian_rating: float = 3.53


class Stage1CandidateRetriever:
    """Retrieves candidates across P06, P05, P08, and P07/Metadata channels."""

    def __init__(self, catalog: UnifiedMovieCatalog):
        self.catalog = catalog
        self._build_indexes()

    def _build_indexes(self) -> None:
        """Build inverted indexes once so per-request Stage 1 retrieval avoids full-catalog scans."""
        movies = self.catalog.movies
        sorted_keys = sorted(
            movies,
            key=lambda mk: movies[mk].bayesian_rating,
            reverse=True,
        )

        self._topic_index: Dict[int, List[int]] = defaultdict(list)
        self._franchise_index: Dict[str, List[int]] = defaultdict(list)
        self._collection_index: Dict[str, List[int]] = defaultdict(list)
        self._director_index: Dict[str, List[int]] = defaultdict(list)
        self._genre_sets: Dict[str, Set[int]] = defaultdict(set)

        for mk in sorted_keys:
            m = movies[mk]
            if m.p05_topic_id >= 0:
                self._topic_index[m.p05_topic_id].append(mk)
            if m.franchise_name:
                self._franchise_index[m.franchise_name.lower()].append(mk)
            if m.collection_name:
                self._collection_index[m.collection_name.lower()].append(mk)
            if m.director:
                self._director_index[m.director].append(mk)
            for g in m.genres:
                self._genre_sets[g].add(mk)

        self._cowatch_index: Dict[int, List[Tuple[int, float]]] = defaultdict(list)
        if self.catalog.cowatch_bridge is not None:
            for (s_k, c_k), (score, _lift) in self.catalog.cowatch_bridge.cowatch_pairs.items():
                sc = float(score)
                self._cowatch_index[s_k].append((c_k, sc))
                self._cowatch_index[c_k].append((s_k, sc * 0.9))
            for lst in self._cowatch_index.values():
                lst.sort(key=lambda t: t[1], reverse=True)

    def retrieve(
        self,
        seed_movie_key: Optional[int] = None,
        query_text: Optional[str] = None,
        user_id: Optional[int] = None,
        top_k: int = STAGE1_CANDIDATE_POOL_SIZE,
        genre_filter: Optional[Set[str] | str] = None,
        year_range: Optional[Tuple[int, int]] = None,
        exclude_movie_keys: Optional[Set[int]] = None,
    ) -> List[int]:
        candidates_map: Dict[int, CandidateMovie] = {}
        exclude_set = set(exclude_movie_keys or [])
        if seed_movie_key is not None:
            exclude_set.add(int(seed_movie_key))

        # Normalize genre filter
        norm_genres: Optional[Set[str]] = None
        if genre_filter:
            if isinstance(genre_filter, str):
                norm_genres = {genre_filter.strip().lower()}
            else:
                norm_genres = {g.strip().lower() for g in genre_filter if g.strip()}

        seed_meta = self.catalog.movies.get(int(seed_movie_key)) if seed_movie_key else None

        # Expand per-channel pool when genre or year filters are active so post-filtering retains enough candidates
        pool_mult = 3 if (norm_genres or year_range is not None) else 1
        p06_limit = STAGE1_P06_LIMIT * pool_mult
        p05_limit = STAGE1_P05_LIMIT * pool_mult
        p08_limit = STAGE1_P08_LIMIT * pool_mult
        meta_limit = STAGE1_METADATA_LIMIT * pool_mult

        # -------------------------------------------------------------------
        # Channel 1: P06 Sentence-BERT Plot Retrieval
        # -------------------------------------------------------------------
        p06_keys: List[int] = []
        if query_text and self.catalog.p06_retriever is not None:
            try:
                res = self.catalog.p06_retriever.search_text(query_text, top_k=p06_limit)
                for _, row in res.iterrows():
                    p06_keys.append(int(row["movie_key"]))
            except Exception:
                pass

        if not p06_keys and seed_movie_key is not None and self.catalog.p06_embeddings is not None:
            p06_row = self.catalog.p06_key_to_row.get(int(seed_movie_key))
            if p06_row is not None:
                seed_vec = self.catalog.p06_embeddings[p06_row]
                # Direct dot product against all 10,795 normalized vectors (<0.5 ms)
                scores = np.dot(self.catalog.p06_embeddings, seed_vec)
                k_extract = min(p06_limit + 5, len(scores))
                top_part = np.argpartition(scores, -k_extract)[-k_extract:]
                sorted_idx = top_part[np.argsort(-scores[top_part])]

                for idx in sorted_idx:
                    mk = self.catalog.p06_row_to_key.get(int(idx))
                    if mk is not None and mk not in exclude_set:
                        p06_keys.append(mk)
                        if len(p06_keys) >= p06_limit:
                            break

        for mk in p06_keys:
            meta = self.catalog.movies.get(mk)
            if meta:
                cand = candidates_map.setdefault(
                    mk,
                    CandidateMovie(
                        movie_key=mk,
                        title=meta.title,
                        release_year=meta.release_year,
                        bayesian_rating=meta.bayesian_rating,
                    ),
                )
                cand.channels.add("p06_semantic")

        # -------------------------------------------------------------------
        # Channel 2: P05 Tag Semantics & BERTopic
        # -------------------------------------------------------------------
        p05_keys: List[int] = []
        if seed_movie_key is not None and self.catalog.p05_embeddings is not None:
            p05_row = self.catalog.p05_key_to_row.get(int(seed_movie_key))
            if p05_row is not None:
                seed_vec = self.catalog.p05_embeddings[p05_row]
                scores = np.dot(self.catalog.p05_embeddings, seed_vec)
                k_extract = min(p05_limit + 5, len(scores))
                top_part = np.argpartition(scores, -k_extract)[-k_extract:]
                sorted_idx = top_part[np.argsort(-scores[top_part])]

                for idx in sorted_idx:
                    mk = self.catalog.p05_row_to_key.get(int(idx))
                    if mk is not None and mk not in exclude_set:
                        p05_keys.append(mk)
                        if len(p05_keys) >= p05_limit:
                            break

        # Also add BERTopic siblings
        if seed_meta and seed_meta.p05_topic_id >= 0:
            topic_count = 0
            for mk in self._topic_index.get(seed_meta.p05_topic_id, ()):
                if mk not in exclude_set:
                    p05_keys.append(mk)
                    topic_count += 1
                    if topic_count >= 8:
                        break

        for mk in p05_keys:
            meta = self.catalog.movies.get(mk)
            if meta:
                cand = candidates_map.setdefault(
                    mk,
                    CandidateMovie(
                        movie_key=mk,
                        title=meta.title,
                        release_year=meta.release_year,
                        bayesian_rating=meta.bayesian_rating,
                    ),
                )
                cand.channels.add("p05_tag")

        # -------------------------------------------------------------------
        # Channel 3: P08 Co-Watching & Franchise
        # -------------------------------------------------------------------
        p08_keys: List[int] = []
        if seed_movie_key is not None:
            smk = int(seed_movie_key)
            # 1. Franchise & collection siblings
            if seed_meta and (seed_meta.franchise_name or seed_meta.collection_name):
                seen_p08: Set[int] = set()
                f_name = seed_meta.franchise_name.lower() if seed_meta.franchise_name else ""
                c_name = seed_meta.collection_name.lower() if seed_meta.collection_name else ""
                if f_name:
                    for mk in self._franchise_index.get(f_name, ()):
                        if mk not in exclude_set and mk not in seen_p08:
                            seen_p08.add(mk)
                            p08_keys.append(mk)
                            if len(p08_keys) >= 10:
                                break
                if c_name and len(p08_keys) < 10:
                    for mk in self._collection_index.get(c_name, ()):
                        if mk not in exclude_set and mk not in seen_p08:
                            seen_p08.add(mk)
                            p08_keys.append(mk)
                            if len(p08_keys) >= 10:
                                break

            # 2. Co-watching rules from bridge (sorted by affinity score descending)
            for neighbor_k, _score in self._cowatch_index.get(smk, ()):
                if neighbor_k not in exclude_set:
                    p08_keys.append(neighbor_k)

        for mk in p08_keys[:p08_limit]:
            meta = self.catalog.movies.get(mk)
            if meta:
                cand = candidates_map.setdefault(
                    mk,
                    CandidateMovie(
                        movie_key=mk,
                        title=meta.title,
                        release_year=meta.release_year,
                        bayesian_rating=meta.bayesian_rating,
                    ),
                )
                cand.channels.add("p08_cowatch")

        # -------------------------------------------------------------------
        # Channel 4: P07 SVD / High-Rated Director & Genre Overlap
        # -------------------------------------------------------------------
        meta_keys: List[int] = []
        if seed_meta:
            # 1. Same director (pre-sorted by bayesian rating desc)
            if seed_meta.director:
                dir_added = 0
                for mk in self._director_index.get(seed_meta.director, ()):
                    if mk not in exclude_set:
                        meta_keys.append(mk)
                        dir_added += 1
                        if dir_added >= 8:
                            break

            # 2. High-rated movies sharing >= 2 genres (via C-level set intersections)
            if len(seed_meta.genres) >= 2:
                seed_genres = seed_meta.genres
                g_list = list(seed_genres)
                eligible: Set[int] = set()
                for i in range(len(g_list)):
                    s1 = self._genre_sets.get(g_list[i])
                    if not s1:
                        continue
                    for j in range(i + 1, len(g_list)):
                        s2 = self._genre_sets.get(g_list[j])
                        if s2:
                            eligible |= s1 & s2
                eligible -= exclude_set
                if eligible:
                    movies = self.catalog.movies
                    if len(g_list) == 2:
                        top_genre_matches = heapq.nlargest(
                            meta_limit,
                            eligible,
                            key=lambda mk: movies[mk].bayesian_rating,
                        )
                    else:
                        top_genre_matches = heapq.nlargest(
                            meta_limit,
                            eligible,
                            key=lambda mk: (len(movies[mk].genres & seed_genres), movies[mk].bayesian_rating),
                        )
                    meta_keys.extend(top_genre_matches)

        for mk in meta_keys[:meta_limit]:
            meta = self.catalog.movies.get(mk)
            if meta:
                cand = candidates_map.setdefault(
                    mk,
                    CandidateMovie(
                        movie_key=mk,
                        title=meta.title,
                        release_year=meta.release_year,
                        bayesian_rating=meta.bayesian_rating,
                    ),
                )
                cand.channels.add("metadata")

        # -------------------------------------------------------------------
        # Apply Filters & Select Final Candidate Pool
        # -------------------------------------------------------------------
        filtered_candidates: List[CandidateMovie] = []
        for mk, cand in candidates_map.items():
            meta = self.catalog.movies.get(mk)
            if not meta:
                continue

            # Check year filter
            if year_range is not None:
                if meta.release_year is None:
                    continue
                if not (year_range[0] <= meta.release_year <= year_range[1]):
                    continue

            # Check genre filter
            if norm_genres:
                m_genres = {g.lower() for g in meta.genres}
                if not (m_genres & norm_genres):
                    continue

            filtered_candidates.append(cand)

        # Sort candidates: Multi-channel agreement first, then bayesian rating
        filtered_candidates.sort(
            key=lambda c: (len(c.channels), c.bayesian_rating),
            reverse=True,
        )

        return [c.movie_key for c in filtered_candidates[:top_k]]
