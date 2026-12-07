# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/evaluation.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Tính các chỉ số đánh giá mô hình chủ đề trên tập test tham chiếu chung gồm độ mạch lạc c_v, độ phủ từ khóa, độ đa dạng và tỷ lệ nhiễu.
# ==============================================================================
"""Đánh giá topic trên reference test chung, không giả định có nhãn chủ đề."""
from __future__ import annotations

import numpy as np
import pandas as pd


# Tính điểm mạch lạc c_v cho từng chủ đề chỉ dựa trên các từ khóa có xuất hiện trong kho tham chiếu, kèm tỷ lệ bao phủ và số chủ đề bị loại.
def _reference_coherence(topics, tokens, top_words, window):
    """Ước lượng c_v khi từ khóa có xuất hiện trong reference corpus.

    Từ không xuất hiện không có xác suất đồng xuất hiện để đo. Loại chúng
    khỏi phép đo, nhưng luôn trả coverage và số topic bị loại để diễn giải.
    """
    from gensim.corpora import Dictionary
    from gensim.models import CoherenceModel

    words = [topic[:top_words] for topic in topics.values() if topic]
    dictionary = Dictionary(tokens)
    observed = set(dictionary.token2id)
    coverage = sum(word in observed for row in words for word in row) / sum(map(len, words))
    supported = {
        int(key): [word for word in row[:top_words] if word in observed]
        for key, row in topics.items() if row
    }
    eligible = {key: row for key, row in supported.items() if len(row) >= 2}
    per_topic = {int(key): None for key in topics}

    if eligible:
        coherence = CoherenceModel(
            topics=list(eligible.values()), texts=tokens, dictionary=dictionary,
            coherence="c_v", topn=top_words, window_size=window, processes=1,
        )
        for key, value in zip(eligible, coherence.get_coherence_per_topic()):
            value = float(value)
            per_topic[key] = value if np.isfinite(value) else None

    finite = [value for value in per_topic.values() if value is not None]
    if len(finite) == len(topics):
        status = "OK"
    elif finite:
        status = "PARTIAL: unsupported or nonfinite topics excluded"
    else:
        status = "UNAVAILABLE: insufficient reference support"

    metric = {
        "topic_word_reference_coverage": coverage,
        "coherence_supported_word_counts": {key: len(row) for key, row in supported.items()},
        "coherence_word_policy": "reference-supported topic words only; >=2 words per evaluated topic; report coverage and excluded topics",
        "coherence_cv": float(np.mean(finite)) if finite else None,
        "coherence_evaluated_topics": len(finite),
        "coherence_excluded_topics": len(topics) - len(finite),
        "coherence_status": status,
    }
    return metric, per_topic


# Tổng hợp đầy đủ chỉ số đánh giá mô hình chủ đề (tỷ lệ nhiễu, độ đa dạng từ khóa, phân bố gán cụm và coherence c_v) trên tập test chung.
def topic_metrics(topics, labels, reference_texts, analyzer, top_words=10, window=110):
    """Trả (metrics tổng hợp, c_v từng topic); topic -1 chỉ tính trong noise.

    labels là nhãn của toàn bộ test, còn reference_texts có thể là mẫu nhỏ hơn
    dùng để ước lượng coherence. Hai mô hình phải nhận cùng reference này.
    """
    labels = np.asarray(labels)
    assigned = labels[labels >= 0]
    counts = pd.Series(assigned).value_counts()
    words = [topic[:top_words] for topic in topics.values() if topic]
    tokens = [analyzer(text) for text in reference_texts]
    tokens = [text for text in tokens if text]

    # Noise/độ tập trung đo trên toàn test; diversity đo trên từ khóa topic.
    metric = {
        "n_topics": len(words),
        "test_documents": len(labels),
        "test_noise_fraction": float(np.mean(labels < 0)),
        "test_assigned_topic_count": int(len(counts)),
        "test_largest_topic_share": float(counts.max() / len(labels)) if len(counts) else 0.0,
        "topic_diversity": len(set(sum(words, []))) / sum(map(len, words)) if words else None,
        "coherence_reference_documents": len(tokens),
        "coherence_window": window,
        "topic_word_reference_coverage": None,
        "coherence_evaluated_topics": 0,
        "coherence_excluded_topics": len(words),
        "coherence_protocol": "same held-out film documents for all models; exclude noise topic from word lists",
    }
    if not words or not tokens:
        metric.update(
            coherence_cv=None,
            coherence_status="UNAVAILABLE: no topics or nonempty reference documents",
        )
        return metric, {}

    coherence_metrics, per_topic = _reference_coherence(topics, tokens, top_words, window)
    metric.update(coherence_metrics)
    return metric, per_topic
