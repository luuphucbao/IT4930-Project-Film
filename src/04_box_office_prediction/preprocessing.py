"""Tiền xử lý đặc trưng cho mô hình hồi quy P04."""

import re
import unicodedata

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.impute import SimpleImputer
from sklearn.utils.validation import check_is_fitted


STANDARD_GENRES = (
    "Action", "Adventure", "Animation", "Comedy", "Crime", "Documentary",
    "Drama", "Family", "Fantasy", "History", "Horror", "Music", "Mystery",
    "Romance", "Science Fiction", "Thriller", "War", "Western", "TV Movie",
)
MAJOR_STUDIOS = frozenset({
    "warner bros", "warner bros pictures", "universal pictures", "paramount pictures",
    "columbia pictures", "sony pictures", "walt disney pictures", "pixar animation studios",
    "twentieth century fox", "20th century fox", "20th century studios", "metro goldwyn mayer",
})


def normalize_entity(value):
    """Chuẩn hóa dấu câu/khoảng trắng; giữ dấu để tránh nhập nhầm thực thể."""
    return " ".join(re.sub(r"[^\w\s]", " ", unicodedata.normalize("NFKC", str(value)).casefold()).split())


def text_tokens(value):
    if isinstance(value, (list, tuple, set, np.ndarray)):
        return [str(item).strip() for item in value if pd.notna(item) and str(item).strip()]
    if value is None or pd.isna(value):
        return []
    return [part.strip() for part in re.split(r"[,|;]", str(value)) if part.strip()]


def numeric_column(frame, name):
    return pd.to_numeric(frame[name], errors="raise").astype(float) if name in frame else pd.Series(np.nan, index=frame.index)


def cpi_multipliers(years, annual_cpi, base_year=2024):
    """Hệ số CPI snapshot hồi cứu; không nội suy cho năm chưa có CPI."""
    if base_year not in annual_cpi or annual_cpi[base_year] <= 0:
        raise ValueError("Thieu CPI nam goc.")
    series = pd.Series(years, copy=True)
    values = series.map(annual_cpi).astype(float)
    if values.isna().any() or not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError("Thieu CPI cho nam du bao; can cung cap he so CPI ro rang, khong tu ngoai suy.")
    return annual_cpi[base_year] / values


def revenue_to_real(revenue, multipliers):
    values, factors = np.asarray(revenue, dtype=float), np.asarray(multipliers, dtype=float)
    if values.shape != factors.shape or not np.isfinite(values).all() or (values < 0).any() or not np.isfinite(factors).all() or (factors <= 0).any():
        raise ValueError("Doanh thu/he so CPI khong hop le hoac khong khop.")
    return values * factors


def revenue_to_nominal(real_revenue, multipliers):
    factors = np.asarray(multipliers, dtype=float)
    if not np.isfinite(factors).all() or (factors <= 0).any():
        raise ValueError("He so CPI phai duong, huu han.")
    return revenue_to_real(real_revenue, 1.0 / factors)


def enrich_static_features(frame, *, annual_cpi=None, base_year=2024):
    """Đặc trưng Commit 2: không đọc/biến đổi nhãn doanh thu.

    Tháng dùng sin/cos(2*pi*month/12), Hè 5–7. Không trộn quy ước
    month-1/Hè 5–8 của bundle P02 cũ. Giá trị thực sự thiếu giữ NaN.
    """
    result = pd.DataFrame(index=frame.index)
    budget = numeric_column(frame, "budget_usd").combine_first(numeric_column(frame, "budget"))
    if "budget_log1p" in frame:
        budget = budget.combine_first(np.expm1(numeric_column(frame, "budget_log1p")))
    runtime = numeric_column(frame, "runtime_minutes").combine_first(numeric_column(frame, "runtime_min"))
    month = numeric_column(frame, "release_month")
    year = numeric_column(frame, "year")
    if ((month.dropna() % 1 != 0) | ~month.dropna().between(1, 12)).any():
        raise ValueError("release_month phai la so nguyen 1–12.")
    if (budget.dropna() <= 0).any() or (runtime.dropna() <= 0).any():
        raise ValueError("Ngan sach va thoi luong phai duong khi duoc cung cap.")
    result["budget_log1p"] = np.log1p(budget)
    result["runtime_minutes"] = runtime
    result["release_month_sin"] = np.sin(2 * np.pi * month / 12)
    result["release_month_cos"] = np.cos(2 * np.pi * month / 12)
    result["is_summer_release"] = month.isin([5, 6, 7]).astype(float).where(month.notna())
    result["is_holiday_release"] = month.isin([11, 12]).astype(float).where(month.notna())
    result["release_month_market_proxy"] = numeric_column(frame, "release_month_market_proxy").fillna(0.0)
    genres = []
    primary = []
    aliases = {"sci-fi": "Science Fiction", "sci fi": "Science Fiction"}
    canonical = {normalize_entity(item): item for item in STANDARD_GENRES}
    canonical.update({normalize_entity(key): value for key, value in aliases.items()})
    for _, row in frame.iterrows():
        tokens = text_tokens(row.get("genres_gold")) + text_tokens(row.get("genre")) + text_tokens(row.get("primary_genre_tmdb"))
        mapped = {canonical.get(normalize_entity(token), "other:" + normalize_entity(token)) for token in tokens}
        genres.append(mapped if tokens else None)
        raw_primary = text_tokens(row.get("primary_genre_tmdb")) or text_tokens(row.get("genre"))
        primary.append(canonical.get(normalize_entity(raw_primary[0]), "other:" + normalize_entity(raw_primary[0])) if raw_primary else None)
    result["genre_count"] = [len(items) if items else np.nan for items in genres]
    for genre in STANDARD_GENRES:
        suffix = genre.lower().replace(" ", "_")
        result["genre_" + suffix] = [float(genre in items) if items else np.nan for items in genres]
        result["primary_genre_" + suffix] = [float(item == genre) if item else np.nan for item in primary]
    result["genre_other"] = [float(any(item.startswith("other:") for item in items)) if items else np.nan for items in genres]
    result["primary_genre_other"] = [float(item.startswith("other:")) if item else np.nan for item in primary]
    for column in ("cast_count", "director_count", "lead_cast_count"):
        result[column] = numeric_column(frame, column)
    mpaa = frame.get("mpaa", pd.Series(None, index=frame.index, dtype=object)).fillna("").astype(str).str.upper().str.strip()
    result["mpaa_g_pg"] = mpaa.isin(["G", "PG"]).astype(float)
    result["mpaa_pg13"] = mpaa.eq("PG-13").astype(float)
    result["mpaa_r"] = mpaa.eq("R").astype(float)
    result["mpaa_other"] = (~mpaa.isin(["G", "PG", "PG-13", "R"])).astype(float)
    result["mpaa_missing"] = mpaa.eq("").astype(float)
    for column, values in (("country", {"united states", "united states of america", "usa", "us"}),
                           ("original_language", {"en", "english"})):
        series = frame.get(column, pd.Series(None, index=frame.index, dtype=object))
        result["is_us_production" if column == "country" else "is_english_primary"] = series.map(
            lambda value: float(any(normalize_entity(token) in values for token in text_tokens(value))) if text_tokens(value) else np.nan)
    company = frame.get("company", pd.Series(None, index=frame.index, dtype=object))
    result["is_major_studio"] = company.map(lambda value: float(any(normalize_entity(token) in MAJOR_STUDIOS for token in text_tokens(value))) if text_tokens(value) else np.nan)
    factors = numeric_column(frame, "cpi_multiplier")
    if annual_cpi is not None:
        if base_year not in annual_cpi or any(not np.isfinite(value) or value <= 0 for value in annual_cpi.values()):
            raise ValueError("Bang CPI khong hop le hoac thieu nam goc.")
        mapped = year.map({key: annual_cpi[base_year] / value for key, value in annual_cpi.items()})
        factors = factors.combine_first(mapped)
        if (year.notna() & factors.isna()).any():
            raise ValueError("Thieu CPI cho nam du bao; can cung cap cpi_multiplier, khong tu ngoai suy.")
    if (factors.dropna() <= 0).any():
        raise ValueError("He so CPI phai duong.")
    result["budget_real_log1p"] = np.log1p(budget * factors)
    result["cpi_deflator_log"] = np.log(factors)
    result["budget_per_minute"] = budget * factors / runtime.clip(lower=1.0)
    result["release_decade_trend"] = (year - 1920) / 10
    result["competition_density"] = numeric_column(frame, "competition_density")
    if np.isinf(result.to_numpy(dtype=float)).any():
        raise ValueError("Dac trung bo sung co gia tri vo cuc.")
    return result


class PreReleaseFeatureBuilder(TransformerMixin, BaseEstimator):
    """Biến đổi raw attributes và lịch sử; fit chỉ với log doanh thu train.

    Metadata nguồn hiện là snapshot hồi cứu, chưa chứng nhận trước phát hành.
    Không truyền nhãn phân loại vào y của bước này: phải dùng y_reg_log.
    """

    def __init__(self, annual_cpi=None, base_year=2024, smoothing=5.0,
                 entity_aliases=None, ambiguous_names=None, release_calendar=None):
        self.annual_cpi = annual_cpi
        self.base_year = base_year
        self.smoothing = smoothing
        self.entity_aliases = entity_aliases
        self.ambiguous_names = ambiguous_names
        self.release_calendar = release_calendar

    def prepare_records(self, X):
        """Chuẩn hóa tên và lịch từ tham số snapshot lưu cùng bộ biến đổi."""
        if not isinstance(X, pd.DataFrame) or X.empty or not X.index.is_unique or not X.columns.is_unique:
            raise ValueError("Can DataFrame raw khong rong, chi muc/cot duy nhat.")
        raw = X.copy()
        aliases = self.entity_aliases or {}
        ambiguous = self.ambiguous_names or set()
        for role in ("director", "star"):
            column = role + "_entities"
            if column not in raw:
                series = raw.get(role, pd.Series(None, index=raw.index, dtype=object))
                raw[column] = series.map(lambda value: tuple(sorted({aliases.get(normalize_entity(name), "name:" + normalize_entity(name)) for name in text_tokens(value) if normalize_entity(name) not in ambiguous})))
        if "studio_entities" not in raw:
            raw["studio_entities"] = raw.get("company", pd.Series(None, index=raw.index, dtype=object)).map(lambda value: tuple(sorted({"studio:" + normalize_entity(name) for name in text_tokens(value)})))
        if "franchise_entities" not in raw:
            raw["franchise_entities"] = raw.get("franchise_name", pd.Series(None, index=raw.index, dtype=object)).map(lambda value: tuple(sorted({"franchise:" + normalize_entity(name) for name in text_tokens(value)})))
        if "competition_density" not in raw:
            if self.release_calendar is None:
                raw["competition_density"] = np.nan
            else:
                calendar = pd.DataFrame(self.release_calendar)
                counts = calendar.groupby(["year", "release_month"]).movie_key.nunique().to_dict()
                members = set(zip(calendar.movie_key, calendar.year, calendar.release_month))
                raw["competition_density"] = [
                    float(max(counts[(row.year, row.release_month)] - ((getattr(row, "movie_key", None), row.year, row.release_month) in members), 0))
                    if (row.year, row.release_month) in counts else np.nan for row in raw.itertuples()
                ]
        return raw

    def fit(self, X, y):
        from .history_audit import HistoricalEntityEncoder

        raw = self.prepare_records(X)
        self.history_ = HistoricalEntityEncoder(smoothing=self.smoothing).fit(raw, y)
        static = enrich_static_features(raw, annual_cpi=self.annual_cpi, base_year=self.base_year)
        self.feature_names_out_ = np.asarray(list(static.columns) + list(self.history_.get_feature_names_out()), dtype=object)
        self.feature_names_in_ = np.asarray(X.columns, dtype=object)
        return self

    def transform(self, X):
        check_is_fitted(self, "history_")
        raw = self.prepare_records(X)
        result = pd.concat([enrich_static_features(raw, annual_cpi=self.annual_cpi, base_year=self.base_year), self.history_.transform(raw)], axis=1)
        return result.reindex(columns=self.feature_names_out_)

    def get_feature_names_out(self, input_features=None):
        check_is_fitted(self, "feature_names_out_")
        return self.feature_names_out_.copy()


def create_imputer(*, keep_empty=False):
    """Tạo bộ điền trung vị và đánh dấu các giá trị thiếu."""
    return SimpleImputer(
        strategy="median",
        add_indicator=True,
        keep_empty_features=keep_empty,
    )
