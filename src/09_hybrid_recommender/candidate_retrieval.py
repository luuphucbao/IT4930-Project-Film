# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/candidate_retrieval.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Cài đặt bộ truy hồi ứng viên Giai đoạn 1 hợp nhất 4 kênh tín hiệu (P06 SBERT, P05 nhãn/BERTopic, P08 đồng thưởng thức/thương hiệu và siêu dữ liệu) kèm lọc theo thể loại và năm phát hành.
# ==============================================================================

"""Stage 1: Multi-Channel Candidate Retrieval Engine.
"""

from __future__ import annotations

import heapq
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


# [P09-STAGE1-RETRIEVAL] Truy hồi ứng viên Giai đoạn 1 hợp nhất 4 kênh (P06 SBERT, P05 Tags/BERTopic, P08 FP-Growth, Metadata)
class Stage1CandidateRetriever:
    """Retrieves candidates across P06, P05, P08, and P07/Metadata channels."""

    # Khởi tạo bộ truy hồi Giai đoạn 1 gắn với danh mục phim hợp nhất UnifiedMovieCatalog.
    def __init__(self, catalog: UnifiedMovieCatalog):
        self.catalog = catalog

    # Truy hồi và gộp danh sách ứng viên từ 4 kênh (P06 SBERT, P05 nhãn/BERTopic, P08 thương hiệu/xem cùng, đạo diễn & thể loại), áp dụng bộ lọc và ưu tiên các phim xuất hiện ở nhiều kênh.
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

        # -------------------------------------------------------------------
        # Channel 1: P06 Sentence-BERT Plot Retrieval
        # -------------------------------------------------------------------
        p06_keys: List[int] = []
        if query_text and self.catalog.p06_retriever is not None:
            try:
                res = self.catalog.p06_retriever.search_text(query_text, top_k=STAGE1_P06_LIMIT)
                for _, row in res.iterrows():
                    p06_keys.append(int(row["movie_key"]))
            except Exception:
                pass

        if not p06_keys and seed_movie_key is not None and self.catalog.p06_embeddings is not None:
            p06_row = self.catalog.p06_key_to_row.get(int(seed_movie_key))
            if p06_row is not None:
                seed_vec = self.catalog.p06_embeddings[p06_row]
                # Direct dot product against all 10,885 normalized vectors (~1 ms)
                scores = np.dot(self.catalog.p06_embeddings, seed_vec)
                k_extract = min(STAGE1_P06_LIMIT + 5, len(scores))
                top_part = np.argpartition(scores, -k_extract)[-k_extract:]
                sorted_idx = top_part[np.argsort(-scores[top_part])]

                for idx in sorted_idx:
                    mk = self.catalog.p06_row_to_key.get(int(idx))
                    if mk is not None and mk not in exclude_set:
                        p06_keys.append(mk)
                        if len(p06_keys) >= STAGE1_P06_LIMIT:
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
                k_extract = min(STAGE1_P05_LIMIT + 5, len(scores))
                top_part = np.argpartition(scores, -k_extract)[-k_extract:]
                sorted_idx = top_part[np.argsort(-scores[top_part])]

                for idx in sorted_idx:
                    mk = self.catalog.p05_row_to_key.get(int(idx))
                    if mk is not None and mk not in exclude_set:
                        p05_keys.append(mk)
                        if len(p05_keys) >= STAGE1_P05_LIMIT:
                            break

        # Also add BERTopic siblings
        if seed_meta and seed_meta.p05_topic_id >= 0:
            topic_count = 0
            for mk, m_meta in self.catalog.movies.items():
                if m_meta.p05_topic_id == seed_meta.p05_topic_id and mk not in exclude_set:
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
            # 1. Franchise siblings
            if seed_meta and (seed_meta.franchise_name or seed_meta.collection_name):
                f_name = seed_meta.franchise_name.lower()
                c_name = seed_meta.collection_name.lower()
                for mk, m_meta in self.catalog.movies.items():
                    if mk not in exclude_set:
                        if (f_name and m_meta.franchise_name and m_meta.franchise_name.lower() == f_name) or (
                            c_name and m_meta.collection_name and m_meta.collection_name.lower() == c_name
                        ):
                            p08_keys.append(mk)
                            if len(p08_keys) >= 10:
                                break

            # 2. Co-watching rules from bridge
            if self.catalog.cowatch_bridge is not None:
                for (s_k, c_k), (score, lift) in self.catalog.cowatch_bridge.cowatch_pairs.items():
                    if s_k == smk and c_k not in exclude_set:
                        p08_keys.append(c_k)
                    elif c_k == smk and s_k not in exclude_set:
                        p08_keys.append(s_k)

        for mk in p08_keys[:STAGE1_P08_LIMIT]:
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
            # 1. Same director
            if seed_meta.director:
                dir_movies = [
                    mk for mk, m in self.catalog.movies.items()
                    if m.director == seed_meta.director and mk not in exclude_set
                ]
                dir_movies.sort(key=lambda k: self.catalog.movies[k].bayesian_rating, reverse=True)
                meta_keys.extend(dir_movies[:8])

            # 2. High-rated movies sharing >= 2 genres
            if seed_meta.genres:
                genre_matches = []
                for mk, m in self.catalog.movies.items():
                    if mk not in exclude_set:
                        overlap = len(m.genres & seed_meta.genres)
                        if overlap >= 2:
                            genre_matches.append((mk, overlap, m.bayesian_rating))
                # Sort by overlap then bayesian rating
                genre_matches.sort(key=lambda t: (t[1], t[2]), reverse=True)
                meta_keys.extend([t[0] for t in genre_matches[:STAGE1_METADATA_LIMIT]])

        for mk in meta_keys[:STAGE1_METADATA_LIMIT]:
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
