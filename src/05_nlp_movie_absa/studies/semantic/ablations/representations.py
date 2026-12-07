# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/ablations/representations.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Xây dựng ma trận tần suất từ theo cụm và trích xuất từ khóa đại diện bằng 5 phương pháp tính trọng số (TF, TF-IDF, c-TF-IDF, c-TF-IDF sqrt, BM25) cho thí nghiệm A2.
# ==============================================================================
"""A2: năm phương pháp keyword weighting, tuyệt đối không thay nhãn cụm."""
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.preprocessing import normalize
from ....shared.normalization import TOKEN_PATTERN

WEIGHTINGS = ("tf", "cluster_tfidf", "ctfidf", "ctfidf_sqrt", "ctfidf_bm25")


# Tính ma trận tần suất từ mức cụm (class-level BOW) trên các tag không nhiễu với CountVectorizer chung.
def class_counts(documents, labels, max_features):
    """Count trên assigned tags; bỏ noise khỏi fit vocabulary để tránh zero columns."""
    labels = np.asarray(labels)
    topic_ids = sorted(set(labels) - {-1})
    if not topic_ids:
        return None, None, []
    documents = np.asarray(documents, dtype=object)
    vectorizer = CountVectorizer(stop_words="english", token_pattern=TOKEN_PATTERN,
                                 max_features=max_features)
    try:
        counts = vectorizer.fit_transform(documents[labels >= 0])
    except ValueError as exc:
        if "empty vocabulary" in str(exc):
            return None, None, topic_ids
        raise
    assigned_labels = labels[labels >= 0]
    # Hàng = cluster, cột = tag. Đây là phép cộng BOW theo cluster.
    membership = csr_matrix((np.ones(len(assigned_labels)),
                             ([topic_ids.index(label) for label in assigned_labels],
                              np.arange(len(assigned_labels)))),
                            shape=(len(topic_ids), len(assigned_labels)))
    return vectorizer, membership @ counts, topic_ids


# Tính trọng số từ khóa cho các cụm cố định theo phương pháp chọn lọc và trích xuất top_words từ khóa có trọng số cao nhất.
def keyword_representation(vectorizer, counts, topic_ids, method, top_words):
    """Trả từ khóa, weights và transformer; input labels đã được cố định bên ngoài."""
    if method not in WEIGHTINGS:
        raise ValueError(f"Unknown keyword weighting: {method}")
    if vectorizer is None:
        return {int(topic): [] for topic in topic_ids}, None, None
    # Một số transformer chuẩn hóa sparse matrix tại chỗ. Mỗi phương pháp
    # nhận bản sao để không làm thay đổi counts của phương pháp tiếp theo.
    counts = counts.copy()
    if method == "tf":
        transformer = None
        weights = normalize(counts, norm="l1", axis=1)
    elif method == "cluster_tfidf":
        transformer = TfidfTransformer(norm="l1")
        weights = transformer.fit_transform(counts)
    else:
        from bertopic.vectorizers import ClassTfidfTransformer
        transformer = ClassTfidfTransformer(
            reduce_frequent_words=method == "ctfidf_sqrt",
            bm25_weighting=method == "ctfidf_bm25")
        weights = transformer.fit_transform(counts)
    if not np.isfinite(weights.data).all():
        raise ValueError(f"Nonfinite weights for {method}")
    vocabulary = vectorizer.get_feature_names_out()
    topics = {}
    for row, topic in enumerate(topic_ids):
        sparse_row = weights.getrow(row)
        # BM25-inspired IDF có thể âm; xếp hạng các từ thực sự có mặt,
        # không thêm từ vắng mặt chỉ vì zero lớn hơn một trọng số âm.
        ordered = sorted(zip(sparse_row.indices, sparse_row.data),
                         key=lambda pair: (-pair[1], vocabulary[pair[0]]))
        topics[int(topic)] = [str(vocabulary[index]) for index, _ in ordered[:top_words]]
    return topics, weights, transformer
