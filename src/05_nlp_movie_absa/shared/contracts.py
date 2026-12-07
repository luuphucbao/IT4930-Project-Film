# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/shared/contracts.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Xác thực hợp đồng lược đồ cột bắt buộc của DataFrame đầu vào dùng chung cho các nghiên cứu P05.
# ==============================================================================
"""Shared column-contract validation."""

# Kiểm tra DataFrame có đủ tập cột bắt buộc hay không và ném ValueError liệt kê các cột bị thiếu.
def require_columns(frame: "DataFrame", required: set[str]) -> None:
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")
