# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/preprocessing.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Cung cấp các hàm chuẩn hóa thực thể, quy đổi CPI-U, tạo đặc trưng tĩnh và các lớp
#            biến đổi/bọc mô hình sklearn (PreReleaseFeatureBuilder, CPIAdjustedRegressor,
#            BudgetResidualRegressor, FinancialStackPreprocessor, TemporalPriorPreprocessor).
# ==============================================================================

"""Tiền xử lý đặc trưng cho mô hình hồi quy P04."""

import re
import unicodedata

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin, RegressorMixin, clone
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


# Chuẩn hóa chuỗi thực thể theo Unicode NFKC, chữ thường và bỏ dấu câu nhưng vẫn giữ dấu tiếng
# Việt/diacritics để tránh gộp nhầm tên.
def normalize_entity(value):
    """Chuẩn hóa dấu câu/khoảng trắng; giữ dấu để tránh nhập nhầm thực thể."""
    return " ".join(re.sub(r"[^\w\s]", " ", unicodedata.normalize("NFKC", str(value)).casefold()).split())


# Tách giá trị chuỗi hoặc tập hợp thành danh sách token đã cắt khoảng trắng, bỏ qua phần tử rỗng
# hoặc NaN.
def text_tokens(value):
    if isinstance(value, (list, tuple, set, np.ndarray)):
        return [str(item).strip() for item in value if pd.notna(item) and str(item).strip()]
    if value is None or pd.isna(value):
        return []
    return [part.strip() for part in re.split(r"[,|;]", str(value)) if part.strip()]


# Chuyển cột chỉ định sang kiểu float hoặc trả về Series NaN cùng chỉ mục nếu cột không tồn tại.
def numeric_column(frame, name):
    return pd.to_numeric(frame[name], errors="raise").astype(float) if name in frame else pd.Series(np.nan, index=frame.index)


# Tính hệ số quy đổi lạm phát CPI về năm gốc theo năm phát hành, báo lỗi nếu thiếu CPI thay vì tự
# ngoại suy.
def cpi_multipliers(years, annual_cpi, base_year=2024):
    """Hệ số CPI snapshot hồi cứu; không nội suy cho năm chưa có CPI."""
    if base_year not in annual_cpi or annual_cpi[base_year] <= 0:
        raise ValueError("Thieu CPI nam goc.")
    series = pd.Series(years, copy=True)
    values = series.map(annual_cpi).astype(float)
    if values.isna().any() or not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError("Thieu CPI cho nam du bao; can cung cap he so CPI ro rang, khong tu ngoai suy.")
    return annual_cpi[base_year] / values


# Quy đổi doanh thu danh nghĩa sang giá trị thực tế bằng cách nhân với hệ số CPI.
def revenue_to_real(revenue, multipliers):
    values, factors = np.asarray(revenue, dtype=float), np.asarray(multipliers, dtype=float)
    if values.shape != factors.shape or not np.isfinite(values).all() or (values < 0).any() or not np.isfinite(factors).all() or (factors <= 0).any():
        raise ValueError("Doanh thu/he so CPI khong hop le hoac khong khop.")
    return values * factors


# Quy đổi ngược doanh thu thực tế về giá trị danh nghĩa bằng cách chia cho hệ số CPI.
def revenue_to_nominal(real_revenue, multipliers):
    factors = np.asarray(multipliers, dtype=float)
    if not np.isfinite(factors).all() or (factors <= 0).any():
        raise ValueError("He so CPI phai duong, huu han.")
    return revenue_to_real(real_revenue, 1.0 / factors)


# Tính tập đặc trưng tĩnh tiền phát hành (ngân sách, thời lượng, tính mùa vụ sin/cos, thể loại,
# MPAA, hãng phim lớn, CPI) mà không đọc nhãn doanh thu.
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
    result["mpaa_other"] = (mpaa.ne("") & ~mpaa.isin(["G", "PG", "PG-13", "R"])).astype(float)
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


# [P04-PRERELEASE-FEAT] Tạo đặc trưng tiền phát hành quy đổi CPI-U không rò rỉ & hỗ trợ hồ sơ đầu vào thưa (sparse)
class PreReleaseFeatureBuilder(TransformerMixin, BaseEstimator):
    """Biến đổi raw attributes và lịch sử; fit chỉ với log doanh thu train.

    Metadata nguồn hiện là snapshot hồi cứu, chưa chứng nhận trước phát hành.
    Không truyền nhãn phân loại vào y của bước này: phải dùng y_reg_log.
    """

    studio_context_encoder = None
    studio_aliases = None

    # Khởi tạo bộ xây dựng đặc trưng tiền phát hành với bảng CPI, tham số làm mượt, bảng ánh xạ thực
    # thể/hãng phim và lịch phát hành.
    def __init__(self, annual_cpi=None, base_year=2024, smoothing=5.0,
                 entity_aliases=None, ambiguous_names=None, release_calendar=None,
                 studio_context_encoder=None, studio_aliases=None):
        self.annual_cpi = annual_cpi
        self.base_year = base_year
        self.smoothing = smoothing
        self.entity_aliases = entity_aliases
        self.ambiguous_names = ambiguous_names
        self.release_calendar = release_calendar
        self.studio_context_encoder = studio_context_encoder
        self.studio_aliases = studio_aliases

    # Xây dựng bảng bản ghi khóa hãng phim đã phân giải phục vụ bộ mã hóa ngữ cảnh hiệu suất hãng
    # phim.
    def studio_records(self, raw, static):
        aliases = self.studio_aliases or {}
        direct = raw.get("studio_context_entities", pd.Series([()] * len(raw), index=raw.index))
        entities = []
        for names, supplied in zip(raw.studio_entities, direct):
            if not isinstance(supplied, (tuple, list, set, np.ndarray)):
                raise ValueError("studio_context_entities phai la danh sach khoa hang phim.")
            if any(not isinstance(key, str) or not key.startswith("studioid:") for key in supplied):
                raise ValueError("Khoa hang phim bo sung can co tien to studioid:.")
            keys = {aliases.get(name.removeprefix("studio:"), name) for name in names}
            entities.append(tuple(sorted(keys | set(supplied))))
        columns = ["genre_" + name.lower().replace(" ", "_") for name in STANDARD_GENRES]
        names = np.asarray(columns)
        genres = [tuple(names[mask]) for mask in static[columns].fillna(0).to_numpy().astype(bool)]
        budget = numeric_column(raw, "budget_usd").combine_first(numeric_column(raw, "budget"))
        return pd.DataFrame({
            "movie_key": raw.get("movie_key", pd.Series(None, index=raw.index, dtype=object)),
            "year": raw.year, "budget": budget, "budget_real_log1p": static.budget_real_log1p,
            "studio_entities": entities, "genres": genres,
        }, index=raw.index)

    # Chuẩn hóa bảng dữ liệu thô, ánh xạ tên nhân sự/hãng phim/franchise và lịch phát hành theo tham
    # số snapshot đã lưu.
    def prepare_records(self, X):
        """Chuẩn hóa tên và lịch từ tham số snapshot lưu cùng bộ biến đổi."""
        if not isinstance(X, pd.DataFrame) or X.empty or not X.index.is_unique or not X.columns.is_unique:
            raise ValueError("Can DataFrame raw khong rong, chi muc/cot duy nhat.")
        raw = X.copy()
        if "release_month" not in raw:
            raw["release_month"] = np.nan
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

    # Huấn luyện bộ mã hóa lịch sử thực thể và bộ mã hóa ngữ cảnh hãng phim (nếu có) trên tập train
    # rồi chốt danh sách tên đặc trưng đầu ra.
    def fit(self, X, y):
        from .history_audit import HistoricalEntityEncoder

        raw = self.prepare_records(X)
        self.history_ = HistoricalEntityEncoder(smoothing=self.smoothing).fit(raw, y)
        static = enrich_static_features(raw, annual_cpi=self.annual_cpi, base_year=self.base_year)
        self.feature_names_out_ = np.asarray(list(static.columns) + list(self.history_.get_feature_names_out()), dtype=object)
        if self.studio_context_encoder is not None:
            self.studio_context_encoder_ = clone(self.studio_context_encoder).fit(self.studio_records(raw, static), y)
            self.feature_names_out_ = np.r_[self.feature_names_out_, self.studio_context_encoder_.get_feature_names_out()]
        self.feature_names_in_ = np.asarray(X.columns, dtype=object)
        return self

    # Sinh ma trận đặc trưng hoàn chỉnh gồm đặc trưng tĩnh, đặc trưng lịch sử thực thể và ngữ cảnh
    # hãng phim cho tập dữ liệu đầu vào.
    def transform(self, X):
        check_is_fitted(self, "history_")
        raw = self.prepare_records(X)
        history = self.history_.transform(raw)
        if "franchise_known" in raw:
            unknown = numeric_column(raw, "franchise_known").ne(1)
            columns = [name for name in history if name.startswith("franchise_prior_") or name == "is_franchise_film"]
            history.loc[unknown, columns] = np.nan
        static = enrich_static_features(raw, annual_cpi=self.annual_cpi, base_year=self.base_year)
        result = pd.concat([static, history], axis=1)
        if self.studio_context_encoder is not None:
            extra = self.studio_context_encoder_.transform(self.studio_records(raw, static))
            result = pd.concat([result, extra], axis=1)
        return result.reindex(columns=self.feature_names_out_)

    # Trả về bản sao mảng tên các cột đặc trưng đầu ra sau khi đã fit.
    def get_feature_names_out(self, input_features=None):
        check_is_fitted(self, "feature_names_out_")
        return self.feature_names_out_.copy()


# Tạo SimpleImputer điền giá trị thiếu theo trung vị, mặc định tắt cột chỉ báo thiếu để tránh thiên
# lệch theo lược đồ nguồn.
def create_imputer(*, keep_empty=False, add_indicator=False):
    """Tạo bộ điền trung vị; mặc định tắt cờ missingindicator_* để tránh source-schema bias."""
    return SimpleImputer(
        strategy="median",
        add_indicator=add_indicator,
        keep_empty_features=keep_empty,
    )


class CPIAdjustedRegressor(RegressorMixin, BaseEstimator):
    """Fit log doanh thu USD thực, predict log USD danh nghĩa cùng schema.

    Hệ số đến từ metadata CPI đã chuẩn bị; không fit từ doanh thu validation.
    TreeSHAP phải dùng estimator_ và nêu rõ đang giải thích USD thực.
    """

    # Khởi tạo bộ bọc hồi quy học trên doanh thu quy đổi CPI thực tế từ estimator gốc.
    def __init__(self, estimator):
        self.estimator = estimator

    # Trích xuất và kiểm tra tính dương, hữu hạn của hệ số CPI từ cột cpi_deflator_log.
    @staticmethod
    def _factors(X):
        if not isinstance(X, pd.DataFrame) or "cpi_deflator_log" not in X:
            raise ValueError("CPI regressor can DataFrame co cpi_deflator_log.")
        factors = np.exp(X["cpi_deflator_log"].to_numpy(dtype=float))
        if not np.isfinite(factors).all() or (factors <= 0).any():
            raise ValueError("CPI factor khong hop le.")
        return factors

    # Chuyển mục tiêu doanh thu sang thang thực tế theo CPI rồi huấn luyện bản sao estimator gốc.
    def fit(self, X, y, sample_weight=None):
        factors = self._factors(X)
        target = np.log1p(revenue_to_real(np.expm1(np.asarray(y)), factors))
        options = {} if sample_weight is None else {"sample_weight": sample_weight}
        self.estimator_ = clone(self.estimator).fit(X, target, **options)
        self.n_features_in_ = X.shape[1]
        return self

    # Dự đoán trên thang thực tế bằng estimator đã fit rồi quy đổi ngược về log1p doanh thu danh
    # nghĩa.
    def predict(self, X):
        check_is_fitted(self, "estimator_")
        predicted = np.maximum(self.estimator_.predict(X), 0)
        return np.log1p(revenue_to_nominal(np.expm1(predicted), self._factors(X)))


class BudgetResidualRegressor(RegressorMixin, BaseEstimator):
    """Cây học phần dư log doanh thu sau khi trừ xu thế log ngân sách.

    Thành phần ngân sách có hệ số cố định được chọn trong train OOF;
    TreeSHAP giải thích phần dư của cây, không bao gồm thành phần này.
    Không dùng doanh thu khi transform/suy luận.
    """

    # Khởi tạo bộ bọc hồi quy dự đoán phần dư log doanh thu sau khi trừ xu thế ngân sách.
    def __init__(self, estimator, budget_slope=1.0):
        self.estimator = estimator
        self.budget_slope = budget_slope

    # Huấn luyện estimator gốc trên mục tiêu phần dư y - budget_slope * budget_log1p.
    def fit(self, X, y, sample_weight=None):
        if not np.isfinite(self.budget_slope) or self.budget_slope < 0:
            raise ValueError("He so ngan sach phai huu han, khong am.")
        target = np.asarray(y) - self.budget_slope * X["budget_log1p"].to_numpy()
        options = {} if sample_weight is None else {"sample_weight": sample_weight}
        self.estimator_ = clone(self.estimator).fit(X, target, **options)
        self.n_features_in_ = X.shape[1]
        return self

    # Dự đoán phần dư rồi cộng lại thành phần xu thế ngân sách và cắt dưới tại 0.
    def predict(self, X):
        check_is_fitted(self, "estimator_")
        return np.maximum(self.estimator_.predict(X) + self.budget_slope * X["budget_log1p"].to_numpy(), 0)


class FinancialStackPreprocessor(TransformerMixin, BaseEstimator):
    """Ghép score của hai model đã fit cho suy luận tầng thứ hai.

    Tầng hai phải fit trên ma trận OOF sinh bởi các model prefix thời gian;
    không dùng transform(X_train) của capsule này để huấn luyện tầng hai.
    """

    EXTRA = ("financial_classifier_logit", "financial_revenue_log_ratio")

    # Khởi tạo bộ tiền xử lý tầng hai kết hợp đặc trưng số với dự báo tài chính/logit từ các mô hình
    # tầng một.
    def __init__(self, preprocessor, revenue_model, classifier, numeric_features,
                 teacher_model=None, teacher_preprocessor=None):
        self.preprocessor = preprocessor
        self.revenue_model = revenue_model
        self.classifier = classifier
        self.numeric_features = numeric_features
        self.teacher_model = teacher_model
        self.teacher_preprocessor = teacher_preprocessor

    # Kiểm tra danh sách đặc trưng số và mô hình teacher rồi xác định tên cột đầu ra cho tầng stack.
    def fit(self, X, y=None):
        known = set(self.preprocessor.get_feature_names_out())
        if not set(self.numeric_features).issubset(known):
            raise ValueError("Stack features khong thuoc bo xu ly base.")
        teacher = getattr(self, "teacher_model", None)
        if (teacher is None) != (getattr(self, "teacher_preprocessor", None) is None):
            raise ValueError("Teacher can ca model va preprocessor da fit.")
        extra = ["financial_logistic_logit"] if teacher is not None else []
        self.feature_names_out_ = np.asarray(list(self.numeric_features) + list(self.EXTRA) + extra, dtype=object)
        return self

    # Biến đổi đặc trưng qua preprocessor nền và ghép thêm logit phân loại cùng dự báo doanh thu từ
    # mô hình tầng một.
    def transform(self, X):
        check_is_fitted(self, "feature_names_out_")
        matrix = pd.DataFrame(self.preprocessor.transform(X), index=X.index,
                              columns=self.preprocessor.get_feature_names_out())
        result = matrix.loc[:, list(self.numeric_features)].copy()
        probability = np.clip(self.classifier.predict_proba(matrix)[:, 1], 1e-6, 1-1e-6)
        result[self.EXTRA[0]] = np.log(probability / (1-probability))
        result[self.EXTRA[1]] = self.revenue_model.predict(matrix) - matrix.budget_log1p.to_numpy()
        if getattr(self, "teacher_model", None) is not None:
            teacher_X = pd.DataFrame(self.teacher_preprocessor.transform(X), index=X.index,
                                     columns=self.teacher_preprocessor.get_feature_names_out())
            p = np.clip(self.teacher_model.predict_proba(teacher_X)[:, 1], 1e-6, 1-1e-6)
            result["financial_logistic_logit"] = np.log(p / (1-p))
        return result

    # Trả về mảng tên các cột đặc trưng đầu ra của FinancialStackPreprocessor.
    def get_feature_names_out(self, input_features=None):
        check_is_fitted(self, "feature_names_out_")
        return self.feature_names_out_.copy()


class TemporalPriorPreprocessor(TransformerMixin, BaseEstimator):
    """Thêm dự báo Ridge từ year < t làm đặc trưng cho cây, không trộn đầu ra.

    Ridge của từng năm chỉ fit nhãn các năm trước. Phim mới sau cutoff dùng
    Ridge toàn train. TreeSHAP vẫn giải thích đúng cây với ma trận mở rộng;
    linear_prior là đặc trưng dẫn xuất, không phải một tác động nhân quả.
    """

    EXTRA = ("linear_prior_log_revenue", "linear_prior_log_ratio", "linear_prior_available")

    TREE_EXTRA = ("tree_prior_log_revenue", "tree_prior_log_ratio", "tree_prior_available")

    # Khởi tạo bộ tiền xử lý sinh đặc trưng tiền nghiệm tuyến tính/phân loại/cây theo thứ tự thời
    # gian nghiêm ngặt.
    def __init__(self, alpha=10.0, class_priors=False, tree_priors=False, tree_parameters=None):
        self.alpha = alpha
        self.class_priors = class_priors
        self.tree_priors = tree_priors
        self.tree_parameters = tree_parameters

    # Khôi phục mảng năm phát hành số nguyên từ cột release_decade_trend.
    @staticmethod
    def _years(X):
        if "release_decade_trend" not in X:
            raise ValueError("Temporal prior can release_decade_trend.")
        return np.rint(X.release_decade_trend.to_numpy() * 10 + 1920).astype(int)

    # Điền thiếu ma trận đặc trưng bằng imputer đã fit và trả về DataFrame giữ nguyên chỉ mục và tên
    # cột.
    def _numeric(self, X):
        return pd.DataFrame(self.imputer_.transform(X), index=X.index,
                            columns=self.imputer_.get_feature_names_out())

    # Huấn luyện imputer và các mô hình tiền nghiệm theo từng mốc năm mở rộng trong train để tránh
    # rò rỉ tương lai.
    def fit(self, X, y):
        from sklearn.linear_model import Ridge, LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        from threadpoolctl import threadpool_limits
        target = np.asarray(y, dtype=float)
        if target.shape != (len(X),) or np.isinf(target).any() or (target[np.isfinite(target)] < 0).any() or not np.isfinite(target).any():
            raise ValueError("Temporal prior can nhan log doanh thu hop le va khop X; NaN la nhan chua quan sat.")
        observed = np.isfinite(target)
        self.imputer_ = create_imputer(keep_empty=True).fit(X)
        numeric = self._numeric(X)
        # Không dùng các cột lịch sử phụ thuộc y cho mô hình prior: median
        # toàn slice của chúng có thể đổi khi nhãn các năm sau thay đổi.
        self.prior_columns_ = [name for name in numeric if "_prior_" not in name]
        prior_input = numeric.loc[:, self.prior_columns_]
        years = self._years(numeric)
        self.cutoffs_ = np.unique(years)
        self.models_ = {}
        self.classifiers_ = {} if self.class_priors else None
        self.tree_models_ = {} if self.tree_priors else None
        if self.tree_priors:
            from lightgbm import LGBMRegressor
            parameters = dict(n_estimators=100, learning_rate=.04, num_leaves=7,
                              min_child_samples=25, reg_lambda=5., objective="huber",
                              alpha=.9, verbosity=-1, n_jobs=1, random_state=42)
            parameters.update(self.tree_parameters or {})
            tree = BudgetResidualRegressor(LGBMRegressor(**parameters), budget_slope=.75)
        labels = [(target >= np.log1p(multiplier * np.expm1(numeric.budget_log1p.to_numpy()))).astype(int)
                  for multiplier in (1.0, 2.0, 3.5)]
        # Huấn luyện bộ ba LogisticRegression (hòa vốn, ROI cao, bom tấn) trên một lát cắt dữ liệu
        # quá khứ.
        def fit_classifiers(mask):
            return [(make_pipeline(StandardScaler(), LogisticRegression(C=1.0, solver="liblinear", max_iter=2000,
                                                                         random_state=42)).fit(prior_input.loc[mask], lab[mask])
                     if len(np.unique(lab[mask])) == 2 else float(np.mean(lab[mask]))) for lab in labels]
        with threadpool_limits(limits=2):
            for year in self.cutoffs_:
                mask = (years < year) & observed
                self.models_[int(year)] = (make_pipeline(StandardScaler(), Ridge(alpha=self.alpha)).fit(
                    prior_input.loc[mask], target[mask]) if mask.sum() >= 10 else None)
                if self.class_priors:
                    self.classifiers_[int(year)] = fit_classifiers(mask) if mask.sum() >= 10 else None
                if self.tree_priors:
                    self.tree_models_[int(year)] = clone(tree).fit(prior_input.loc[mask], target[mask]) if mask.sum() >= 30 else None
            self.final_model_ = make_pipeline(StandardScaler(), Ridge(alpha=self.alpha)).fit(prior_input.loc[observed], target[observed])
            if self.class_priors:
                self.final_classifiers_ = fit_classifiers(observed)
            if self.tree_priors:
                self.final_tree_model_ = clone(tree).fit(prior_input.loc[observed], target[observed]) if observed.sum() >= 30 else None
        extra = list(self.EXTRA)
        if self.class_priors:
            extra += ["logistic_prior_breakeven", "logistic_prior_high_roi", "logistic_prior_blockbuster"]
        if self.tree_priors:
            extra += list(self.TREE_EXTRA)
        self.feature_names_out_ = np.asarray(list(numeric) + extra, dtype=object)
        return self

    # Tính các cột dự báo tiền nghiệm cho từng năm bằng mô hình chỉ học trên dữ liệu trước năm đó
    # rồi ghép vào ma trận đặc trưng số.
    def transform(self, X):
        check_is_fitted(self, "final_model_")
        numeric = self._numeric(X)
        prior_input = numeric.loc[:, getattr(self, "prior_columns_", list(numeric))]
        years = self._years(numeric)
        prior = np.zeros(len(X))
        available = np.zeros(len(X))
        class_probabilities = np.full((len(X), 3), 0.5)
        tree_prior, tree_available = np.zeros(len(X)), np.zeros(len(X))
        for year in np.unique(years):
            mask = years == year
            # Với năm nằm giữa hai mốc đã fit, dùng snapshot đầu tiên >= year:
            # snapshot đó chỉ có nhãn của năm nhỏ hơn mốc, không có phim giữa
            # hai mốc vì cutoffs_ là toàn bộ năm xuất hiện trong train.
            position = np.searchsorted(self.cutoffs_, year, side="left")
            model = self.final_model_ if position == len(self.cutoffs_) else self.models_[int(self.cutoffs_[position])]
            if model is not None:
                prior[mask] = np.maximum(model.predict(prior_input.loc[mask]), 0)
                available[mask] = 1
            if getattr(self, "classifiers_", None) is not None:
                classifiers = self.final_classifiers_ if position == len(self.cutoffs_) else self.classifiers_[int(self.cutoffs_[position])]
                if classifiers is not None:
                    for number, classifier in enumerate(classifiers):
                        class_probabilities[mask, number] = (classifier if isinstance(classifier, float)
                                                            else classifier.predict_proba(prior_input.loc[mask])[:, 1])
            if getattr(self, "tree_models_", None) is not None:
                tree = self.final_tree_model_ if position == len(self.cutoffs_) else self.tree_models_[int(self.cutoffs_[position])]
                if tree is not None:
                    tree_prior[mask] = tree.predict(prior_input.loc[mask])
                    tree_available[mask] = 1
        numeric[self.EXTRA[0]] = prior
        numeric[self.EXTRA[1]] = np.where(available == 1, prior - numeric.budget_log1p.to_numpy(), 0)
        numeric[self.EXTRA[2]] = available
        if getattr(self, "classifiers_", None) is not None:
            for number, task in enumerate(("breakeven", "high_roi", "blockbuster")):
                numeric["logistic_prior_" + task] = class_probabilities[:, number]
        if getattr(self, "tree_models_", None) is not None:
            numeric[self.TREE_EXTRA[0]] = tree_prior
            numeric[self.TREE_EXTRA[1]] = np.where(tree_available == 1, tree_prior - numeric.budget_log1p.to_numpy(), 0)
            numeric[self.TREE_EXTRA[2]] = tree_available
        return numeric

    # Trả về bản sao danh sách tên cột đầu ra của TemporalPriorPreprocessor.
    def get_feature_names_out(self, input_features=None):
        check_is_fitted(self, "feature_names_out_")
        return self.feature_names_out_.copy()
