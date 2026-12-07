# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/config.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Định nghĩa lớp cấu hình bất biến SVDConfig chứa toàn bộ siêu tham số huấn luyện, chia tập dữ liệu và giới hạn DuckDB.
# ==============================================================================

"""Configuration for P07 collaborative filtering."""

from dataclasses import asdict, dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class SVDConfig:
    """Hyperparameters for bias-aware Funk-SVD trained with SGD.

    Defaults follow the IT4930 project plan. For quick local smoke tests,
    reduce ``factors`` and ``epochs``; do not report those results as the full
    32M-rating experiment.
    """

    factors: int = 64
    epochs: int = 5
    learning_rate: float = 0.005
    regularization: float = 0.02
    test_percent: int = 10
    split_strategy: str = "temporal_timestamp"
    seed: int = 42
    batch_size: int = 250_000
    top_k: int = 10
    relevant_threshold: float = 4.0
    rank_user_hash_mod: int = 20
    duckdb_memory_limit: str = "2GB"
    duckdb_threads: int = 2

    # Kiểm tra tính hợp lệ của các siêu tham số cấu hình ngay sau khi khởi tạo dataclass.
    def __post_init__(self) -> None:
        if self.factors < 1:
            raise ValueError("factors must be >= 1")
        if self.epochs < 1:
            raise ValueError("epochs must be >= 1")
        if self.learning_rate <= 0:
            raise ValueError("learning_rate must be > 0")
        if self.regularization < 0:
            raise ValueError("regularization must be >= 0")
        if not 1 <= self.test_percent <= 40:
            raise ValueError("test_percent must be between 1 and 40")
        if self.split_strategy not in {"temporal_timestamp", "hash"}:
            raise ValueError("split_strategy must be temporal_timestamp or hash")
        if self.batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if self.top_k < 1:
            raise ValueError("top_k must be >= 1")
        if self.rank_user_hash_mod < 1:
            raise ValueError("rank_user_hash_mod must be >= 1")
        if self.duckdb_threads < 1:
            raise ValueError("duckdb_threads must be >= 1")

    # Chuyển toàn bộ trường cấu hình SVDConfig sang từ điển Python để lưu trữ metadata.
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    # Khởi tạo lại đối tượng SVDConfig từ từ điển đầu vào, chỉ giữ các khóa hợp lệ của dataclass.
    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> "SVDConfig":
        allowed = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in value.items() if k in allowed})
