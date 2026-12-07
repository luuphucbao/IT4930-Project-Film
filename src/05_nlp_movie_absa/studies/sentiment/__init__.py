# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/sentiment/__init__.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điểm khởi tạo gói nghiên cứu phân tích cảm xúc tag phim, cung cấp cơ chế nạp lười hàm run_study.
# ==============================================================================
"""Sentiment study package; import algorithms from their own modules."""
__all__ = ["run_study"]


# Nạp lười hàm run_study từ module pipeline khi được truy cập từ gói sentiment.
def __getattr__(name):
    if name == "run_study":
        from .pipeline import run_study
        return run_study
    raise AttributeError(name)
