# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/ablations/metrics.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Tính các chỉ số đánh giá nội tại cho ablation A1–A3 gồm coherence c_v/c_npmi, silhouette cosine gốc, trustworthiness và độ ổn định ARI giữa các seed.
# ==============================================================================
"""A1–A3: coherence trên hai corpus, geometry gốc, trust và seed stability."""
from itertools import combinations
import hashlib
import numpy as np
import pandas as pd
from sklearn.manifold import trustworthiness
from sklearn.metrics import adjusted_rand_score, silhouette_score


# Tính mã băm SHA-256 trên mảng nhãn cụm nguyên 64-bit để xác minh nhãn cụm cố định giữa các biến thể.
def label_digest(labels):
    return hashlib.sha256(np.asarray(labels, dtype="<i8").tobytes()).hexdigest()


# Tính coherence c_v và c_npmi cùng tỷ lệ bao phủ từ khóa trên tập tài liệu tham chiếu, giữ nguyên None khi thiếu hỗ trợ.
def coherence_scores(topics, references, analyzer, top_words):
    """Giữ nguyên NA và công bố support; không thêm từ giả vào reference texts."""
    from gensim.corpora import Dictionary
    from gensim.models import CoherenceModel
    texts = [analyzer(text) for text in references]
    texts = [text for text in texts if text]
    lists = [words[:top_words] for words in topics.values()]
    total_words = sum(map(len, lists))
    output = {"c_v": None, "c_npmi": None, "word_reference_coverage": None,
              "reference_documents": len(texts), "evaluated_topics_cv": 0,
              "evaluated_topics_npmi": 0, "status": "UNAVAILABLE"}
    if not texts or not total_words:
        return output
    dictionary = Dictionary(texts)
    observed = set(dictionary.token2id)
    output["word_reference_coverage"] = sum(w in observed for row in lists for w in row) / total_words
    supported = [[word for word in row if word in observed] for row in lists]
    eligible = [row for row in supported if len(row) >= 2]
    output["eligible_topics"] = len(eligible)
    for name, window, count_key in (("c_v", 110, "evaluated_topics_cv"),
                                    ("c_npmi", 10, "evaluated_topics_npmi")):
        if eligible:
            model = CoherenceModel(topics=eligible, texts=texts, dictionary=dictionary,
                                   coherence=name, topn=top_words, window_size=window, processes=1)
            values = np.asarray(model.get_coherence_per_topic(), dtype=float)
            finite = values[np.isfinite(values)]
            output[name] = float(finite.mean()) if len(finite) else None
            output[count_key] = len(finite)
    if output["evaluated_topics_cv"] or output["evaluated_topics_npmi"]:
        output["status"] = "OK" if (output["evaluated_topics_cv"] == len(topics)
                                    and output["evaluated_topics_npmi"] == len(topics)
                                    and output["word_reference_coverage"] == 1.) else "PARTIAL"
    return output


# Tính tỷ lệ phủ không nhiễu, điểm silhouette cosine trên không gian embedding gốc và trustworthiness của phép chiếu giảm chiều.
def geometry_scores(embeddings, labels, reduced, config):
    """Silhouette trong original SBERT/cosine; không đo trên UMAP/t-SNE."""
    labels = np.asarray(labels)
    indices = np.sort(np.random.default_rng(config.corpus_seed).choice(
        len(labels), min(config.geometry_sample, len(labels)), replace=False))
    assigned = indices[labels[indices] >= 0]
    groups = len(set(labels[assigned]))
    result = {"coverage": float(np.mean(labels >= 0)),
              "silhouette_original": None, "silhouette_documents": len(assigned),
              "silhouette_status": "UNAVAILABLE: need 2..n-1 assigned clusters",
              "trustworthiness": None, "trustworthiness_status": "NOT_APPLICABLE: no geometric reducer"}
    if 1 < groups < len(assigned):
        result["silhouette_original"] = float(silhouette_score(
            embeddings[assigned], labels[assigned], metric="cosine"))
        result["silhouette_status"] = "OK"
    if reduced is not None:
        neighbors = min(config.trust_neighbors, (len(indices)-1)//2)
        if neighbors >= 1:
            result["trustworthiness"] = float(trustworthiness(
                embeddings[indices], reduced[indices], n_neighbors=neighbors, metric="cosine"))
            result["trustworthiness_status"] = "OK"
        else:
            result["trustworthiness_status"] = "UNAVAILABLE: too few sampled documents"
    return result


# Tổng hợp toàn bộ chỉ số hình học, độ đa dạng từ khóa, mã băm nhãn và coherence trên cả hai kho tham chiếu tag và movie cho một lần chạy.
def evaluate_run(topics, labels, embeddings, reduced, references, analyzer, config):
    metric = geometry_scores(embeddings, labels, reduced, config)
    words = [row for row in topics.values() if row]
    metric.update(n_topics=len(topics), topics_with_keywords=len(words),
                  diversity=len(set(sum(words, []))) / sum(map(len, words)) if words else None,
                  labels_sha256=label_digest(labels))
    for unit, documents in references.items():
        for key, value in coherence_scores(topics, documents, analyzer, config.top_words).items():
            metric[f"{key}_{unit}"] = value
    return metric


# Tính độ ổn định phân cụm ARI (toàn bộ và trên tập giao không nhiễu) giữa từng cặp seed cho mỗi biến thể ablation.
def seed_stability(assignments):
    """ARI đo cùng ordered tag universe, không nhầm với ground-truth accuracy."""
    rows = []
    variants = sorted({(group, variant) for group, variant, _ in assignments})
    for group, variant in variants:
        seeds = sorted(seed for g, v, seed in assignments if (g, v) == (group, variant))
        for a, b in combinations(seeds, 2):
            left, right = assignments[group, variant, a], assignments[group, variant, b]
            if len(left) != len(right):
                raise ValueError("ARI requires the same tag universe and order")
            mask = (left >= 0) & (right >= 0)
            enough = mask.sum() >= 2 and min(len(set(left[mask])), len(set(right[mask]))) >= 2
            rows.append({"group": group, "variant": variant, "seed_a": a, "seed_b": b,
                         "ari_all": float(adjusted_rand_score(left, right)),
                         "ari_common_nonnoise": float(adjusted_rand_score(left[mask], right[mask])) if enough else None,
                         "common_nonnoise_fraction": float(mask.mean()),
                         "status": "OK" if enough else "UNAVAILABLE: insufficient common non-noise clusters"})
    return pd.DataFrame(rows)
