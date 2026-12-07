# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/predictor.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Cung cấp lớp BoxOfficePredictor nạp bundle P04 (v1/v2 và gói ZIP bàn giao kiểm
#            chứng SHA-256), chuyển đổi đặc trưng thô, dự báo doanh thu/khoảng tin cậy/ROI và
#            xuất TreeSHAP.
# ==============================================================================

"""Dự đoán hồi cứu từ các đặc trưng P02 và bundle P04 đã huấn luyện."""

from collections.abc import Mapping
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


DEFAULT_BUNDLE = (
    Path(__file__).resolve().parent / "artifacts" / "training" / "training_plan.joblib"
)
DEFAULT_DELIVERY = Path(__file__).resolve().parents[2] / "deliveries/p04/p04-release-01/p04-release-01-team.zip"

RAW_INPUT_COLUMNS = (
    "budget_usd", "runtime_minutes", "release_month", "genre_count", "cast_count",
    "director_count", "lead_cast_count", "competition_density_snapshot",
)


# [P04-BUNDLE-SHAP] Nạp bundle dự báo kiểm chứng SHA-256 kép, chuyển đổi complete/sparse & xuất TreeSHAP cộng tính chính xác
class BoxOfficePredictor:
    """Nạp bundle tin cậy và dự đoán trên các đặc trưng P02 đã tính sẵn.

    Joblib sử dụng pickle: chỉ nạp file do chính nhóm tạo và tin cậy. Các
    đặc trưng hiện chưa được chứng nhận có sẵn trước công chiếu; kết quả là
    dự đoán hồi cứu, không phải dự báo trước công chiếu đã được xác minh.
    """

    # Khởi tạo predictor từ đường dẫn bundle hoặc gói ZIP bàn giao mặc định (ưu tiên bản phát hành
    # kiểm chứng SHA-256) và xác thực cấu trúc bundle.
    def __init__(self, bundle_path=None):
        self.bundle_path = Path(DEFAULT_BUNDLE if bundle_path is None else bundle_path)
        # Khi không truyền đường dẫn, bản nhóm đã bàn giao có quyền ưu tiên
        # hơn model huấn luyện thử còn lưu trên máy. Đường dẫn tường minh
        # vẫn chọn đúng model người gọi yêu cầu.
        if bundle_path is None or not self.bundle_path.is_file():
            delivery_zip = DEFAULT_DELIVERY
            if (bundle_path is None or self.bundle_path.resolve() == DEFAULT_BUNDLE.resolve()) and delivery_zip.exists():
                import hashlib
                import io
                import json
                import zipfile
                checksum_path = delivery_zip.with_name(delivery_zip.name + ".sha256.json")
                expected = json.loads(checksum_path.read_text(encoding="utf-8"))["sha256"]
                if hashlib.sha256(delivery_zip.read_bytes()).hexdigest() != expected:
                    raise ValueError("Checksum ZIP P04 khong khop.")
                with zipfile.ZipFile(delivery_zip) as archive:
                    payload = archive.read("training_plan.joblib")
                    manifest = json.loads(archive.read("manifest.json"))
                    if hashlib.sha256(payload).hexdigest() != manifest["bundle_sha256"]:
                        raise ValueError("Checksum model trong ZIP P04 khong khop.")
                self.bundle = joblib.load(io.BytesIO(payload))
                self._validate_bundle()
                return
        if not self.bundle_path.is_file():
            raise FileNotFoundError(
                f"Khong tim thay bundle: {self.bundle_path}. "
                "Chay experiments --save-training-plan truoc."
            )
        self.bundle = joblib.load(self.bundle_path)
        self._validate_bundle()

    # Kiểm tra định dạng, phiên bản (v1 hoặc v2) và các thành phần bắt buộc của bundle đã nạp.
    def _validate_bundle(self):
        bundle = self.bundle
        self.feature_builder = bundle.get("feature_builder") if isinstance(bundle, dict) else None
        if isinstance(bundle, dict) and bundle.get("bundle_format_version") == 2:
            self._validate_v2()
            return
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

    # Trả về mô hình cây thực, ma trận đặc trưng đã tiền xử lý và danh sách tên cột phục vụ giải
    # thích TreeSHAP cho từng tác vụ.
    def get_tree_explainer_bundle(self, task="revenue", features=None):
        """Trả cây thực, X đã tiền xử lý và tên cột. Mặc định X là mẫu train.

        SHAP giải thích đầu ra thô của cây: log doanh thu hoặc phần dư sau
        xu thế ngân sách (xem revenue.tree_target), trước smearing,
        hoặc raw margin trước Platt/chiếu xác suất ROI. Không giải thích
        toàn bộ xác suất đã hiệu chỉnh bằng tổng SHAP raw margin.
        """
        if self.bundle.get("bundle_format_version") != 2:
            raise ValueError("Bundle cu khong co hop dong TreeSHAP cua mo hinh chu luc; can bundle Commit 3.")
        if task not in ("revenue", "roi", "breakeven", "high_roi", "blockbuster"):
            raise ValueError("Tac vu TreeSHAP khong hop le.")
        roi_task = "high_roi" if task == "roi" else task
        refinement = self.bundle.get("blockbuster_refinement")
        if roi_task == "blockbuster" and refinement is not None:
            if features is None:
                transformed = refinement["explanation_background"].copy()
                return refinement["models"]["blockbuster"], transformed, list(transformed.columns)
            else:
                frame = self._prepare_features(features)
                if frame.reindex(columns=refinement["context_columns"]).notna().any(axis=None):
                    transformed = self._transform_studio_refinement(frame)
                    # Studio component before mixing, Platt/PAV and the ROI cap.
                    return refinement["models"]["blockbuster"], transformed, list(transformed.columns)
        record = self.bundle["revenue"] if task == "revenue" else self.bundle["roi_models"][roi_task]
        model = record["model"]
        if task == "revenue":
            model = self.bundle["revenue"].get("tree_model", model)
        if features is None:
            transformed = record.get("explanation_background", self.bundle["explanation_background"]).copy()
        else:
            frame = self._prepare_features(features)
            transformed = self._transform_v2(frame) if task == "revenue" else self._transform_classifier_v2(roi_task, frame)
        return model, transformed, list(transformed.columns)

    # Chuyển đổi sang hồ sơ suy luận đầy đủ (complete) hoặc đầu vào thưa (sparse) đã huấn luyện sẵn
    # trong cùng bundle.
    def for_input_profile(self, profile="complete"):
        """Explicitly choose a fitted input profile; never invent missing credits."""
        if profile == "complete":
            return self
        if profile != "sparse" or not self.bundle.get("sparse_input_model"):
            raise ValueError("Gói P04 chưa có profile nhập thiếu metadata; cần huấn luyện và đóng gói sparse-input.")
        result = type(self).__new__(type(self))
        result.bundle_path = self.bundle_path
        result.bundle = self.bundle["sparse_input_model"]
        result._validate_bundle()
        return result

    # Xác thực toàn bộ hợp đồng thành phần của bundle v2 (feature_builder, preprocessor, mô hình
    # doanh thu, khoảng P10–P90 và 3 mô hình ROI).
    def _validate_v2(self):
        bundle = self.bundle
        if bundle.get("mode") != "retrospective":
            raise ValueError("Bundle phai co che do retrospective.")
        required = {"feature_builder", "preprocessor", "feature_columns", "transformed_feature_names",
                    "explanation_background", "revenue", "roi_models", "intervals", "budget_log_median"}
        if required - bundle.keys():
            raise ValueError("Bundle Commit 3 thieu cau hinh.")
        self.feature_columns = list(bundle["feature_columns"])
        if not self.feature_columns or len(set(self.feature_columns)) != len(self.feature_columns) or "budget_log1p" not in self.feature_columns:
            raise ValueError("Schema dac trung Commit 3 khong hop le.")
        self.revenue_features = self.roi_features = self.feature_columns
        self.revenue_pipeline = bundle["revenue"]["model"]
        self.roi_pipeline = bundle["roi_models"]["high_roi"]["model"]
        self.roi_method = bundle["roi_models"]["high_roi"]["family"]
        self.roi_score_type = "xac_suat_calibrated"
        self.roi_threshold = float(bundle["roi_models"]["high_roi"]["threshold"])
        self.budget_log_median = float(bundle["budget_log_median"])
        if bundle["revenue"].get("target") != "log1p(revenue)":
            raise ValueError("Don vi nhan doanh thu khong hop le.")
        for task, cutoff in (("breakeven", 0), ("high_roi", 1), ("blockbuster", 2.5)):
            record = bundle["roi_models"].get(task, {})
            if record.get("roi_cutoff") != cutoff or not 0 <= record.get("threshold", -1) <= 1:
                raise ValueError("Cau hinh nguong ROI khong hop le.")
            if not callable(getattr(record.get("model"), "predict_proba", None)) or not callable(getattr(record.get("calibrator"), "predict_proba", None)):
                raise ValueError("Thieu classifier/calibrator ROI.")
        if not np.isfinite(self.budget_log_median) or self.budget_log_median <= 0:
            raise ValueError("Ngan sach train khong hop le.")
        factor = bundle["revenue"].get("smearing_factor", 0)
        if not np.isfinite(factor) or factor <= 0 or bundle["intervals"].get("correction_log", -1) < 0:
            raise ValueError("Hieu chinh doanh thu/interval khong hop le.")
        refinement = bundle.get("blockbuster_refinement")
        if refinement is not None:
            columns = refinement["context_columns"]
            if (len(columns) != len(set(columns)) or not set(columns).issubset(self.feature_columns)
                    or not np.isfinite(refinement["medians"].reindex(columns)).all()
                    or len(refinement["weights"]) != 3
                    or not np.isfinite(refinement["weights"]).all()
                    or ((np.asarray(refinement["weights"]) < 0) | (np.asarray(refinement["weights"]) > 1)).any()):
                raise ValueError("Cau hinh lich su hang phim khong hop le.")
            for task in ("breakeven", "high_roi", "blockbuster"):
                if (not callable(getattr(refinement["models"].get(task), "predict_proba", None))
                        or not callable(getattr(refinement["calibration"][task]["calibrator"], "predict_proba", None))):
                    raise ValueError("Thieu mo hinh/ham hieu chinh hang phim.")

    # Áp dụng bộ tiền xử lý v2 lên bảng đặc trưng và kiểm tra toàn bộ đầu ra đều hữu hạn.
    def _transform_v2(self, frame):
        base_columns = self.bundle.get("base_feature_columns", self.feature_columns)
        result = pd.DataFrame(self.bundle["preprocessor"].transform(frame.reindex(columns=base_columns)), index=frame.index,
                              columns=self.bundle["transformed_feature_names"])
        if not np.isfinite(result.to_numpy()).all():
            raise ValueError("Tien xu ly tra gia tri khong huu han.")
        return result

    # Bổ sung các cột ngữ cảnh hãng phim đã điền trung vị kèm cờ thiếu dữ liệu cho nhánh tinh chỉnh
    # bom tấn.
    def _transform_studio_refinement(self, frame, base=None):
        refinement = self.bundle["blockbuster_refinement"]
        extra = frame.reindex(columns=refinement["context_columns"])
        numeric = self._transform_v2(frame) if base is None else base
        return pd.concat([numeric, extra.fillna(refinement["medians"]),
                          extra.isna().astype(float).add_prefix("studio_missing_")], axis=1)

    # Biến đổi đặc trưng theo đúng bộ tiền xử lý và danh sách cột riêng của từng bộ phân loại ROI
    # trong bundle v2.
    def _transform_classifier_v2(self, task, frame, base=None):
        record = self.bundle["roi_models"][task]
        if "preprocessor" not in record:
            result = self._transform_v2(frame) if base is None else base
        else:
            result = pd.DataFrame(record["preprocessor"].transform(frame), index=frame.index,
                                  columns=record["preprocessor"].get_feature_names_out())
        result = result.loc[:, record.get("transformed_feature_names", list(result))]
        if not np.isfinite(result.to_numpy()).all():
            raise ValueError("Tien xu ly classifier tra gia tri khong huu han.")
        return result

    # Thực hiện dự báo đầy đủ cho bundle v2: doanh thu hiệu chỉnh Duan smearing, khoảng tin cậy
    # P10–P90 conformal và xác suất 3 mức ROI đã chiếu đơn điệu.
    def _predict_v2(self, frame):
        import importlib
        runtime = importlib.import_module("src.04_box_office_prediction.models")
        X = self._transform_v2(frame)
        corrected_log = self.revenue_pipeline.predict(X) + np.log(self.bundle["revenue"]["smearing_factor"])
        log_revenue = np.maximum(corrected_log, 0)
        revenue = np.expm1(log_revenue)
        interval = self.bundle["intervals"]
        quantiles = np.column_stack([interval["lower_model"].predict(X), interval["upper_model"].predict(X)])
        lower = np.maximum(np.min(quantiles, axis=1) - interval["correction_log"], 0)
        upper = np.maximum(np.max(quantiles, axis=1) + interval["correction_log"], 0)
        probabilities = []
        raw_probabilities = []
        for task in runtime.ROI_TASKS:
            record = self.bundle["roi_models"][task]
            matrix = self._transform_classifier_v2(task, frame, X)
            raw_p = record["model"].predict_proba(matrix)[:, 1]
            raw_probabilities.append(raw_p)
            probabilities.append(runtime.calibrated_probability(record["calibrator"], raw_p))
        probabilities = runtime.ordered_probabilities(np.column_stack(probabilities))
        refinement = self.bundle.get("blockbuster_refinement")
        if refinement is not None:
            observed = frame.reindex(columns=refinement["context_columns"]).notna().any(axis=1).to_numpy()
            if observed.any():
                matrix = self._transform_studio_refinement(frame, X)
                new_raw = np.column_stack([refinement["models"][task].predict_proba(matrix)[:, 1] for task in runtime.ROI_TASKS])
                old_raw = np.column_stack(raw_probabilities)
                mixed = old_raw + np.asarray(refinement["weights"])*(new_raw-old_raw)
                calibrated = np.column_stack([runtime.calibrated_probability(refinement["calibration"][task]["calibrator"], mixed[:, i])
                                              for i, task in enumerate(runtime.ROI_TASKS)])
                ordered = runtime.ordered_probabilities(calibrated)
                probabilities[observed, 2] = np.minimum(ordered[observed, 2], probabilities[observed, 1])
        budget = np.expm1(frame.budget_log1p.fillna(self.budget_log_median).to_numpy())
        if not np.isfinite(np.column_stack([log_revenue, revenue, lower, upper, probabilities])).all():
            raise ValueError("Du doan Commit 3 khong huu han.")
        high = probabilities[:, 1] >= runtime.apply_decision_rule(self.bundle["roi_models"]["high_roi"], frame)
        blockbuster = probabilities[:, 2] >= runtime.apply_decision_rule(self.bundle["roi_models"]["blockbuster"], frame)
        return pd.DataFrame({
            "predicted_revenue_usd": revenue, "predicted_log_revenue": log_revenue,
            "revenue_usd": revenue, "revenue_log1p": log_revenue,
            "revenue_clipped_at_zero": corrected_log < 0,
            "roi_score": probabilities[:, 1], "high_roi_score": probabilities[:, 1],
            "prob_high_roi": probabilities[:, 1], "roi_score_type": self.roi_score_type,
            "roi_threshold": self.roi_threshold, "roi_high": high, "is_high_roi": high,
            "budget_imputed": frame.budget_log1p.isna().to_numpy(),
            "missing_feature_count": frame.isna().sum(axis=1), "mode": "retrospective",
            "model_version": self.bundle.get("model_version", "p04-v2"),
            "revenue_usd_p10": np.expm1(lower), "revenue_usd_p90": np.expm1(upper),
            "expected_roi_pct": (revenue / budget - 1) * 100,
            "prob_breakeven": probabilities[:, 0], "prob_blockbuster": probabilities[:, 2],
            "is_blockbuster_pred": blockbuster,
        }, index=frame.index)

    # Chuẩn hóa đầu vào (mapping hoặc DataFrame), kiểm tra cột hợp lệ/không trùng và loại bỏ trường
    # hợp dòng thiếu toàn bộ đặc trưng.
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
        if self.bundle.get("bundle_format_version") == 2 and "competition_density_snapshot" in frame:
            # P02 cũ dùng tên snapshot; không suy diễn thêm metadata còn thiếu.
            if "competition_density" in frame:
                raise ValueError("Chi truyen mot trong competition_density_snapshot va competition_density.")
            frame = frame.rename(columns={"competition_density_snapshot": "competition_density"})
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

    # Chuyển thông tin phim thô thành bảng đặc trưng đầu vào tương thích với bundle hiện tại mà
    # không thay thế giá trị thiếu bằng 0.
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
            if raw.empty or not raw.columns.is_unique:
                raise ValueError("Raw can co phim va ten cot duy nhat.")
            allowed = set(RAW_INPUT_COLUMNS) | {
                "movie_key", "year", "genre", "genres_gold", "primary_genre_tmdb", "mpaa",
                "country", "company", "original_language", "director", "star", "franchise_name",
                "director_entities", "star_entities", "studio_entities", "franchise_entities",
                "competition_density", "cpi_multiplier", "release_month_market_proxy", "franchise_known",
                "studio_context_entities",
            }
            if set(raw.columns) - allowed:
                raise ValueError(f"Cot raw khong thuoc hop dong Commit 2: {sorted(set(raw.columns) - allowed)}")
            if "budget_usd" not in raw or "year" not in raw:
                raise ValueError("Bundle Commit 2 can budget_usd va year.")
            numeric_names = set(RAW_INPUT_COLUMNS) | {"year", "competition_density", "cpi_multiplier", "release_month_market_proxy", "franchise_known"}
            for name in numeric_names.intersection(raw.columns):
                if raw[name].map(lambda value: isinstance(value, (bool, np.bool_))).any():
                    raise ValueError("Truong so khong nhan boolean.")
                values = pd.to_numeric(raw[name], errors="raise")
                if np.isinf(values.to_numpy(dtype=float)).any():
                    raise ValueError("Raw khong nhan vo cuc.")
                raw[name] = values
            if raw.year.isna().any() or (raw.year % 1 != 0).any():
                raise ValueError("Nam du bao phai la so nguyen da biet.")
            for name in ("budget_usd", "runtime_minutes", "cpi_multiplier"):
                if name in raw and (raw[name].dropna() <= 0).any():
                    raise ValueError(f"{name} phai duong.")
            for name in ("cast_count", "director_count", "lead_cast_count", "genre_count", "competition_density", "competition_density_snapshot"):
                if name in raw:
                    values = raw[name].dropna()
                    if ((values < 0) | (values % 1 != 0)).any():
                        raise ValueError(f"{name} phai la so nguyen khong am.")
            if "release_month_market_proxy" in raw and not raw.release_month_market_proxy.dropna().isin([0, 1]).all():
                raise ValueError("release_month_market_proxy phai la 0/1.")
            if "franchise_known" in raw and not raw.franchise_known.dropna().isin([0, 1]).all():
                raise ValueError("franchise_known phai la 0/1.")
            if "release_month" in raw:
                months = raw.release_month.dropna()
                if ((months % 1 != 0) | ~months.between(1, 12)).any():
                    raise ValueError("Thang phai la so nguyen 1..12.")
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

    # Tiền xử lý dữ liệu phim thô rồi gọi predict để trả về DataFrame dự báo hoàn chỉnh.
    def predict_raw(self, movies):
        """Dự đoán hồi cứu từ thông tin phim chưa biến đổi; trả cùng cột với predict."""
        return self.predict(self.prepare_raw_features(movies))

    # Dự báo cho một phim duy nhất từ mapping thô và trả về dict sẵn sàng xuất JSON kèm danh sách
    # đặc trưng bị thiếu.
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
        if self.bundle.get("bundle_format_version") == 2:
            score_description = "temporal_oof_platt_then_monotone_projection"
        elif self.roi_method == "logistic":
            score_description = "logistic_score_not_verified_as_calibrated_probability"
        else:
            score_description = "regression_margin_not_probability"
        return {
            "schema_version": 2 if self.bundle.get("bundle_format_version") == 2 else 1,
            "prediction": prediction,
            "missing_features": missing,
            "pre_release_features_verified": False,
            "roi_score_description": score_description,
            "roi_definition": "(revenue - budget) / budget >= 1.0" if self.bundle.get("bundle_format_version") == 2 else "(revenue - budget) / budget >= 2.5",
        }

    # Dự báo doanh thu và phân loại ROI cho DataFrame đặc trưng (hỗ trợ cả bundle v1 và v2), giữ
    # nguyên chỉ mục phim đầu vào.
    def predict(self, features):
        """Trả DataFrame dự đoán, giữ chỉ mục phim của DataFrame đầu vào.

        Các cột không được cung cấp được xem là thiếu và được xử lý bằng
        pipeline đã fit. Cột không thuộc bundle và dòng thiếu toàn bộ bị từ
        chối. Khi mô hình ROI là hồi quy, ngân sách thiếu được thay bằng
        trung vị train đã lưu; cờ budget_imputed cho biết những dòng đó.
        """
        frame = self._prepare_features(features)
        if self.bundle.get("bundle_format_version") == 2:
            return self._predict_v2(frame)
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
        if self.roi_method in ("logistic", "lightgbm", "catboost"):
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
        if self.roi_method in ("logistic", "lightgbm", "catboost") and ((score < 0) | (score > 1)).any():
            raise ValueError("Xac suat Logistic phai nam trong [0, 1].")

        budget_arr = np.expm1(frame["budget_log1p"].fillna(self.budget_log_median).to_numpy())
        expected_roi_pct = np.where(budget_arr > 0, ((revenue - budget_arr) / budget_arr) * 100.0, 0.0)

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
            "revenue_usd_p10": None,
            "revenue_usd_p90": None,
            "expected_roi_pct": expected_roi_pct,
            "prob_breakeven": None,
            "prob_blockbuster": None,
            "is_blockbuster_pred": None,
            "uncertainty_status": "UNAVAILABLE_IN_LEGACY_BUNDLE",
        }, index=frame.index)
