# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/topic_models.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Cài đặt cấu hình và thuật toán huấn luyện các mô hình chủ đề (LDA trên tần suất, NMF trên TF-IDF và BERTopic trên embedding đóng băng).
# ==============================================================================
"""LDA counts, NMF TF-IDF and SBERT/UMAP/HDBSCAN BERTopic on canonical tags."""
from __future__ import annotations
from dataclasses import dataclass
import time
import numpy as np
from sklearn.decomposition import LatentDirichletAllocation, NMF
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer

from ...shared.normalization import TOKEN_PATTERN


@dataclass(frozen=True)
class TopicConfig:
    """n_topics chỉ dùng cho LDA/NMF; BERTopic giữ số cụm HDBSCAN tự tìm."""
    n_topics: int = 25
    min_df: int = 3
    max_features: int = 15000
    top_words: int = 10
    seed: int = 42
    corpus_seed: int = 42
    lda_iterations: int = 15
    nmf_iterations: int = 300
    min_cluster_size: int = 30
    min_samples: int = 5
    n_neighbors: int = 15
    umap_n_components: int = 5
    umap_min_dist: float = 0.0
    cluster_selection_method: str = "eom"
    embedding_batch_size: int = 32
    device: str = "cpu"


@dataclass
class TopicResult:
    """Cùng cấu trúc kết quả cho LDA, NMF và BERTopic để dùng chung evaluator."""
    model: object
    topics: dict
    train_labels: np.ndarray
    test_labels: np.ndarray
    fit_seconds: float
    extra: dict


# Khớp CountVectorizer trên tập văn bản huấn luyện và biến đổi tập kiểm tra bằng đúng bộ từ vựng đó.
def vectorize(train: list[str], test: list[str], config: TopicConfig):
    """Fit CountVectorizer trên train rồi transform test bằng vocabulary đó."""
    if min(config.n_topics, config.min_df, config.top_words, config.lda_iterations, config.nmf_iterations,
           config.min_cluster_size, config.min_samples) < 1:
        raise ValueError("Topic and iteration/count parameters must be positive")
    vectorizer = CountVectorizer(stop_words="english", token_pattern=TOKEN_PATTERN,
                                 min_df=config.min_df, max_features=config.max_features)
    counts = vectorizer.fit_transform(train)
    test_counts = vectorizer.transform(test)
    return vectorizer, counts, test_counts


# Huấn luyện mô hình chủ đề cổ điển (LDA trên ma trận đếm hoặc NMF trên TF-IDF) với số chủ đề K cố định và trả về TopicResult.
def fit_classical(name, vectorizer, train_counts, test_counts, config: TopicConfig) -> TopicResult:
    """LDA học counts; NMF học TF-IDF chỉ fit trên train, cùng vocabulary và K."""
    if name not in {"lda", "nmf"}:
        raise ValueError(f"Unknown classical baseline: {name}")
    active = np.asarray(train_counts.getnnz(axis=1)).ravel() > 0
    k = config.n_topics
    if k < 2 or min(int(active.sum()), train_counts.shape[1]) < k:
        raise ValueError(f"Need at least {k} active documents and terms for the requested topic count")
    # Không âm thầm giảm K: các mô hình cần cùng đúng n_topics.
    start = time.perf_counter()
    train_x, test_x = train_counts, test_counts
    tfidf = None
    if name == "nmf":
        tfidf = TfidfTransformer()
        # IDF không nhìn test; shared raw counts không bị thay đổi.
        train_x = tfidf.fit_transform(train_counts[active])
        test_x = tfidf.transform(test_counts)
        model = NMF(n_components=k, init="nndsvdar", solver="cd",
                    beta_loss="frobenius", max_iter=config.nmf_iterations, random_state=config.seed)
        model.fit(train_x)
        train_x = tfidf.transform(train_counts)
        extra = {"iterations": int(model.n_iter_), "heldout_perplexity": None,
                 "perplexity_note": "Not applicable: NMF is not a probabilistic count model",
                 "iteration_limit_reached": bool(model.n_iter_ >= config.nmf_iterations),
                 "nonzero_components": int(np.count_nonzero(model.components_.sum(axis=1))),
                 "input_representation": "TF-IDF; vocabulary and IDF fitted on training documents only"}
    else:
        model = LatentDirichletAllocation(n_components=k, learning_method="batch",
                                      max_iter=config.lda_iterations, random_state=config.seed,
                                      n_jobs=1, evaluate_every=-1)
        # Documents rỗng không đóng góp bằng chứng về phân bố từ.
        model.fit(train_x[active])
        nonempty = np.asarray(test_counts.getnnz(axis=1)).ravel() > 0
        extra = {"iterations": int(model.n_iter_),
             "heldout_perplexity": float(model.perplexity(test_counts[nonempty])) if nonempty.any() else None,
             "perplexity_note": "LDA held-out count likelihood; compare only under the same vocabulary/corpus"}
    # Suy luận nhãn chủ đề trội nhất cho từng tài liệu và gán -1 cho tài liệu rỗng hoặc không có trọng số dương.
    def predict(matrix, counts):
        weights = model.transform(matrix)
        labels = weights.argmax(axis=1)
        # LDA gives a prior distribution to an empty document; do not report it as evidence.
        labels[(np.asarray(counts.getnnz(axis=1)).ravel() == 0) | (weights.max(axis=1) <= 0)] = -1
        return labels
    # components_[k] chứa trọng số từ của topic k; lấy top_words cao nhất.
    words = vectorizer.get_feature_names_out()
    topics = {i: [str(words[index]) for index in row.argsort()[::-1] if row[index] > 0][:config.top_words]
              for i, row in enumerate(model.components_)}
    return TopicResult({"vectorizer": vectorizer, "model": model, "tfidf": tfidf}, topics,
                       predict(train_x, train_counts), predict(test_x, test_counts),
                       time.perf_counter() - start, extra)


# [P05-BERTOPIC-MODEL] Phân cụm chủ đề BERTopic (UMAP cosine -> HDBSCAN -> c-TF-IDF), giữ cụm nhiễu -1 & suy luận transform độc lập
def fit_bertopic(train, test, vectorizer, train_embeddings, test_embeddings, config: TopicConfig) -> TopicResult:
    """Embedding → UMAP → HDBSCAN → c-TF-IDF; giữ nguyên số cụm tìm được.

    Embeddings được tính sẵn bên ngoài. Test chỉ qua transform, không fit lại
    UMAP/HDBSCAN. Noise giữ -1 và không được tính trong n_topics.
    """
    from bertopic import BERTopic
    from bertopic.vectorizers import ClassTfidfTransformer
    from umap import UMAP
    from hdbscan import HDBSCAN
    if len(train) <= max(5, config.min_cluster_size):
        raise ValueError("Too few training documents for the configured BERTopic cluster size")
    if config.n_neighbors < 2 or not 2 <= config.umap_n_components < len(train) - 1:
        raise ValueError("Need n_neighbors >=2 and 2 <= umap_n_components < train_documents-1")
    if not 0 <= config.umap_min_dist <= 1:
        raise ValueError("umap_min_dist must be in [0, 1]")
    if config.cluster_selection_method not in {"eom", "leaf"}:
        raise ValueError("cluster_selection_method must be eom or leaf")
    start = time.perf_counter()
    model = BERTopic(
        embedding_model=None, top_n_words=config.top_words, nr_topics=None,
        # c-TF-IDF vocabulary is fitted on BERTopic's preprocessed cluster docs.
        # A fixed external vocabulary can contain zero-frequency columns (e.g.
        # sci-fi tokenizes differently), producing infinite c-TF-IDF weights.
        vectorizer_model=CountVectorizer(max_features=config.max_features,
                                         stop_words="english", token_pattern=TOKEN_PATTERN),
        ctfidf_model=ClassTfidfTransformer(reduce_frequent_words=True),
        umap_model=UMAP(n_neighbors=min(config.n_neighbors, len(train)-1), n_components=config.umap_n_components,
                        min_dist=config.umap_min_dist, metric="cosine", random_state=config.seed, n_jobs=1),
        hdbscan_model=HDBSCAN(min_cluster_size=config.min_cluster_size,
                              min_samples=config.min_samples, metric="euclidean",
                              cluster_selection_method=config.cluster_selection_method, prediction_data=True),
        calculate_probabilities=False, verbose=True)
    # Không reduce_topics: n_topics của LDA/NMF không giới hạn BERTopic.
    train_labels, _ = model.fit_transform(train, embeddings=train_embeddings)
    initial_topics = len({label for label in train_labels if label >= 0})
    # approximate_predict cannot assign to a cluster if training found none.
    if any(label >= 0 for label in train_labels):
        test_labels, _ = model.transform(test, embeddings=test_embeddings)
    else:
        test_labels = np.full(len(test), -1)
    topics = {int(topic): [word for word, weight in words if word and weight > 0][:config.top_words]
              for topic, words in model.get_topics().items() if topic >= 0}
    return TopicResult(model, topics, np.asarray(train_labels), np.asarray(test_labels),
                       time.perf_counter()-start,
                       {"nr_topics": model.nr_topics, "requested_topic_count": None,
                        "initial_topic_count": initial_topics, "outliers_reassigned": False,
                        "vocabulary_policy": "BERTopic vocabulary fitted on training cluster documents after its preprocessing",
                        "topic_count_policy": "Natural HDBSCAN non-noise clusters; nr_topics=None; no topic reduction; n_topics applies only to LDA/NMF",
                        "clustering_hyperparameters": {
                            "min_cluster_size": config.min_cluster_size, "min_samples": config.min_samples,
                            "cluster_selection_method": config.cluster_selection_method, "hdbscan_metric": "euclidean",
                            "umap_n_neighbors": min(config.n_neighbors, len(train)-1),
                            "umap_n_components": config.umap_n_components, "umap_min_dist": config.umap_min_dist,
                            "umap_metric": "cosine", "random_state": config.seed}})
