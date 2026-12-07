# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/shared/normalization.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Định nghĩa biểu thức tách từ và các quy tắc chuẩn hóa văn bản mềm/cứng cố định dùng chung toàn phân hệ.
# ==============================================================================
"""Fixed text normalization rules and common count-vectorizer token pattern."""
import unicodedata
import pandas as pd

TOKEN_PATTERN = r"(?u)\b[^\W\d_][^\W\d_]+\b"


# Chuẩn hóa mềm chuỗi bằng NFKC, chuyển chữ thường và thu gọn mọi khoảng trắng liên tiếp thành một dấu cách.
def soft_normalize(value) -> str:
    if value is None or pd.isna(value):
        return ""
    return " ".join(unicodedata.normalize("NFKC", str(value)).casefold().split())


# Chuẩn hóa cứng chuỗi sau chuẩn hóa mềm bằng cách chỉ giữ lại ký tự chữ cái và chữ số Unicode, bỏ dấu câu và khoảng trắng.
def hard_normalize(value) -> str:
    """Unicode letters/digits only; accents are preserved, punctuation/spaces removed."""
    return "".join(character for character in soft_normalize(value) if character.isalnum())
