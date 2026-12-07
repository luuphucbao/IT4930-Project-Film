# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/ablations/config.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Định nghĩa lớp cấu hình AblationConfig và kiểm tra hợp lệ các siêu tham số cho chuỗi thí nghiệm A1–A3.
# ==============================================================================
"""Cấu hình ablation; sampling seed tách khỏi các seed huấn luyện."""
from dataclasses import dataclass


@dataclass(frozen=True)
class AblationConfig:
    seeds: tuple = (11, 42, 73)
    corpus_seed: int = 42
    max_movies: int = 1000
    max_tags: int = 2000
    top_words: int = 10
    max_features: int = 15000
    min_cluster_size: int = 20
    min_samples: int = 5
    n_neighbors: int = 15
    tsne_perplexity: float = 30.0
    tsne_iterations: int = 1000
    lda_iterations: int = 15
    reference_documents: int = 1000
    geometry_sample: int = 1000
    trust_neighbors: int = 5
    embedding_batch_size: int = 32
    device: str = "cpu"

    # Kiểm tra tính hợp lệ của tập seed, giới hạn mẫu dữ liệu và các siêu tham số giảm chiều/phân cụm/LDA.
    def validate(self):
        if len(set(self.seeds)) < 2 or len(set(self.seeds)) != len(self.seeds):
            raise ValueError("Need at least two distinct training seeds for stability")
        if min(self.max_movies, self.max_tags) < 0:
            raise ValueError("Corpus limits must be nonnegative; 0 means all")
        if min(self.top_words, self.max_features, self.min_samples,
               self.reference_documents, self.geometry_sample, self.trust_neighbors) < 1:
            raise ValueError("Word, reference, geometry and sample limits must be positive")
        if self.min_cluster_size < 2 or self.n_neighbors < 2 or self.tsne_perplexity <= 0:
            raise ValueError("Invalid clustering/reducer parameters")
        if self.tsne_iterations < 250 or self.lda_iterations < 1:
            raise ValueError("t-SNE needs >=250 iterations; LDA needs >=1")
