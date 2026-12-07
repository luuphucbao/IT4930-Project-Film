# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/prestige/contracts.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Định nghĩa cấu trúc dữ liệu kết quả AwardsResult gồm bảng đặc trưng uy tín, bảng kiểm toán đối chiếu và chỉ số tổng hợp.
# ==============================================================================
"""Prestige result contracts."""
from dataclasses import dataclass
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from pandas import DataFrame


@dataclass
class AwardsResult:
    # movie_features has one row per movie_key; unmatched/conflicting source
    # records remain in reconciliation_audit rather than silently disappearing.
    movie_features: "DataFrame"
    reconciliation_audit: "DataFrame"
    metrics: dict
