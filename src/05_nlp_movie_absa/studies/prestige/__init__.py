# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/prestige/__init__.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điểm khởi tạo gói nghiên cứu uy tín văn hóa (Prestige/CPI), nạp lười hàm chạy pipeline chính.
# ==============================================================================
"""Prestige study package; import algorithms from their own modules."""
__all__ = ["run"]


# Nạp lười hàm run từ module pipeline khi được truy cập từ gói prestige.
def __getattr__(name):
    if name == "run":
        from .pipeline import run
        return run
    raise AttributeError(name)
