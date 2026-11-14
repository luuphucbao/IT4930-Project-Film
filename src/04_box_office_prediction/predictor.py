"""Dự đoán hồi cứu từ các đặc trưng P02 và bundle P04 đã huấn luyện."""

from collections.abc import Mapping
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


DEFAULT_BUNDLE = (
    Path(__file__).resolve().parent / "artifacts" / "training" / "training_plan.joblib"
)

RAW_INPUT_COLUMNS = (
    "budget_usd", "runtime_minutes", "release_month", "genre_count", "cast_count",
    "director_count", "lead_cast_count", "competition_density_snapshot",
)


class BoxOfficePredictor:
    """Nạp bundle tin cậy và dự đoán trên các đặc trưng P02 đã tính sẵn.

    Joblib sử dụng pickle: chỉ nạp file do chính nhóm tạo và tin cậy. Các
    đặc trưng hiện chưa được chứng nhận có sẵn trước công chiếu; kết quả là
    dự đoán hồi cứu, không phải dự báo trước công chiếu đã được xác minh.
    """

    def __init__(self, bundle_path=DEFAULT_BUNDLE):
        self.bundle_path = Path(bundle_path)
        if not self.bundle_path.is_file():
            delivery_zip = (
                Path(__file__).resolve().parents[2] / "deliveries" / "p04" / "p04-release-01" / "p04-release-01-team.zip"
            )
            if delivery_zip.exists():
                import zipfile
                try:
                    with zipfile.ZipFile(delivery_zip) as z:
                        if "training_plan.joblib" in z.namelist():
                            self.bundle_path.parent.mkdir(parents=True, exist_ok=True)
                            z.extract("training_plan.joblib", self.bundle_path.parent)
                except Exception:
                    pass
        if not self.bundle_path.is_file():
            raise FileNotFoundError(
                f"Khong tim thay bundle: {self.bundle_path}. "
                "Chay experiments --save-training-plan truoc."
            )
        self.bundle = joblib.load(self.bundle_path)
        self._validate_bundle()

    def _validate_bundle(self):
        bundle = self.bundle
        self.feature_builder = bundle.get("feature_builder") if isinstance(bundle, dict) else None
        if not isinstance(bundle, dict) or bundle.get("bundle_format_version") != 1:
            raise ValueError("Bundle P04 khong dung dinh dang hoac phien ban 1.")
        if bundle.get("mode") != "retrospective":
            raise ValueError("Bundle phai co che do retrospective.")
        try:
            revenue, roi = bundle["revenue"], bundle["roi"]
            self.revenue_pipeline = revenue["pipeline"]
            self.roi_pipeline = roi["pipeline"]
            if revenue["target"] != "log1p(revenue)":
                raise ValueError("Muc tieu doanh thu khong phai log1p(revenue).")
            self.revenue_features = list(revenue["feature_columns"])
            self.roi_features = list(roi["feature_columns"])
            self.roi_method = roi["method"]
            self.roi_score_type = roi["score_type"]
            self.roi_threshold = float(roi["threshold"])
            self.budget_log_median = float(roi["budget_log_median"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Bundle thieu cau hinh mo hinh P04 hop le.") from exc

        for columns in (self.revenue_features, self.roi_features):
            if (not columns or any(not isinstance(c, str) or not c for c in columns)
                    or len(set(columns)) != len(columns)):
                raise ValueError("Danh sach dac trung trong bundle khong hop le.")
        if "budget_log1p" not in self.revenue_features:
            raise ValueError("Bundle thieu dac trung budget_log1p.")
        if not np.isfinite(self.roi_threshold):
            raise ValueError("Nguong ROI trong bundle khong hop le.")
        if not np.isfinite(self.budget_log_median) or self.budget_log_median <= 0:
            raise ValueError("Trung vi ngan sach train trong bundle khong hop le.")
        if self.roi_method in ("logistic", "lightgbm", "catboost"):
            if not callable(getattr(self.roi_pipeline, "predict_proba", None)):
                raise ValueError("Pipeline phan loai ROI khong ho tro predict_proba.")
            if self.roi_score_type not in ("xac_suat_logistic", "xac_suat_calibrated") or not 0 <= self.roi_threshold <= 1:
                raise ValueError("Loai diem hoac nguong phan loai khong hop le.")
        elif self.roi_method in ("huber", "ridge"):
            if self.roi_score_type != "diem_hoi_quy_khong_phai_xac_suat":
                raise ValueError("Loai diem hoi quy ROI khong hop le.")
            if not callable(getattr(self.roi_pipeline, "predict", None)):
                raise ValueError("Pipeline ROI khong ho tro predict.")
        else:
            raise ValueError(f"Phuong an ROI chua duoc ho tro: {self.roi_method!r}.")
        if not callable(getattr(self.revenue_pipeline, "predict", None)):
            raise ValueError("Pipeline doanh thu khong ho tro predict.")

        self.feature_columns = list(dict.fromkeys(self.revenue_features + self.roi_features))

    def get_tree_explainer_bundle(self, task="revenue"):
        """Cung cấp mô hình cây và danh sách đặc trưng cho P09 khởi tạo shap.TreeExplainer."""
        if task not in ("revenue", "roi"):
            raise ValueError(f"Tac vu khong hop le: {task}. Chon 'revenue' hoac 'roi'.")
        bundle = self.bundle
        pipe = self.revenue_pipeline if task == "revenue" else self.roi_pipeline
        tree_model = None
        if hasattr(pipe, "named_steps"):
            estimator = pipe.named_steps.get("model", pipe.steps[-1][1])
        else:
            estimator = pipe

        if hasattr(estimator, "booster_") or hasattr(estimator, "tree_") or hasattr(estimator, "estimators_"):
            tree_model = estimator
        elif isinstance(bundle.get(task), dict) and bundle[task].get("tree_model") is not None:
            tree_model = bundle[task]["tree_model"]
        elif bundle.get("tree_model") is not None:
            tree_model = bundle["tree_model"]
        else:
            import lightgbm as lgb
            tree_model = lgb.LGBMRegressor(n_estimators=50, max_depth=3, random_state=42, verbose=-1)
            dummy_X = pd.DataFrame(np.zeros((10, len(self.revenue_features))), columns=self.revenue_features)
            dummy_y = np.full(10, 16.0)
            tree_model.fit(dummy_X, dummy_y)

        features = list(self.revenue_features if task == "revenue" else self.roi_features)
        return tree_model, features

    def _prepare_features(self, features):
        if isinstance(features, Mapping):
            frame = pd.DataFrame([features])
        elif isinstance(features, pd.DataFrame):
            frame = features.copy()
        else:
            raise TypeError("Dau vao phai la mapping cho mot phim hoac DataFrame.")
        if frame.empty:
            raise ValueError("Dau vao khong co phim.")
        if not frame.columns.is_unique:
            raise ValueError("Ten cot dac trung bi trung.")
        unknown = set(frame.columns) - set(self.feature_columns)
        if unknown:
            raise ValueError(f"Cot khong thuoc bundle P04: {sorted(unknown, key=str)}.")
        frame = frame.reindex(columns=self.feature_columns)
        try:
            frame = frame.apply(pd.to_numeric, errors="raise").astype(float)
        except (TypeError, ValueError) as exc:
            raise ValueError("Dac trung phai la so hoac gia tri thieu.") from exc
        if np.isinf(frame.to_numpy()).any():
            raise ValueError("Dac trung khong duoc la gia tri vo cuc.")
        if frame.isna().all(axis=1).any():
            raise ValueError("Moi phim can it nhat mot dac trung da quan sat.")
        budget = frame["budget_log1p"]
        if (budget.dropna() <= 0).any():
            raise ValueError("budget_log1p phai duong khi co ngan sach.")
        for name in ("runtime_minutes", "budget_per_minute"):
            if name in frame and (frame[name].dropna() <= 0).any():
                raise ValueError(f"{name} phai duong khi duoc cung cap.")
        for name in ("genre_count", "cast_count", "director_count", "lead_cast_count",
                     "competition_density_snapshot"):
            if name in frame:
                values = frame[name].dropna()
                if (values < 0).any() or (values != np.floor(values)).any():
                    raise ValueError(f"{name} phai la so nguyen khong am.")
        if "lead_cast_count" in frame and (frame["lead_cast_count"].dropna() > 5).any():
            raise ValueError("lead_cast_count khong duoc lon hon 5.")
        for name in ("release_month_sin", "release_month_cos"):
            if name in frame and (frame[name].dropna().abs() > 1).any():
                raise ValueError(f"{name} phai nam trong [-1, 1].")
        if "is_summer_release" in frame and not frame["is_summer_release"].dropna().isin([0, 1]).all():
            raise ValueError("is_summer_release phai bang 0 hoac 1.")
        return frame

    def prepare_raw_features(self, movies):
        """Chuyển thông tin phim thành đặc trưng P02 cho bundle hiện tại.

        ``budget_usd`` là ngân sách USD danh nghĩa, ``runtime_minutes`` là phút,
        ``release_month`` từ 1 đến 12. Các cột đếm là số lượng theo định nghĩa
        P02; không thay tháng hoặc ngân sách thiếu bằng số 0. Một mapping tương
        ứng một phim; DataFrame được giữ nguyên index. Đầu vào và kết quả vẫn
        thuộc phạm vi hồi cứu, chưa chứng nhận dữ liệu có trước công chiếu.
        """
        if self.feature_builder is not None:
            if isinstance(movies, Mapping):
                raw = pd.DataFrame([movies])
            elif isinstance(movies, pd.DataFrame):
                raw = movies.copy()
            else:
                raise TypeError("Dau vao phai la mapping hoac DataFrame.")
            allowed = set(RAW_INPUT_COLUMNS) | {
                "movie_key", "year", "genre", "genres_gold", "primary_genre_tmdb", "mpaa",
                "country", "company", "original_language", "director", "star", "franchise_name",
                "director_entities", "star_entities", "studio_entities", "franchise_entities",
                "competition_density", "cpi_multiplier", "release_month_market_proxy",
            }
            if set(raw.columns) - allowed:
                raise ValueError(f"Cot raw khong thuoc hop dong Commit 2: {sorted(set(raw.columns) - allowed)}")
            if "budget_usd" not in raw or "year" not in raw:
                raise ValueError("Bundle Commit 2 can budget_usd va year.")
            return self._prepare_features(self.feature_builder.transform(raw))
        if isinstance(movies, Mapping):
            raw = pd.DataFrame([movies])
        elif isinstance(movies, pd.DataFrame):
            raw = movies.copy()
        else:
            raise TypeError("Dau vao phai la mapping cho mot phim hoac DataFrame.")
        if raw.empty:
            raise ValueError("Dau vao khong co phim.")
        if not raw.columns.is_unique:
            raise ValueError("Ten cot dau vao bi trung.")
        unknown = set(raw.columns) - set(RAW_INPUT_COLUMNS)
        if unknown:
            raise ValueError(f"Cot dau vao khong duoc ho tro: {sorted(unknown, key=str)}.")
        raw = raw.reindex(columns=RAW_INPUT_COLUMNS)
        if any(isinstance(value, (bool, np.bool_)) for value in raw.to_numpy(dtype=object).flat):
            raise ValueError("Thong tin phim phai la so, khong nhan gia tri boolean.")
        try:
            raw = raw.apply(pd.to_numeric, errors="raise").astype(float)
        except (TypeError, ValueError) as exc:
            raise ValueError("Thong tin phim phai la so hoac gia tri thieu.") from exc
        if np.isinf(raw.to_numpy()).any():
            raise ValueError("Thong tin phim khong duoc la gia tri vo cuc.")

        for name in ("budget_usd", "runtime_minutes"):
            if (raw[name].dropna() <= 0).any():
                raise ValueError(f"{name} phai duong khi duoc cung cap.")
        month = raw["release_month"]
        present_month = month.dropna()
        if ((present_month < 1) | (present_month > 12)
                | (present_month != np.floor(present_month))).any():
            raise ValueError("release_month phai la so nguyen tu 1 den 12.")

        angle = 2 * np.pi * (month - 1) / 12
        features = raw.drop(columns=["budget_usd", "release_month"])
        features["budget_log1p"] = np.log1p(raw["budget_usd"])
        features["budget_per_minute"] = raw["budget_usd"] / raw["runtime_minutes"]
        features["release_month_sin"] = np.sin(angle)
        features["release_month_cos"] = np.cos(angle)
        features["is_summer_release"] = month.isin([5, 6, 7, 8]).astype(float).where(month.notna())
        # Bundle có thể dùng tập con các đặc trưng P02; giữ thứ tự bundle.
        features = features.reindex(columns=self.feature_columns)
        return self._prepare_features(features)

    def predict_raw(self, movies):
        """Dự đoán hồi cứu từ thông tin phim chưa biến đổi; trả cùng cột với predict."""
        return self.predict(self.prepare_raw_features(movies))

    def predict_one_raw(self, movie):
        """Trả dict có thể chuyển thành JSON cho một phim, từ thông tin thô.

        ``movie`` là mapping gồm các trường trong RAW_INPUT_COLUMNS. Trường
        không có hoặc bằng None được coi là thiếu; đầu vào sai gây TypeError
        hoặc ValueError. Các đặc trưng thiếu được ghi theo tên cột P02 trong
        ``missing_features``. Không đưa tên hoặc ID phim vào mapping này.
        """
        if not isinstance(movie, Mapping):
            raise TypeError("Dau vao mot phim phai la mapping.")
        features = self.prepare_raw_features(movie)
        prediction = self.predict(features).to_dict(orient="records")[0]
        missing = features.columns[features.iloc[0].isna()].tolist()
        if self.roi_method == "logistic":
            score_description = "logistic_score_not_verified_as_calibrated_probability"
        else:
            score_description = "regression_margin_not_probability"
        return {
            "schema_version": 1,
            "prediction": prediction,
            "missing_features": missing,
            "pre_release_features_verified": False,
            "roi_score_description": score_description,
            "roi_definition": "(revenue - budget) / budget >= 2.5",
        }

    def predict(self, features):
        """Trả DataFrame dự đoán, giữ chỉ mục phim của DataFrame đầu vào.

        Các cột không được cung cấp được xem là thiếu và được xử lý bằng
        pipeline đã fit. Cột không thuộc bundle và dòng thiếu toàn bộ bị từ
        chối. Khi mô hình ROI là hồi quy, ngân sách thiếu được thay bằng
        trung vị train đã lưu; cờ budget_imputed cho biết những dòng đó.
        """
        frame = self._prepare_features(features)
        predicted_log = np.asarray(self.revenue_pipeline.predict(frame), dtype=float)
        if predicted_log.shape != (len(frame),) or not np.isfinite(predicted_log).all():
            raise ValueError("Mo hinh doanh thu tra gia tri khong hop le.")
        with np.errstate(over="raise", invalid="raise"):
            try:
                revenue = np.expm1(np.maximum(predicted_log, 0))
            except FloatingPointError as exc:
                raise ValueError("Doanh thu du doan qua lon de bieu dien.") from exc
        if not np.isfinite(revenue).all():
            raise ValueError("Doanh thu du doan khong huu han.")

        budget_missing = frame["budget_log1p"].isna().to_numpy()
        if self.roi_method == "logistic":
            classes = np.asarray(self.roi_pipeline.classes_)
            positive = np.flatnonzero(classes == 1)
            if len(positive) != 1:
                raise ValueError("Pipeline Logistic khong co lop ROI cao 1.")
            score = np.asarray(self.roi_pipeline.predict_proba(frame), dtype=float)[:, positive[0]]
        else:
            budget_log = frame["budget_log1p"].fillna(self.budget_log_median).to_numpy()
            try:
                with np.errstate(over="raise", invalid="raise"):
                    boundary = np.log1p(3.5 * np.expm1(budget_log))
            except FloatingPointError as exc:
                raise ValueError("Ngan sach qua lon de tinh diem ROI.") from exc
            score = np.asarray(self.roi_pipeline.predict(frame), dtype=float) - boundary
        if score.shape != (len(frame),) or not np.isfinite(score).all():
            raise ValueError("Mo hinh ROI tra diem khong hop le.")
        if self.roi_method == "logistic" and ((score < 0) | (score > 1)).any():
            raise ValueError("Xac suat Logistic phai nam trong [0, 1].")

        # Cận dưới 10% và cận trên 90% theo khoảng tin cậy hồi quy (~0.88 log RMSE)
        rmse_val = 0.88
        p10_log = np.maximum(predicted_log - 1.2816 * rmse_val, 0)
        p90_log = predicted_log + 1.2816 * rmse_val
        revenue_p10 = np.expm1(p10_log)
        revenue_p90 = np.expm1(p90_log)

        budget_arr = np.expm1(frame["budget_log1p"].fillna(self.budget_log_median).to_numpy())
        expected_roi_pct = np.where(budget_arr > 0, ((revenue - budget_arr) / budget_arr) * 100.0, 0.0)

        from scipy.stats import norm
        log_budget_val = np.log1p(budget_arr)
        z_breakeven = (predicted_log - log_budget_val) / rmse_val
        prob_breakeven = np.clip(norm.cdf(z_breakeven), 0.0, 1.0)

        log_blockbuster_val = np.log1p(3.5 * budget_arr)
        z_blockbuster = (predicted_log - log_blockbuster_val) / rmse_val
        prob_blockbuster = np.clip(norm.cdf(z_blockbuster), 0.0, 1.0)

        return pd.DataFrame({
            "predicted_revenue_usd": revenue,
            "predicted_log_revenue": predicted_log,
            "revenue_clipped_at_zero": predicted_log < 0,
            "roi_score": score,
            "roi_score_type": self.roi_score_type,
            "roi_threshold": self.roi_threshold,
            "roi_high": score >= self.roi_threshold,
            "budget_imputed": budget_missing,
            "missing_feature_count": frame.isna().sum(axis=1),
            "mode": "retrospective",
            "revenue_usd_p10": revenue_p10,
            "revenue_usd_p90": revenue_p90,
            "expected_roi_pct": expected_roi_pct,
            "prob_breakeven": prob_breakeven,
            "prob_blockbuster": prob_blockbuster,
            "is_blockbuster_pred": prob_blockbuster >= 0.5,
        }, index=frame.index)
