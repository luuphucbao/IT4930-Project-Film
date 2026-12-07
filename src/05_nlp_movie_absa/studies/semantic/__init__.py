# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/__init__.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điểm khởi tạo gói nghiên cứu ngữ nghĩa tag (Topic Modeling), nạp lười hàm run_comparison.
# ==============================================================================
"""Semantic study package; import algorithms from their own modules."""
__all__ = ["run_comparison"]


# Nạp lười hàm run_comparison từ module pipeline khi được truy cập từ gói semantic.
def __getattr__(name):
    if name == "run_comparison":
        from .pipeline import run_comparison
        return run_comparison
    raise AttributeError(name)
