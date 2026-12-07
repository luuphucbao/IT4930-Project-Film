# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/ablations/reducers.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Triển khai các phương pháp giảm chiều embedding (UMAP 5D/2D, t-SNE 2D, PCA 5D) và bước phân cụm HDBSCAN dùng chung cho thí nghiệm A1.
# ==============================================================================
"""A1: đổi reducer, giữ cùng vectors và HDBSCAN parameters."""
import numpy as np
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE

REDUCERS = ("umap_5d", "umap_2d", "tsne_2d", "pca_5d")


# Giảm chiều ma trận embedding bằng phương pháp được chọn (UMAP 5D/2D, t-SNE 2D hoặc PCA 5D) và kiểm tra giá trị hữu hạn.
def reduce_embeddings(embeddings, method, seed, config):
    """fit_transform trên cùng universe; t-SNE không được giả lập transform test."""
    if min(embeddings.shape) < 6:
        raise ValueError("Need at least 6 documents and embedding dimensions")
    if method in ("umap_5d", "umap_2d"):
        from umap import UMAP
        dimensions = 5 if method == "umap_5d" else 2
        reducer = UMAP(n_neighbors=min(config.n_neighbors, len(embeddings)-1),
                       n_components=dimensions, min_dist=0, metric="cosine",
                       random_state=seed, n_jobs=1)
    elif method == "tsne_2d":
        reducer = TSNE(n_components=2, metric="cosine", init="pca", learning_rate="auto",
                       perplexity=min(config.tsne_perplexity, (len(embeddings)-1)/3),
                       max_iter=config.tsne_iterations, random_state=seed, n_jobs=1)
    elif method == "pca_5d":
        # Full SVD là đối chứng deterministic; seed không làm PCA thay đổi.
        reducer = PCA(n_components=5, svd_solver="full")
    else:
        raise ValueError(f"Unknown reducer: {method}")
    reduced = reducer.fit_transform(embeddings)
    if not np.isfinite(reduced).all():
        raise ValueError(f"Nonfinite {method} projection")
    return reducer, reduced


# Phân cụm không gian đã giảm chiều bằng HDBSCAN (metric Euclidean, phương pháp chọn cụm EOM) và trả về mô hình cùng nhãn cụm.
def cluster_projection(reduced, config):
    from hdbscan import HDBSCAN
    clusterer = HDBSCAN(min_cluster_size=config.min_cluster_size,
                        min_samples=config.min_samples, metric="euclidean",
                        cluster_selection_method="eom", core_dist_n_jobs=1)
    return clusterer, clusterer.fit_predict(reduced)
