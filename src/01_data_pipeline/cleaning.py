# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/cleaning.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Cung cấp các hàm làm sạch và chuẩn hóa dữ liệu phim tầng Silver như Unicode NFC, tiêu đề, tài chính, thời lượng, giải thưởng và mã IMDb.
# ==============================================================================

"""
Module Data Cleaning & Standardizing cho Movie Intelligence Lakehouse (Bronze -> Silver)
Phu trach boi Module Leader P01 - IT4930
Tuan thu nghiem ngat nguyen tac lam sach tang Silver (khong chong lan sang P02 Data Quality Governance).
"""

import re
import unicodedata
from typing import Any, Optional, Tuple


# [P01-SILVER-CLEANING] Chuẩn hóa Unicode NFC, đảo mạo từ tiêu đề, trung thực tài chính (<= 0 -> NULL) & bóc tách giải thưởng
class MovieDataCleaner:
    """Lop thuc hien cac quy tac lam sach, chuan hoa kieu du lieu va boc tach van ban."""

    NULL_REPRESENTATIONS = {
        "", "nan", "nan.", "null", "none", "n/a", "na", "\\n", "undefined"
    }

    # Chuẩn hóa chuỗi văn bản về dạng Unicode NFC, loại bỏ giá trị rỗng đại diện và rút gọn khoảng trắng.
    @staticmethod
    def normalize_nfc(text: Optional[str]) -> Optional[str]:
        """Chuan hoa chuoi van ban ve bang ma Unicode NFC va xoa khoang trang du thua."""
        if text is None:
            return None
        text_str = str(text).strip()
        if text_str.lower() in MovieDataCleaner.NULL_REPRESENTATIONS:
            return None
        # Chuan hoa Unicode NFC
        normalized = unicodedata.normalize("NFC", text_str)
        # Rut gon cac khoang trang lien tiep
        normalized = re.sub(r"\s+", " ", normalized).strip()
        return normalized if normalized else None

    # Quy đổi các chuỗi biểu diễn giá trị thiếu (null, nan, N/A, chuỗi rỗng) về None.
    @staticmethod
    def clean_null(val: Any) -> Any:
        """Quy doi cac bieu dien gia tri thieu (null, nan, N/A, "") ve None."""
        if val is None:
            return None
        if isinstance(val, str):
            cleaned = val.strip()
            if cleaned.lower() in MovieDataCleaner.NULL_REPRESENTATIONS:
                return None
            return cleaned
        return val

    # Chuẩn hóa tiêu đề phim (bỏ năm phát hành, đảo mạo từ cuối, bỏ dấu câu và chuyển chữ thường) cho đối khớp thực thể.
    @staticmethod
    def normalize_title_for_matching(title: Optional[str]) -> str:
        """
        Chuan hoa tieu de phim phuc vu Entity Resolution & Fuzzy Matching:
        - Xoa phan nam trong ngoac o cuoi: "Toy Story (1995)" -> "Toy Story"
        - Dao nguoc mao tu cuoi ve dau: "Godfather, The" -> "The Godfather"
        - Bo cac ky tu dau cau khong can thiet, chuyen ve chu thuong.
        """
        if not title:
            return ""
        t = str(title).strip()
        # 1. Bo nam trong ngoac don cuoi chuoi: "Avatar (2009)" -> "Avatar"
        t = re.sub(r"\s*\(\d{4}\)$", "", t).strip()

        # 2. Dao vi tri mao tu tieng Anh: "Shining, The" -> "The Shining", "Matrix, The" -> "The Matrix"
        t = re.sub(r"^(.*?),\s*(The|A|An)$", r"\2 \1", t, flags=re.IGNORECASE).strip()

        # 3. Chuan hoa Unicode NFC va chu thuong
        t = unicodedata.normalize("NFC", t).lower()

        # 4. Loai bo ky tu dac biet ngoai chu cai va chu so de matching on dinh
        t = re.sub(r"[^\w\s]", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        return t

    # Làm sạch giá trị tiền tệ sang số thực dương và chuyển các giá trị <= 0 hoặc không hợp lệ về None.
    @staticmethod
    def clean_financial(val: Any) -> Optional[float]:
        """
        Lam sach gia tri tien te (budget, revenue, box_office):
        - Xoa ky hieu $, dau phay phan cach hang nghin.
        - Quy ve float.
        - Neu gia tri <= 0 hoac khuyet thieu, tra ve None (tuan thu Section 5.2 cua de xuat Silver).
        """
        if val is None:
            return None
        if isinstance(val, (int, float)):
            f_val = float(val)
            return f_val if f_val > 0 else None
        
        s = str(val).strip()
        if s.lower() in MovieDataCleaner.NULL_REPRESENTATIONS:
            return None
        # Loai bo $, dau phay va khoang trang
        s_clean = re.sub(r"[$,\s]", "", s)
        try:
            f_val = float(s_clean)
            return f_val if f_val > 0 else None
        except ValueError:
            return None

    # Trích xuất thời lượng phim dạng số nguyên dương (phút) từ chuỗi hoặc số đầu vào.
    @staticmethod
    def clean_runtime(val: Any) -> Optional[int]:
        """
        Lam sach thoi luong phim (phut):
        - Xu ly "142 min", "146.0,", 142 -> 142
        """
        if val is None:
            return None
        if isinstance(val, (int, float)):
            i_val = int(val)
            return i_val if i_val > 0 else None
        
        s = str(val).strip()
        if s.lower() in MovieDataCleaner.NULL_REPRESENTATIONS:
            return None
        
        match = re.search(r"(\d+)", s)
        if match:
            minutes = int(match.group(1))
            return minutes if minutes > 0 else None
        return None

    # Phân tích chuỗi giải thưởng OMDb bằng biểu thức chính quy để tách tổng số giải thắng và đề cử.
    @staticmethod
    def parse_awards(awards_str: Optional[str]) -> Tuple[int, int]:
        """
        Trich xuat so luong giai thuong (wins) va de cu (nominations) tu chuoi van ban OMDb.
        Vi du:
        - "Won 3 Oscars. Another 45 wins & 89 nominations." -> (48, 89)
        - "1 nomination total" -> (0, 1)
        - "Nominated for 2 Oscars." -> (0, 2)
        - "N/A" -> (0, 0)
        """
        if not awards_str:
            return 0, 0
        s = str(awards_str).strip()
        if s.lower() in MovieDataCleaner.NULL_REPRESENTATIONS:
            return 0, 0

        wins = 0
        nominations = 0

        # 1. Oscars won
        oscar_win_match = re.search(r"Won\s+(\d+)\s+Oscar", s, re.IGNORECASE)
        if oscar_win_match:
            wins += int(oscar_win_match.group(1))

        # 2. General wins: "Another 45 wins", "10 wins"
        gen_wins_match = re.search(r"(\d+)\s+win", s, re.IGNORECASE)
        if gen_wins_match:
            wins += int(gen_wins_match.group(1))

        # 3. Oscar nominations: "Nominated for 2 Oscars"
        oscar_nom_match = re.search(r"Nominated\s+for\s+(\d+)\s+Oscar", s, re.IGNORECASE)
        if oscar_nom_match:
            nominations += int(oscar_nom_match.group(1))

        # 4. General nominations: "89 nominations", "1 nomination"
        gen_nom_match = re.search(r"(\d+)\s+nomination", s, re.IGNORECASE)
        if gen_nom_match:
            nominations += int(gen_nom_match.group(1))

        return wins, nominations

    # Định dạng mã định danh IMDb về chuẩn quốc tế dạng ttXXXXXXX với ít nhất 7 chữ số.
    @staticmethod
    def format_imdb_id(val: Any) -> Optional[str]:
        """
        Chuan hoa ma IMDb sang dinh dang chuan quoc te 'ttXXXXXXX' (it nhat 7 chu so):
        - 114709 -> 'tt0114709'
        - 'tt0114709' -> 'tt0114709'
        - '114709' -> 'tt0114709'
        """
        if val is None:
            return None
        s = str(val).strip()
        if s.lower() in MovieDataCleaner.NULL_REPRESENTATIONS:
            return None
        if s.startswith("tt"):
            return s
        # Neu la chuoi so
        if s.isdigit():
            num = int(s)
            return f"tt{num:07d}"
        return s
