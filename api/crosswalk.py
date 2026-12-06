"""Entity Crosswalk and Vietnamese-English genre normalization between MyCine and Lakehouse."""

from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple


# One Vietnamese genre/slug may map to multiple English labels used across TMDB & IMDb in Lakehouse
GENRE_VI_TO_EN: Dict[str, Tuple[str, ...]] = {
    # 16 genres in frontend taxonomy + 26 genres from phimapi.com/the-loai + Lakehouse VI aliases
    "hành động": ("Action",),
    "hanh-dong": ("Action",),
    "võ thuật": ("Action",),
    "vo-thuat": ("Action",),
    "tình cảm": ("Romance",),
    "tinh-cam": ("Romance",),
    "hài hước": ("Comedy",),
    "hai-huoc": ("Comedy",),
    "phim hài": ("Comedy",),
    "phim-hai": ("Comedy",),
    "cổ trang": ("History", "Fantasy"),
    "co-trang": ("History", "Fantasy"),
    "lịch sử": ("History", "Biography"),
    "lich-su": ("History", "Biography"),
    "tiểu sử": ("Biography",),
    "tieu-su": ("Biography",),
    "tâm lý": ("Drama",),
    "tam-ly": ("Drama",),
    "chính kịch": ("Drama",),
    "chinh-kich": ("Drama",),
    "học đường": ("Drama", "Romance", "Comedy"),
    "hoc-duong": ("Drama", "Romance", "Comedy"),
    "kinh dị": ("Horror",),
    "kinh-di": ("Horror",),
    "hình sự": ("Crime",),
    "hinh-su": ("Crime",),
    "khoa học viễn tưởng": ("Science Fiction", "Sci-Fi"),
    "khoa-hoc-vien-tuong": ("Science Fiction", "Sci-Fi"),
    "viễn tưởng": ("Science Fiction", "Sci-Fi"),
    "vien-tuong": ("Science Fiction", "Sci-Fi"),
    "khoa học": ("Science Fiction", "Sci-Fi"),
    "khoa-hoc": ("Science Fiction", "Sci-Fi"),
    "phiêu lưu": ("Adventure",),
    "phieu-luu": ("Adventure",),
    "hoạt hình": ("Animation",),
    "hoat-hinh": ("Animation",),
    "gây cấn": ("Thriller",),
    "gay-can": ("Thriller",),
    "bí ẩn": ("Mystery",),
    "bi-an": ("Mystery",),
    "gia đình": ("Family",),
    "gia-dinh": ("Family",),
    "trẻ em": ("Family", "Animation"),
    "tre-em": ("Family", "Animation"),
    "chiến tranh": ("War",),
    "chien-tranh": ("War",),
    "tài liệu": ("Documentary",),
    "tai-lieu": ("Documentary",),
    "thần thoại": ("Fantasy",),
    "than-thoai": ("Fantasy",),
    "âm nhạc": ("Music", "Musical"),
    "am-nhac": ("Music", "Musical"),
    "nhạc kịch": ("Musical", "Music"),
    "nhac-kich": ("Musical", "Music"),
    "miền tây": ("Western",),
    "mien-tay": ("Western",),
    "viễn tây": ("Western",),
    "vien-tay": ("Western",),
    "thể thao": ("Sport",),
    "the-thao": ("Sport",),
    "phim ngắn": ("Short",),
    "phim-ngan": ("Short",),
    "kinh điển": ("Film-Noir", "Drama"),
    "kinh-dien": ("Film-Noir", "Drama"),
    "phim đen": ("Film-Noir",),
    "phim-den": ("Film-Noir",),
    "phim 18+": ("Adult",),
    "phim-18": ("Adult",),
    "trò chuyện": ("Talk-Show",),
    "tin tức": ("News",),
    "thực tế": ("Reality-TV",),
    "truyền hình thực tế": ("Reality-TV",),
    "trò chơi truyền hình": ("Game-Show",),
    "phim truyền hình": ("TV Movie",),
}

# All 30 English genre labels observed in Lakehouse movie_meta
GENRE_EN_TO_VI: Dict[str, str] = {
    "Action": "Hành Động",
    "Adult": "Phim 18+",
    "Adventure": "Phiêu Lưu",
    "Animation": "Hoạt Hình",
    "Biography": "Tiểu Sử",
    "Comedy": "Hài Hước",
    "Crime": "Hình Sự",
    "Documentary": "Tài Liệu",
    "Drama": "Chính Kịch",
    "Family": "Gia Đình",
    "Fantasy": "Thần Thoại",
    "Film-Noir": "Kinh Điển",
    "Game-Show": "Trò Chơi Truyền Hình",
    "History": "Lịch Sử",
    "Horror": "Kinh Dị",
    "Music": "Âm Nhạc",
    "Musical": "Nhạc Kịch",
    "Mystery": "Bí Ẩn",
    "News": "Tin Tức",
    "Reality-TV": "Truyền Hình Thực Tế",
    "Romance": "Tình Cảm",
    "Sci-Fi": "Viễn Tưởng",
    "Science Fiction": "Viễn Tưởng",
    "Short": "Phim Ngắn",
    "Sport": "Thể Thao",
    "Talk-Show": "Trò Chuyện",
    "Thriller": "Gây Cấn",
    "TV Movie": "Phim Truyền Hình",
    "War": "Chiến Tranh",
    "Western": "Miền Tây",
}


def normalize_text(value: Optional[str]) -> str:
    """Lowercase, strip accents and punctuation for clean matching."""
    if not value:
        return ""
    s = str(value).strip().lower().replace("đ", "d")
    # Remove trailing year in parentheses like "Inception (2010)"
    s = re.sub(r"\(\d{4}\)$", "", s).strip()
    # Strip season suffixes like "Season 2", "Phần 1"
    s = re.sub(r"(?:[-:\s]+)?(?:phần|phan|season|mùa|mua|ss)\s*\d+.*$", "", s).strip()
    nfkd = unicodedata.normalize("NFKD", s)
    ascii_s = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    ascii_s = re.sub(r"[^a-z0-9\s]", " ", ascii_s)
    return re.sub(r"\s+", " ", ascii_s).strip()


def translate_genres_to_en(genres: Iterable[str]) -> List[str]:
    """Translate Vietnamese or slug genres to Lakehouse English genre names."""
    out: List[str] = []
    seen = set()
    for raw in genres:
        if not raw:
            continue
        cleaned = str(raw).strip()
        low = cleaned.lower()
        mapped_tuple = GENRE_VI_TO_EN.get(low)
        if mapped_tuple:
            for en in mapped_tuple:
                if en not in seen:
                    seen.add(en)
                    out.append(en)
        else:
            # Keep if already English (case-insensitive)
            for en in GENRE_EN_TO_VI:
                if en.lower() == low:
                    if en not in seen:
                        seen.add(en)
                        out.append(en)
                    break
    return out


def translate_genres_to_groups(genres: Iterable[str]) -> List[Set[str]]:
    """Map each selected genre into its own lowercase English synonym set for AND-first ranking."""
    groups: List[Set[str]] = []
    seen_sigs: Set[Tuple[str, ...]] = set()
    for raw in genres:
        if not raw:
            continue
        low = str(raw).strip().lower()
        mapped_tuple = GENRE_VI_TO_EN.get(low)
        group_set: Set[str] = set()
        if mapped_tuple:
            group_set = {en.lower() for en in mapped_tuple}
        else:
            for en in GENRE_EN_TO_VI:
                if en.lower() == low:
                    group_set = {en.lower()}
                    break
        if group_set:
            sig = tuple(sorted(group_set))
            if sig not in seen_sigs:
                seen_sigs.add(sig)
                groups.append(group_set)
    return groups


def count_genre_group_matches(movie_genres: Iterable[str], groups: List[Set[str]]) -> int:
    """Count how many requested genre groups a movie satisfies."""
    if not groups:
        return 0
    m_set = {str(g).strip().lower() for g in movie_genres if g}
    if not m_set:
        return 0
    return sum(1 for grp in groups if (m_set & grp))


class EntityCrosswalk:
    """Fast O(1) lookup index mapping frontend movie hints to Lakehouse movie_key."""

    def __init__(self, gateway: Any):
        self.gw = gateway
        self.imdb_to_key: Dict[str, int] = {}
        self.norm_title_year_to_key: Dict[Tuple[str, int], int] = {}
        self.norm_title_to_keys: Dict[str, List[int]] = {}
        self._prefix2_titles: Dict[str, List[str]] = {}
        self._resolve_cache: Dict[Tuple[str, str, str, str, Optional[int]], Tuple[Optional[int], str]] = {}
        self._build_index()

    def _build_index(self) -> None:
        meta_map: Dict[int, Dict[str, Any]] = getattr(self.gw, "movie_meta", {}) or {}
        for mk, meta in meta_map.items():
            imdb_id = str(meta.get("imdb_id") or "").strip().lower()
            if imdb_id and imdb_id not in self.imdb_to_key:
                self.imdb_to_key[imdb_id] = mk

            title = str(meta.get("title") or "").strip()
            norm = normalize_text(title)
            if not norm:
                continue

            rc = int(meta.get("rating_count") or 0)
            year = meta.get("release_year")
            if year is not None:
                try:
                    y_int = int(year)
                    existing = self.norm_title_year_to_key.get((norm, y_int))
                    if existing is None or rc > int(meta_map[existing].get("rating_count") or 0):
                        self.norm_title_year_to_key[(norm, y_int)] = mk
                except (ValueError, TypeError):
                    pass

            self.norm_title_to_keys.setdefault(norm, []).append(mk)

        for norm, keys in self.norm_title_to_keys.items():
            keys.sort(key=lambda k: int(meta_map[k].get("rating_count") or 0), reverse=True)
            if len(norm) >= 2:
                self._prefix2_titles.setdefault(norm[:2], []).append(norm)

    def resolve(
        self,
        *,
        tmdb_id: Optional[str] = None,
        imdb_id: Optional[str] = None,
        original_title: Optional[str] = None,
        title: Optional[str] = None,
        year: Optional[int] = None,
    ) -> Tuple[Optional[int], str]:
        """Resolve frontend movie hints to (movie_key, match_method)."""
        cache_key = (
            str(tmdb_id or "").strip(),
            str(imdb_id or "").strip().lower(),
            str(original_title or "").strip().lower(),
            str(title or "").strip().lower(),
            year,
        )
        cached = self._resolve_cache.get(cache_key)
        if cached is not None:
            return cached

        res = self._resolve_uncached(
            tmdb_id=tmdb_id,
            imdb_id=imdb_id,
            original_title=original_title,
            title=title,
            year=year,
        )
        if len(self._resolve_cache) < 4096:
            self._resolve_cache[cache_key] = res
        return res

    def _resolve_uncached(
        self,
        *,
        tmdb_id: Optional[str] = None,
        imdb_id: Optional[str] = None,
        original_title: Optional[str] = None,
        title: Optional[str] = None,
        year: Optional[int] = None,
    ) -> Tuple[Optional[int], str]:
        meta_map: Dict[int, Dict[str, Any]] = getattr(self.gw, "movie_meta", {}) or {}

        # 1. Exact TMDB ID -> movie_key (require purely numeric ID so IMDb/slug strings never collide)
        if tmdb_id:
            clean_tmdb = str(tmdb_id).strip()
            if clean_tmdb.isdigit():
                tmdb_int = int(clean_tmdb)
                if tmdb_int in meta_map:
                    return tmdb_int, "tmdb_id"

        # 2. Exact IMDb ID
        if imdb_id:
            clean_imdb = str(imdb_id).strip().lower()
            if clean_imdb in self.imdb_to_key:
                return self.imdb_to_key[clean_imdb], "imdb_id"

        # 3. Normalized original_title / title + year (+-1)
        candidates = [original_title, title]
        for raw_t in candidates:
            norm = normalize_text(raw_t)
            if not norm:
                continue
            if year is not None:
                for dy in (0, -1, 1):
                    mk = self.norm_title_year_to_key.get((norm, int(year) + dy))
                    if mk is not None:
                        return mk, "title_year"
                for k in self.norm_title_to_keys.get(norm, ()):
                    ky = meta_map[k].get("release_year")
                    if ky is None or abs(int(ky) - int(year)) <= 2:
                        return k, "title_year"
            elif norm in self.norm_title_to_keys:
                return self.norm_title_to_keys[norm][0], "title_exact"

        # 4. High-confidence fuzzy title match (scoped by prefix2 + length bucket for <2ms lookup)
        for raw_t in candidates:
            norm = normalize_text(raw_t)
            if len(norm) < 4:
                continue
            max_len_diff = max(2, int(len(norm) * 0.25))
            bucket = [
                cand_t
                for cand_t in self._prefix2_titles.get(norm[:2], ())
                if abs(len(cand_t) - len(norm)) <= max_len_diff
            ]
            matches = difflib.get_close_matches(norm, bucket, n=1, cutoff=0.86) if bucket else []
            if matches:
                keys = self.norm_title_to_keys[matches[0]]
                if year is not None:
                    for k in keys:
                        ky = meta_map[k].get("release_year")
                        if ky is None or abs(int(ky) - int(year)) <= 2:
                            return k, "title_fuzzy"
                    continue
                return keys[0], "title_fuzzy"

        return None, "unmatched"
