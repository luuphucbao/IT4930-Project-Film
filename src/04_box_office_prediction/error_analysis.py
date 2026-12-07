# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/error_analysis.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Phân tích sai số hồi quy doanh thu trên tập validation (Lasso, Huber và bundle bàn
#            giao), kiểm tra đường cong đáp ứng ngân sách và xuất báo cáo kèm biểu đồ.
# ==============================================================================

"""Phân tích sai số hồi quy trên tập validation."""

import numpy as np

from sklearn.linear_model import Lasso
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .preprocessing import create_imputer


# Huấn luyện pipeline Lasso trên tập train và trả về bảng sai số dự đoán doanh thu trên từng phim
# validation.
def analyze_lasso_errors(X_train, y_train, X_valid, y_valid, metadata):
    """Huấn luyện Lasso trên train và trả về sai số của validation."""
    if len(X_valid) != len(y_valid) or len(X_valid) != len(metadata):
        raise ValueError("X, y và metadata của validation không khớp số dòng.")

    model = Pipeline([
        ("imputer", create_imputer()),
        ("scaler", StandardScaler()),
        ("model", Lasso(alpha=0.01, max_iter=30000)),
    ])

    model.fit(X_train, y_train)
    predicted_log = model.predict(X_valid)

    # Lấy theo thứ tự dòng để giữ thông tin phim đi cùng dự đoán.
    result = metadata[["movie_key", "title", "year"]].copy()
    result = result.reset_index(drop=True)

    result["actual_log"] = np.asarray(y_valid)
    result["revenue"] = np.expm1(result["actual_log"])
    result["predicted_log"] = predicted_log
    result["error_log"] = result["predicted_log"] - result["actual_log"]
    result["absolute_error_log"] = result["error_log"].abs()

    return result.sort_values("absolute_error_log", ascending=False)

# So sánh sai số MAE/RMSE theo từng năm validation giữa Huber mặc định và mô hình Huber đã tinh
# chỉnh.
def compare_huber_by_year(
    X_train,
    y_train,
    X_valid,
    y_valid,
    valid_metadata,
    tuned_model,
):
    """So sánh sai số của hai mô hình Huber theo năm validation."""

    import pandas as pd

    from sklearn.linear_model import HuberRegressor
    from sklearn.metrics import mean_absolute_error, mean_squared_error

    from .experiments import make_pipeline

    if not (
        X_valid.index.equals(y_valid.index)
        and X_valid.index.equals(valid_metadata.index)
    ):
        raise ValueError(
            "Chỉ mục X, y và metadata của validation không khớp."
        )

    baseline_model = make_pipeline(
        HuberRegressor(
            epsilon=1.35,
            max_iter=30000,
        ),
        scale=True,
    )
    baseline_model.fit(X_train, y_train)

    # tuned_model đã được fit trên toàn bộ train trong tuning.py.
    predictions = {
        "huber_ban_dau": baseline_model.predict(X_valid),
        "huber_optuna": tuned_model.predict(X_valid),
    }

    results = []

    for model_name, prediction in predictions.items():
        details = pd.DataFrame({
            "year": valid_metadata["year"].to_numpy(),
            "actual": y_valid.to_numpy(),
            "predicted": prediction,
        })

        for year, group in details.groupby("year", sort=True):
            results.append({
                "model": model_name,
                "year": int(year),
                "so_phim": len(group),
                "mae_log": mean_absolute_error(
                    group["actual"],
                    group["predicted"],
                ),
                "rmse_log": np.sqrt(
                    mean_squared_error(
                        group["actual"],
                        group["predicted"],
                    )
                ),
            })

    return pd.DataFrame(results)

# Đối chiếu các phim có sai số dự đoán lớn nhất của Huber với dữ liệu P03, danh sách nghi vấn và
# bảng Gold để rà soát nguyên nhân.
def audit_huber_errors(
    X_train,
    y_train,
    X_valid,
    y_valid,
    valid_metadata,
    p03_data,
    suspects,
    project_root,
):
    """Đối chiếu phim Huber dự đoán sai với P03 và Gold."""

    import pandas as pd

    from sklearn.linear_model import HuberRegressor

    from .experiments import make_pipeline

    if not (
        X_train.index.equals(y_train.index)
        and X_valid.index.equals(y_valid.index)
        and X_valid.index.equals(valid_metadata.index)
    ):
        raise ValueError("Chi muc X, y va metadata khong khop.")

    model = make_pipeline(
        HuberRegressor(
            epsilon=1.35,
            max_iter=30000,
        ),
        scale=True,
    )

    # Chỉ học trên train, sau đó phân tích sai số trên validation.
    model.fit(X_train, y_train)
    predicted_log = model.predict(X_valid)

    errors = valid_metadata[
        ["movie_key", "title", "year", "cohort"]
    ].copy()

    errors["actual_log"] = y_valid
    errors["predicted_log"] = predicted_log
    errors["error_log"] = errors["predicted_log"] - errors["actual_log"]
    errors["absolute_error_log"] = errors["error_log"].abs()

    errors["predicted_revenue"] = np.maximum(
        np.expm1(errors["predicted_log"]),
        0,
    )

    # Lấy giá trị tài chính của P03 theo movie_key.
    p03_finance = p03_data[
        ["movie_key", "budget", "revenue"]
    ].rename(
        columns={
            "budget": "budget_p03",
            "revenue": "revenue_p03",
        }
    )

    errors = errors.merge(
        p03_finance,
        on="movie_key",
        how="left",
        validate="one_to_one",
    )

    # Đọc dữ liệu gốc trong Gold để đối chiếu.
    gold_dir = project_root / "data" / "03_gold"

    gold_finance = pd.read_parquet(
        gold_dir / "fact_box_office_financials.parquet",
        columns=["movie_key", "budget", "revenue"],
    ).rename(
        columns={
            "budget": "budget_gold",
            "revenue": "revenue_gold",
        }
    )

    gold_movies = pd.read_parquet(
        gold_dir / "dim_movie.parquet",
        columns=["movie_key", "title", "release_year"],
    ).rename(
        columns={
            "title": "title_gold",
            "release_year": "year_gold",
        }
    )

    errors = errors.merge(
        gold_finance,
        on="movie_key",
        how="left",
        validate="one_to_one",
    )

    errors = errors.merge(
        gold_movies,
        on="movie_key",
        how="left",
        validate="one_to_one",
    )

    errors["budget_khac_gold"] = ~np.isclose(
        errors["budget_p03"],
        errors["budget_gold"],
        rtol=1e-9,
        atol=0.01,
        equal_nan=True,
    )

    errors["revenue_khac_gold"] = ~np.isclose(
        errors["revenue_p03"],
        errors["revenue_gold"],
        rtol=1e-9,
        atol=0.01,
        equal_nan=True,
    )

    errors["nam_khac_gold"] = (
        errors["year_gold"].notna()
        & errors["year"].ne(errors["year_gold"])
    )

    errors["co_canh_bao_p03"] = errors["movie_key"].isin(
        suspects["movie_key"]
    )

    return errors.sort_values(
        "absolute_error_log",
        ascending=False,
    )


# Tính bảng chi tiết sai số log, USD và phần trăm giữa doanh thu dự đoán của predictor và doanh thu
# thực tế trên tập đã chia.
def revenue_error_table(predictor, features, target_log, metadata):
    """So sánh doanh thu dự đoán và thực tế cho các dòng đã được chia sẵn.

    Target là log1p(doanh thu USD), còn đặc trưng ngân sách đến từ P02.
    Giữ chỉ mục để phát hiện ghép nhầm phim khi caller chuẩn bị dữ liệu.
    """
    import pandas as pd

    if features.empty or not features.index.is_unique:
        raise ValueError("Du lieu rong hoac chi muc bi trung.")
    if not features.index.equals(target_log.index) or not features.index.equals(metadata.index):
        raise ValueError("Chi muc dac trung, muc tieu va metadata khong khop.")
    if not {"movie_key", "title", "year"}.issubset(metadata.columns):
        raise ValueError("Metadata thieu movie_key, title hoac year.")
    actual_log = np.asarray(target_log, dtype=float)
    if not np.isfinite(actual_log).all() or (actual_log <= 0).any():
        raise ValueError("Doanh thu thuc te phai huu han va duong.")
    predictions = predictor.predict(features)
    if not predictions.index.equals(features.index):
        raise ValueError("Chi muc ket qua du doan khong khop.")

    with np.errstate(over="raise", invalid="raise"):
        actual = np.expm1(actual_log)
        budget = np.expm1(features["budget_log1p"].to_numpy(dtype=float))
    predicted = predictions["predicted_revenue_usd"].to_numpy(dtype=float)
    predicted_log = predictions["predicted_log_revenue"].to_numpy(dtype=float)
    if not np.isfinite(predicted).all() or (predicted < 0).any():
        raise ValueError("Doanh thu du doan khong hop le.")

    result = metadata[["movie_key", "title", "year"]].copy()
    # Khử sai số dấu phẩy động do đảo log1p trước khi chia mốc USD.
    result["budget_usd"] = np.round(budget, 2)
    result["actual_revenue_usd"] = actual
    result["predicted_revenue_usd"] = predicted
    result["error_usd"] = predicted - actual
    result["absolute_error_usd"] = np.abs(predicted - actual)
    result["absolute_percentage_error"] = result["absolute_error_usd"] / actual * 100
    result["actual_log_revenue"] = actual_log
    result["predicted_log_revenue"] = predicted_log
    result["missing_feature_count"] = predictions["missing_feature_count"]
    # Các mốc chia để mô tả, không học từ target hay chọn mô hình.
    result["budget_group"] = pd.cut(
        result["budget_usd"],
        bins=[0, 10_000_000, 50_000_000, np.inf],
        labels=["duoi_10_trieu", "10_den_50_trieu", "tren_50_trieu"],
        right=False,
    ).astype(object).fillna("thieu_ngan_sach")
    return result


# Tổng hợp các chỉ số sai số hồi quy (MAE/MedAE USD, MAPE/MdAPE, RMSE/R² log và tỷ lệ dự đoán trong
# biên 50%).
def summarize_revenue_errors(table):
    """Tóm tắt sai số USD, phần trăm và log; phần trăm tính theo doanh thu thực."""
    from sklearn.metrics import r2_score

    if table.empty:
        raise ValueError("Bang sai so rong.")
    error_log = table["predicted_log_revenue"] - table["actual_log_revenue"]
    return {
        "count": int(len(table)),
        "mae_usd": float(table["absolute_error_usd"].mean()),
        "median_absolute_error_usd": float(table["absolute_error_usd"].median()),
        "mean_absolute_percentage_error": float(table["absolute_percentage_error"].mean()),
        "median_absolute_percentage_error": float(table["absolute_percentage_error"].median()),
        "within_50_percent_fraction": float((
            (table["absolute_percentage_error"] <= 50)
            | np.isclose(table["absolute_percentage_error"], 50, rtol=1e-12, atol=1e-12)
        ).mean()),
        "rmse_log": float(np.sqrt(np.mean(error_log ** 2))),
        "r2_log": float(r2_score(table["actual_log_revenue"], table["predicted_log_revenue"]))
        if len(table) >= 2 and table["actual_log_revenue"].nunique() > 1 else None,
    }


# Đánh giá đường cong doanh thu dự đoán của predictor khi thay đổi ngân sách trên một kịch bản phim
# giả định cố định.
def budget_response_example(predictor):
    """Dự đoán trên kịch bản giả định; không sử dụng phim hay nhãn validation.

    Các thông tin ngoài ngân sách cố định. Predictor tự tính lại cả log ngân
    sách lẫn ngân sách/phút; đường cong chỉ thể hiện hành vi mô hình, không
    phải tác động nhân quả của ngân sách đối với doanh thu.
    """
    import pandas as pd

    profile = {
        "runtime_minutes": 110,
        "release_month": 6,
        "genre_count": 2,
        "cast_count": 10,
        "director_count": 1,
        "lead_cast_count": 5,
        "competition_density_snapshot": None,
    }
    if getattr(predictor, "bundle", {}).get("bundle_format_version") == 2 or "feature_builder" in getattr(predictor, "bundle", {}):
        settings = predictor.bundle.get("data", {})
        profile["year"] = settings.get("validation_end_year", settings.get("train_end_year"))
    budgets = np.linspace(5_000_000, 100_000_000, 100)
    examples = pd.DataFrame([dict(profile, budget_usd=float(budget)) for budget in budgets])
    predicted = predictor.predict_raw(examples)
    return pd.DataFrame({
        "budget_usd": budgets,
        "predicted_revenue_usd": predicted["predicted_revenue_usd"].to_numpy(),
    }), profile


# Nạp đặc trưng tập validation tương thích với phiên bản bundle (dùng đúng feature_builder đã lưu
# nếu là bundle v2).
def load_validation_features(predictor):
    """Dùng đúng feature builder đã lưu; không huấn luyện lại khi xuất báo cáo."""
    from .experiments import load_retrospective_study_data
    if predictor.bundle.get("bundle_format_version") == 2 or "feature_builder" in predictor.bundle:
        _, _, _, _, raw, target, labels, metadata, _, _ = load_retrospective_study_data(enriched=True)
        return predictor.feature_builder.transform(raw), target, labels, metadata
    _, _, _, _, features, target, labels, metadata, _ = load_retrospective_study_data()
    return features, target, labels, metadata


# Xuất báo cáo JSON, bảng sai số CSV và biểu đồ đánh giá hồi quy doanh thu trên validation kèm xác
# minh vân tay dữ liệu.
def write_revenue_validation_report(output_dir=None, bundle_path=None, *, overwrite=False):
    """Lưu bảng, tổng hợp và biểu đồ validation; không đọc test hoặc ghi đè trừ khi overwrite=True.

    Hai dấu vân tay dữ liệu được so với bundle. Chúng không bao gồm toàn bộ
    các file định danh/handoff, nên báo cáo vẫn cần được coi là hồi cứu.
    """
    import hashlib
    import json
    from pathlib import Path

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from . import config, data_checks
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor, DEFAULT_BUNDLE

    output_dir = Path(output_dir) if output_dir is not None else (
        Path(__file__).resolve().parent / "artifacts" / "revenue_validation"
    )
    if output_dir.exists() and not overwrite:
        raise FileExistsError(f"Thu muc da ton tai, khong ghi de: {output_dir}")
    config.resolve_inputs()
    predictor = BoxOfficePredictor(bundle_path)
    bundle_data = predictor.bundle.get("data", {})
    if (bundle_data.get("train_end_year") != config.TRAIN_END_YEAR
            or bundle_data.get("validation_end_year") != config.VALIDATION_END_YEAR):
        raise ValueError("Moc chia hien tai khac bundle; khong the doi chieu validation.")
    paths = {
        "p03_analysis": config.P03_PATH,
        "p02_candidate_features": config.P02_RUN / "features" / "p04_candidate_features.parquet",
    }
    for name, path in paths.items():
        digest = hashlib.sha256()
        with path.open("rb") as file:
            for chunk in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != bundle_data.get(name, {}).get("sha256"):
            raise ValueError(f"Du lieu {name} khac ban huan luyen bundle.")

    data_checks.verify_identity_inputs(bundle_data, config.INPUT_ROOT)

    features, target, _, metadata = load_validation_features(predictor)
    table = revenue_error_table(predictor, features, target, metadata)
    response, profile = budget_response_example(predictor)
    summary = {
        "split": "validation",
        "mode": "retrospective",
        "overall": summarize_revenue_errors(table),
        "by_budget": {str(group): summarize_revenue_errors(rows)
                      for group, rows in table.groupby("budget_group", sort=True)},
        "by_year": {str(int(year)): summarize_revenue_errors(rows)
                    for year, rows in table.groupby("year", sort=True)},
        "budget_response_example": {
            "profile": profile,
            "budget_usd_min": float(response["budget_usd"].min()),
            "budget_usd_max": float(response["budget_usd"].max()),
            "points": int(len(response)),
            "interpretation": "Hypothetical model response, not a causal effect; profile was set independently of validation results.",
        },
        "notes": [
            "Validation has been inspected repeatedly; this is not an independent evaluation.",
            "P02 features are not certified available before release.",
            ("Input fingerprints cover three identity inputs but not the entire handoff."
             if bundle_data.get("identity_inputs") else
             "Input fingerprints do not cover all handoff and identity files."),
            "Budget groups use nominal USD: <10m, 10m to <50m, and >=50m.",
        ],
    }

    # mkdir cho phép ghi đè nếu overwrite=True
    output_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_dir / "validation_predictions.csv", index=False, encoding="utf-8-sig")
    with (output_dir / "validation_summary.json").open("w" if overwrite else "x", encoding="utf-8") as file:
        json.dump(summary, file, ensure_ascii=False, indent=2, allow_nan=False)
    actual = table["actual_log_revenue"].to_numpy()
    predicted = np.log1p(table["predicted_revenue_usd"].to_numpy())
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].scatter(actual, predicted, alpha=0.45, s=14)
    limits = [min(actual.min(), predicted.min()), max(actual.max(), predicted.max())]
    axes[0].plot(limits, limits, color="black", linestyle="--", label="Dự đoán bằng thực tế")
    axes[0].set(xlabel="Log1p doanh thu thực tế", ylabel="Log1p doanh thu dự đoán", title="Thực tế và dự đoán")
    axes[0].legend()
    axes[1].scatter(actual, predicted - actual, alpha=0.45, s=14)
    axes[1].axhline(0, color="black", linestyle="--")
    axes[1].set(xlabel="Log1p doanh thu thực tế", ylabel="Dự đoán - thực tế (log1p)", title="Sai số theo doanh thu")
    fig.suptitle("P04 - Validation hồi cứu, thang log1p (chưa độc lập)")
    fig.tight_layout()
    fig.savefig(output_dir / "validation_revenue.png", dpi=300)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(response["budget_usd"] / 1_000_000, response["predicted_revenue_usd"] / 1_000_000)
    ax.set(xlabel="Ngân sách giả định (triệu USD)", ylabel="Doanh thu dự đoán (triệu USD)",
           title="Phản ứng của mô hình theo ngân sách")
    ax.text(0.02, 0.98,
            "Kịch bản giả định: 110 phút, tháng 6, 2 thể loại;\n"
            "10 diễn viên, 1 đạo diễn, 5 diễn viên chính;\n"
            "thiếu dữ liệu cạnh tranh. Không suy ra quan hệ nhân quả.",
            transform=ax.transAxes, va="top", fontsize=9,
            bbox={"facecolor": "white", "alpha": 0.85, "edgecolor": "none"})
    fig.tight_layout()
    fig.savefig(output_dir / "budget_response_example.png", dpi=300)
    plt.close(fig)
    print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
    print(f"Da luu bao cao: {output_dir}")
    return table, summary


# Phân tích tham số dòng lệnh và áp dụng cấu hình runtime cho CLI phân tích sai số doanh thu.
def parse_args(argv=None):
    import argparse
    from . import config

    parser = argparse.ArgumentParser(description="Danh gia sai so doanh thu tren validation hoi cuu.")
    parser.add_argument("--output-dir", help="Thu muc moi de luu bao cao; khong ghi de.")
    parser.add_argument("--bundle", help="Duong dan bundle do nhom tao, chi nap file tin cay.")
    config.add_runtime_arguments(parser)
    args = parser.parse_args(argv)
    config.configure_from_args(parser, args)
    return args


if __name__ == "__main__":
    args = parse_args()
    write_revenue_validation_report(args.output_dir, args.bundle)
