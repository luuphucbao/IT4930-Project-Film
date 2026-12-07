# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/evaluation.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Đánh giá định lượng chất lượng tìm kiếm ngữ nghĩa của Sentence-BERT
#            so với baseline TF-IDF và Ngẫu nhiên, đồng thời đo độ trễ suy luận.
# ==============================================================================

"""Experimental evaluation and baseline benchmarking for P06 semantic retrieval.

Compares Sentence-BERT dense embeddings with:
1. TF-IDF sparse bag-of-words baseline (scikit-learn)
2. Random candidate selection baseline

Evaluates:
- Genre Agreement@K (fraction of recommendations sharing at least 1 genre)
- Genre Mean Jaccard@K (overlap ratio)
- Intra-List Diversity (ILD@K, average pairwise genre distance)
- Collection/Franchise HitRate@K (recovery of related movies in the same collection)
- Query Latency Breakdown (query encoding, matrix multiplication, Top-K selection)
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from .config import EVAL_METRICS_FILE, ensure_artifact_dir


# Tách chuỗi thể loại phân cách bởi dấu phẩy thành tập hợp tên thể loại viết thường đã chuẩn hóa.
def parse_genres(genres_str: str | None) -> set[str]:
    """Parse comma-separated genres string into a normalized set of strings."""
    if not genres_str or pd.isna(genres_str):
        return set()
    return {g.strip().lower() for g in str(genres_str).split(",") if g.strip()}


# Tính tỷ lệ phim gợi ý có ít nhất một thể loại trùng khớp với phim gốc (Genre Agreement@K).
def genre_agreement(seed_genres_str: str, candidate_genres_list: list[str]) -> float:
    """Fraction of candidate movies sharing at least one genre with the seed movie."""
    seed_set = parse_genres(seed_genres_str)
    if not seed_set or not candidate_genres_list:
        return 0.0
    matches = 0
    for cand in candidate_genres_list:
        cand_set = parse_genres(cand)
        if seed_set & cand_set:
            matches += 1
    return matches / len(candidate_genres_list)


# Tính độ tương đồng Jaccard trung bình về tập thể loại giữa phim gốc và danh sách phim gợi ý.
def genre_jaccard(seed_genres_str: str, candidate_genres_list: list[str]) -> float:
    """Mean Jaccard similarity between seed movie genres and candidate movies genres."""
    seed_set = parse_genres(seed_genres_str)
    if not seed_set or not candidate_genres_list:
        return 0.0
    jaccards = []
    for cand in candidate_genres_list:
        cand_set = parse_genres(cand)
        union = seed_set | cand_set
        if not union:
            jaccards.append(0.0)
        else:
            jaccards.append(len(seed_set & cand_set) / len(union))
    return float(np.mean(jaccards))


# Tính độ đa dạng nội danh sách (ILD@K) dựa trên khoảng cách Jaccard trung bình giữa từng cặp phim gợi ý.
def intra_list_diversity(candidate_genres_list: list[str]) -> float:
    """Mean pairwise Jaccard distance (1 - Jaccard) among Top-K recommendations.

    Higher values indicate greater variety of genres presented to the user.
    """
    if len(candidate_genres_list) < 2:
        return 0.0
    parsed = [parse_genres(g) for g in candidate_genres_list]
    distances = []
    for i in range(len(parsed)):
        for j in range(i + 1, len(parsed)):
            union = parsed[i] | parsed[j]
            if not union:
                distances.append(1.0)
            else:
                inter = len(parsed[i] & parsed[j])
                distances.append(1.0 - (inter / len(union)))
    return float(np.mean(distances)) if distances else 0.0


class TfidfBaselineRetriever:
    """TF-IDF sparse Cosine Similarity baseline for semantic search benchmarking."""

    # Khởi tạo bộ truy xuất baseline TF-IDF (1-2 gram) trên cột văn bản kho phim và ánh xạ khóa phim.
    def __init__(self, corpus: pd.DataFrame, max_features: int = 25000):
        self.corpus = corpus
        self.vectorizer = TfidfVectorizer(
            max_features=max_features,
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True,
        )
        self.matrix = self.vectorizer.fit_transform(corpus["text"].fillna(""))
        self.key_to_pos = {int(k): i for i, k in enumerate(corpus["movie_key"].to_numpy())}

    # Tìm Top-K phim tương tự nhất với một phim gốc dựa trên tích vô hướng cosine của ma trận TF-IDF.
    def search_similar_to_movie(self, movie_key: int, top_k: int = 10) -> pd.DataFrame:
        pos = self.key_to_pos.get(int(movie_key))
        if pos is None:
            raise KeyError(f"movie_key {movie_key} not in corpus")

        vec = self.matrix[pos]
        # Cosine similarity on L2-normalized sparse rows is dot product
        scores = (self.matrix @ vec.T).toarray().ravel()
        scores[pos] = -1.0  # Exclude seed

        top_k = min(top_k, len(self.corpus) - 1)
        top_indices = np.argpartition(-scores, top_k)[:top_k]
        top_indices = top_indices[np.argsort(-scores[top_indices])]

        res = self.corpus.iloc[top_indices].copy()
        res.insert(0, "rank", np.arange(1, len(res) + 1))
        res["score"] = scores[top_indices].round(6)
        return res[["rank", "movie_key", "title", "release_year", "genres", "score", "overview"]]


# [P06-BENCHMARK-EVAL] So sánh SBERT vs. TF-IDF & Random trên Genre Agreement, ILD@10, Collection HitRate@10 & truy vấn paraphrase
def evaluate_retrievers(
    engine: Any,
    sample_size: int = 500,
    seed: int = 42,
    top_k: int = 10,
) -> dict[str, dict[str, float]]:
    """Compare Sentence-BERT, TF-IDF baseline, and Random baseline."""
    rng = np.random.default_rng(seed)
    corpus = engine.index.corpus

    # Filter seeds with non-empty genres
    valid_mask = corpus["genres"].str.len() > 0
    valid_indices = np.flatnonzero(valid_mask)
    if len(valid_indices) > sample_size:
        sample_indices = rng.choice(valid_indices, size=sample_size, replace=False)
    else:
        sample_indices = valid_indices

    tfidf_baseline = TfidfBaselineRetriever(corpus)

    results = {
        "sentence_bert": {"agreement": [], "jaccard": [], "diversity": [], "collection_hits": []},
        "tfidf": {"agreement": [], "jaccard": [], "diversity": [], "collection_hits": []},
        "random": {"agreement": [], "jaccard": [], "diversity": [], "collection_hits": []},
    }

    n_movies = len(corpus)
    all_keys = corpus["movie_key"].to_numpy()
    collection_col = corpus.get("collection_name", pd.Series("", index=corpus.index))
    key_to_collection = {
        int(k): str(c).strip()
        for k, c in zip(all_keys, collection_col)
        if c is not None and not pd.isna(c) and str(c).strip()
    }
    collection_sizes = pd.Series(list(key_to_collection.values()), dtype=object).value_counts().to_dict()

    for idx in sample_indices:
        seed_row = corpus.iloc[idx]
        seed_key = int(seed_row["movie_key"])
        seed_genres = str(seed_row["genres"])
        seed_col = str(seed_row.get("collection_name", "") or "").strip()

        # 1. Sentence-BERT
        sbert_res = engine.search_similar_to_movie(movie_key=seed_key, top_k=top_k)
        sbert_genres = sbert_res["genres"].tolist()
        results["sentence_bert"]["agreement"].append(genre_agreement(seed_genres, sbert_genres))
        results["sentence_bert"]["jaccard"].append(genre_jaccard(seed_genres, sbert_genres))
        results["sentence_bert"]["diversity"].append(intra_list_diversity(sbert_genres))

        # 2. TF-IDF
        tfidf_res = tfidf_baseline.search_similar_to_movie(movie_key=seed_key, top_k=top_k)
        tfidf_genres = tfidf_res["genres"].tolist()
        results["tfidf"]["agreement"].append(genre_agreement(seed_genres, tfidf_genres))
        results["tfidf"]["jaccard"].append(genre_jaccard(seed_genres, tfidf_genres))
        results["tfidf"]["diversity"].append(intra_list_diversity(tfidf_genres))

        # 3. Random Baseline
        rand_eligible = np.flatnonzero(all_keys != seed_key)
        rand_idx = rng.choice(rand_eligible, size=top_k, replace=False)
        rand_genres = corpus.iloc[rand_idx]["genres"].tolist()
        results["random"]["agreement"].append(genre_agreement(seed_genres, rand_genres))
        results["random"]["jaccard"].append(genre_jaccard(seed_genres, rand_genres))
        results["random"]["diversity"].append(intra_list_diversity(rand_genres))

        # Collection Hit Rate (if seed belongs to a known collection). Search results
        # carry only the 7 handoff columns, so collections are looked up by movie_key.
        # Only seeds whose collection has another film in the corpus can score a hit.
        if seed_col and collection_sizes.get(seed_col, 0) >= 2:
            for name, keys in (
                ("sentence_bert", sbert_res["movie_key"]),
                ("tfidf", tfidf_res["movie_key"]),
                ("random", all_keys[rand_idx]),
            ):
                hit = any(key_to_collection.get(int(k), "") == seed_col for k in keys)
                results[name]["collection_hits"].append(1.0 if hit else 0.0)

    summary = {}
    for model_name, metrics in results.items():
        summary[model_name] = {
            f"agreement@{top_k}": round(float(np.mean(metrics["agreement"])), 4),
            f"jaccard@{top_k}": round(float(np.mean(metrics["jaccard"])), 4),
            f"diversity_ild@{top_k}": round(float(np.mean(metrics["diversity"])), 4),
            f"collection_hitrate@{top_k}": round(
                float(np.mean(metrics["collection_hits"])) if metrics["collection_hits"] else 0.0, 4
            ),
        }
    return summary


# Đo phân rã độ trễ truy vấn trên CPU (mã hóa truy vấn, nhân ma trận cosine, chọn Top-K) và thông lượng QPS.
def benchmark_latency(engine: Any, n_runs: int = 100) -> dict[str, float]:
    """Measure inference latency components on CPU (warm cache)."""
    test_query = "a complex psychological thriller with memory loss and mind games"

    # Warm-up run
    _ = engine.search_text(test_query, top_k=50)

    encode_times = []
    matrix_times = []
    select_times = []
    total_times = []

    for _ in range(n_runs):
        t0 = time.perf_counter()
        query_vec = engine.embedder.encode_query(test_query)
        t1 = time.perf_counter()
        scores = engine.index.embeddings @ query_vec
        t2 = time.perf_counter()
        pool = np.argpartition(-scores, 49)[:50]
        _ = pool[np.argsort(-scores[pool])]
        t3 = time.perf_counter()

        encode_times.append((t1 - t0) * 1000)
        matrix_times.append((t2 - t1) * 1000)
        select_times.append((t3 - t2) * 1000)
        total_times.append((t3 - t0) * 1000)

    return {
        "mean_encode_query_ms": round(float(np.mean(encode_times)), 2),
        "mean_matrix_dot_ms": round(float(np.mean(matrix_times)), 3),
        "mean_topk_select_ms": round(float(np.mean(select_times)), 3),
        "mean_total_latency_ms": round(float(np.mean(total_times)), 2),
        "p95_total_latency_ms": round(float(np.percentile(total_times, 95)), 2),
        "queries_per_second": round(1000.0 / float(np.mean(total_times)), 1),
    }


# Chạy toàn bộ bộ kiểm thử đánh giá (độ trễ, so sánh mô hình, phân phối điểm cosine) và lưu kết quả ra tệp JSON.
def run_full_evaluation(engine: Any, save_path: Path | None = None) -> dict[str, Any]:
    """Execute complete benchmarking suite and persist results to JSON."""
    save_path = save_path or EVAL_METRICS_FILE
    ensure_artifact_dir()

    print("[*] [P06 Evaluation] Benchmarking retrieval latency...", flush=True)
    latency_stats = benchmark_latency(engine, n_runs=100)

    print("[*] [P06 Evaluation] Comparing Sentence-BERT vs TF-IDF vs Random...", flush=True)
    model_comparison = evaluate_retrievers(engine, sample_size=500, seed=42, top_k=10)

    # Compute global cosine score distribution statistics
    sample_pairs = 2000
    rng = np.random.default_rng(42)
    idx_a = rng.integers(0, len(engine), size=sample_pairs)
    idx_b = rng.integers(0, len(engine), size=sample_pairs)
    diff = idx_a != idx_b
    idx_a, idx_b = idx_a[diff], idx_b[diff]
    pair_scores = np.sum(engine.index.embeddings[idx_a] * engine.index.embeddings[idx_b], axis=1)

    score_dist = {
        "global_mean_cosine": round(float(np.mean(pair_scores)), 4),
        "global_std_cosine": round(float(np.std(pair_scores)), 4),
        "global_p50_cosine": round(float(np.percentile(pair_scores, 50)), 4),
        "global_p95_cosine": round(float(np.percentile(pair_scores, 95)), 4),
        "global_p99_cosine": round(float(np.percentile(pair_scores, 99)), 4),
    }

    report = {
        "model_name": engine.index.model_name,
        "corpus_size": len(engine),
        "dimension": engine.index.dimension,
        "latency_benchmark": latency_stats,
        "model_comparison": model_comparison,
        "cosine_score_distribution": score_dist,
        "corpus_summary": engine.index.stats,
    }

    save_path.parent.mkdir(parents=True, exist_ok=True)
    save_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] [P06 Evaluation] Results saved to {save_path.as_posix()}", flush=True)
    return report
