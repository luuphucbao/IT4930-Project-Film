# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/__init__.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Khởi tạo gói P07 và công bố hai lớp giao diện chính SVDConfig và SVDMovieRecommender.
# ==============================================================================

"""P07: scalable Funk-SVD collaborative filtering for MovieLens ratings."""

from .config import SVDConfig
from .model import SVDMovieRecommender

__all__ = ["SVDConfig", "SVDMovieRecommender"]
