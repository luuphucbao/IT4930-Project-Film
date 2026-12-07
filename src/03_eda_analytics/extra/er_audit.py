# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/er_audit.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Kiểm toán chất lượng ánh xạ thực thể (Entity Resolution) giữa tên phim
#            Kaggle và tiêu đề TMDB để phát hiện các cặp ghép nối đáng ngờ.
# ==============================================================================
"""
Kiểm tra ánh xạ thực thể Kaggle → TMDB của P01 (movie_key = tmdb_id).

Tài chính của phim archive đến từ dòng Kaggle nên luôn đúng với phim Kaggle; nhưng mọi thứ nối
qua tmdb_id (tiêu đề dim_movie, cờ Oscar, MovieLens ratings, franchise) sẽ sai nếu ánh xạ sai.
Cách phát hiện: so tên Kaggle với tiêu đề của tmdb_id được gán, sau khi bỏ tên phụ trong ngoặc,
mạo từ, dấu tiếng nước ngoài và đổi số La Mã. Nghi ngờ khi:
- độ giống chuỗi < 0.85 (chứa nhau chỉ được tính là giống khi độ dài gần nhau), hoặc
- số phần phim khác nhau (ví dụ Part III ↔ Part 2).
"""
import re
import unicodedata
from difflib import SequenceMatcher

import pandas as pd

from extra_config import SILVER_DIR

SUSPECT_BELOW = 0.85
ROMAN = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8"}


# Chuẩn hóa tiêu đề phim: bỏ dấu, hạ chữ thường, xóa ngoặc phụ đề, bỏ mạo từ và quy đổi số La Mã.
def _clean(text):
    text = str(text).replace("½", " 1/2")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"\(.*?\)", " ", text)
    text = re.sub(r",\s*(the|a|an)\s*$", "", text.strip())
    text = re.sub(r"^(the|a|an)\s+", "", text)
    text = text.replace("&", " and ")
    return re.sub(r"\b(" + "|".join(sorted(ROMAN, key=len, reverse=True)) + r")\b",
                  lambda m: ROMAN[m.group(1)], text)


# Giữ lại duy nhất các ký tự chữ cái tiếng Anh và chữ số trong chuỗi tiêu đề.
def _alnum(text):
    return re.sub(r"[^a-z0-9]", "", text)


# Tính độ tương đồng giữa hai tiêu đề đã chuẩn hóa, xét cả trường hợp tiêu đề kèm phụ đề sau dấu ':' hoặc ' - '.
def _similarity(a, b):
    x, y = _alnum(a), _alnum(b)
    if not x or not y:
        return 0.0
    if x == y:
        return 1.0
    (short, _), (long_, long_raw) = sorted(((x, a), (y, b)), key=lambda t: len(t[0]))
    if short in long_ and len(short) / len(long_) >= 0.6:
        return 1.0
    # tên dài = tên ngắn + phụ đề sau ":" hoặc " - " (ví dụ "Pokémon: The First Movie - Mewtwo Strikes Back")
    if any(_alnum(long_raw[:m.start()]) == short for m in re.finditer(r":| - ", long_raw)):
        return 1.0
    return SequenceMatcher(None, x, y).ratio()


# Phát hiện xung đột chữ số phần phim giữa hai tiêu đề (ví dụ phần 2 ghép nhầm với phần 3).
def _numbers_conflict(a, b):
    na, nb = set(re.findall(r"\d+", a)), set(re.findall(r"\d+", b))
    return bool(na and nb and not (na <= nb or nb <= na))


# So khớp tên phim Kaggle với tiêu đề TMDB của bảng phân tích và gắn cờ các bản ghi nghi ngờ lỗi ánh xạ.
def title_check(fin):
    k = pd.read_parquet(SILVER_DIR / "silver_kaggle_movie.parquet")
    k = k[k["tmdb_id"].notna()].sort_values("gross", ascending=False, na_position="last").drop_duplicates("tmdb_id")
    k["movie_key"] = k["tmdb_id"].astype("int64")
    m = fin[["movie_key", "title", "year", "revenue", "is_oscar_winner"]].merge(
        k[["movie_key", "name"]], on="movie_key", how="left")
    a, b = m["name"].map(_clean), m["title"].map(_clean)
    m["similarity"] = [_similarity(x, y) for x, y in zip(a, b)]
    m["number_conflict"] = [_numbers_conflict(x, y) for x, y in zip(a, b)]
    m["er_suspect"] = (m["similarity"] < SUSPECT_BELOW) | m["number_conflict"]
    return m.rename(columns={"name": "kaggle_name", "title": "tmdb_title"})
