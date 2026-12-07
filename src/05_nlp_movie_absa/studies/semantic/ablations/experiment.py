# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/ablations/experiment.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điều phối chạy thí nghiệm ablation A1 (giảm chiều), A2 (trọng số từ khóa) và A3 (so sánh mô hình cùng K) trên không gian tag chung.
# ==============================================================================
"""Điều phối ba nhóm ablation, giữ nguyên universe và lưu provenance từng run."""
from __future__ import annotations
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.decomposition import LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer

from ..corpus import build_corpus
from ....shared.artifacts import write_json
from ....shared.normalization import TOKEN_PATTERN
from .reducers import REDUCERS, reduce_embeddings, cluster_projection
from .representations import WEIGHTINGS, class_counts, keyword_representation
from .metrics import evaluate_run, label_digest, seed_stability


# Lấy mẫu cố định tập phim và tập tag chuẩn hóa duy nhất để tạo không gian dữ liệu chung giữa mọi seed.
def prepare_universe(events, config):
    """Sampling cố định giữa mọi seed; movie corpus chỉ dùng các tag được chọn."""
    movies = build_corpus(events, config.max_movies, config.corpus_seed)
    selected = events[events.movielens_movie_id.isin(movies.document_id)]
    tags = selected[["tag_key", "tag"]].drop_duplicates().sort_values("tag_key")
    if config.max_tags and len(tags) > config.max_tags:
        tags = tags.sample(n=config.max_tags, random_state=config.corpus_seed).sort_values("tag_key")
    if len(tags) < 10:
        raise ValueError("Need at least 10 unique canonical tags")
    selected = selected[selected.tag_key.isin(tags.tag_key)]
    movies = build_corpus(selected, 0, config.corpus_seed)
    return tags.reset_index(drop=True), movies


# Huấn luyện LDA với cùng bộ từ vựng và số chủ đề K trên tài liệu đầu vào, sau đó gán nhãn trên không gian tag chung.
def _lda(documents, tag_documents, vocabulary, k, config, seed):
    """Hai LDA dùng cùng vocabulary và K; chỉ đổi đơn vị training document."""
    vectorizer = CountVectorizer(vocabulary=vocabulary, stop_words="english", token_pattern=TOKEN_PATTERN)
    counts = vectorizer.transform(documents)
    active = np.asarray(counts.getnnz(axis=1)).ravel() > 0
    if not active.any():
        raise ValueError("No nonempty LDA training documents")
    model = LatentDirichletAllocation(n_components=k, learning_method="batch",
                                      max_iter=config.lda_iterations, random_state=seed, n_jobs=1)
    model.fit(counts[active])
    tag_counts = vectorizer.transform(tag_documents)
    labels = model.transform(tag_counts).argmax(axis=1)
    labels[np.asarray(tag_counts.getnnz(axis=1)).ravel() == 0] = -1
    terms = vectorizer.get_feature_names_out()
    topics = {i: terms[row.argsort()[::-1][:config.top_words]].tolist()
              for i, row in enumerate(model.components_)}
    return topics, labels, {"vectorizer": vectorizer, "model": model}


# Chạy đầy đủ ba nhóm thí nghiệm A1–A3 qua các seed, lưu checkpoint từng lần chạy, tổng hợp bảng kết quả và độ ổn định ARI.
def run_experiments(tags, movies, embeddings, output_dir, config):
    """Fit reducers/clusters on the full universe, then evaluate on that universe.

    This is the transductive ablation protocol, distinct from dictionary scope
    and from the train-only topic models in the main comparison.
    """
    config.validate()
    if len(tags) != len(embeddings) or not tags.tag_key.is_unique:
        raise ValueError("Embeddings must align one-to-one with unique ordered tag keys")
    if not np.isfinite(embeddings).all():
        raise ValueError("Nonfinite original embeddings")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    tags.to_parquet(output_dir / "tag_universe.parquet", index=False)
    movies.to_parquet(output_dir / "movie_universe.parquet", index=False)
    np.save(output_dir / "original_embeddings.npy", embeddings)
    documents = tags.tag.tolist()
    analyzer = CountVectorizer(stop_words="english", token_pattern=TOKEN_PATTERN).build_analyzer()
    references = {
        "tag": tags.sample(n=min(len(tags), config.reference_documents), random_state=config.corpus_seed).tag.tolist(),
        "movie": movies.sample(n=min(len(movies), config.reference_documents), random_state=config.corpus_seed).text.tolist(),
    }
    write_json(output_dir / "coherence_references.json", references)
    # Common vocabulary for LDA-tag and LDA-movie; no embedding enters LDA fit.
    vectorizer = CountVectorizer(stop_words="english", token_pattern=TOKEN_PATTERN,
                                 max_features=config.max_features)
    try:
        vectorizer.fit(documents)
        lda_vocabulary = vectorizer.vocabulary_
    except ValueError as exc:
        if "empty vocabulary" not in str(exc):
            raise
        lda_vocabulary = None
    records, assignments = [], {}

    # Đánh giá và lưu nhãn gán cụm, danh sách từ khóa cùng chỉ số metrics.json cho một biến thể trong một seed cụ thể.
    def save_run(group, variant, seed, topics, labels, reduced, fit_seconds,
                 representation_seconds=0., extra=None, reusable_metrics=None):
        path = output_dir / "runs" / group / variant / f"seed_{seed}"
        path.mkdir(parents=True, exist_ok=True)
        start = time.perf_counter()
        metric = (dict(reusable_metrics) if reusable_metrics is not None else
                  evaluate_run(topics, labels, embeddings, reduced, references, analyzer, config))
        row = {"group": group, "variant": variant, "seed": seed, "status": "OK",
               **metric, "fit_seconds": fit_seconds,
               "representation_seconds": representation_seconds,
               "evaluation_seconds": time.perf_counter()-start, **(extra or {})}
        records.append(row)
        assignments[group, variant, seed] = np.asarray(labels).copy()
        tagged = tags[["tag_key"]].copy()
        tagged["topic_id"] = labels
        tagged.to_parquet(path / "labels.parquet", index=False)
        write_json(path / "topics.json", {str(k): words for k, words in topics.items()})
        write_json(path / "metrics.json", row)
        print(f"{group}/{variant} seed={seed}: K={row['n_topics']} "
              f"coverage={row['coverage']:.3f} cv_movie={row['c_v_movie']}", flush=True)
        return metric, path

    for seed in config.seeds:
        baseline = None
        # A1: reducer is the only changed component in this group.
        for reduction in REDUCERS:
            start = time.perf_counter()
            reducer, reduced = reduce_embeddings(embeddings, reduction, seed, config)
            clusterer, labels = cluster_projection(reduced, config)
            fit_seconds = time.perf_counter()-start
            start = time.perf_counter()
            words_vectorizer, counts, topic_ids = class_counts(documents, labels, config.max_features)
            topics, weights, transformer = keyword_representation(
                words_vectorizer, counts, topic_ids, "ctfidf_sqrt", config.top_words)
            representation_seconds = time.perf_counter()-start
            metric, path = save_run("reduction", reduction, seed, topics, labels, reduced,
                                    fit_seconds, representation_seconds)
            np.save(path / "projection.npy", reduced)
            joblib.dump({"reducer": reducer, "clusterer": clusterer,
                         "vectorizer": words_vectorizer, "keyword_transformer": transformer}, path / "model.joblib")
            if reduction == "umap_5d":
                baseline = (labels, reduced, topics, metric, words_vectorizer, counts,
                            topic_ids, fit_seconds, representation_seconds)

        (labels, reduced, topics, metric, words_vectorizer, counts, topic_ids,
         baseline_fit_seconds, baseline_representation_seconds) = baseline
        fixed_hash = label_digest(labels)
        # A2: same labels and raw counts for all five keyword weighting methods.
        for weighting in WEIGHTINGS:
            start = time.perf_counter()
            words, weights, transformer = keyword_representation(
                words_vectorizer, counts, topic_ids, weighting, config.top_words)
            elapsed = time.perf_counter()-start
            _, path = save_run("weighting", weighting, seed, words, labels, reduced, 0., elapsed,
                               extra={"fixed_cluster_labels_sha256": fixed_hash,
                                      "shared_cluster_fit_seconds": baseline_fit_seconds},
                               reusable_metrics=metric if weighting == "ctfidf_sqrt" else None)
            joblib.dump({"vectorizer": words_vectorizer, "transformer": transformer,
                         "weights": weights}, path / "representation.joblib")

        # A3: per-seed LDA K matches the actual non-noise BERTopic-tag K.
        k = len(topic_ids)
        save_run("model", "bertopic_tag", seed, topics, labels, reduced,
                 baseline_fit_seconds, baseline_representation_seconds,
                 extra={"match_k": k, "reused_from": "reduction/umap_5d"}, reusable_metrics=metric)
        for variant, train_documents in (("lda_tag", documents), ("lda_movie", movies.text.tolist())):
            if k == 0 or lda_vocabulary is None:
                records.append({"group": "model", "variant": variant, "seed": seed,
                                "status": "SKIPPED: no BERTopic clusters or no shared vocabulary", "match_k": k})
                continue
            start = time.perf_counter()
            words, predicted, model = _lda(train_documents, documents, lda_vocabulary, k, config, seed)
            _, path = save_run("model", variant, seed, words, predicted, None,
                               time.perf_counter()-start, extra={"match_k": k})
            joblib.dump(model, path / "model.joblib")

    results = pd.DataFrame(records)
    results.to_csv(output_dir / "results.csv", index=False)
    stability = seed_stability(assignments)
    stability.to_csv(output_dir / "stability.csv", index=False)
    measures = ["c_v_movie", "c_v_tag", "c_npmi_movie", "c_npmi_tag", "diversity",
                "coverage", "silhouette_original", "trustworthiness", "fit_seconds",
                "representation_seconds", "evaluation_seconds"]
    summary = results.groupby(["group", "variant"])[measures].agg(["mean", "std", "count"])
    summary.columns = [f"{measure}_{stat}" for measure, stat in summary.columns]
    summary.reset_index().to_csv(output_dir / "summary.csv", index=False)
    return results, stability
