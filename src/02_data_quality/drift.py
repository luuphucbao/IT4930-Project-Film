# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/drift.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : So sánh phân phối các biến số tài chính và thuộc tính phim giữa
#            hai nhóm thập niên (1980–1989 và 1990–2001) bằng KS (hiệu chỉnh
#            BH-FDR), Wasserstein, PSI và tích hợp báo cáo trôi đánh giá.
# ==============================================================================

"""Reproducible release-cohort comparison; no claim of causal/concept drift.

KS and Wasserstein use SciPy's public functions; PSI keeps reference-defined
bins. Explicit metrics are separate from Evidently's automatic preset methods.
"""

from __future__ import annotations

import html
import importlib.metadata
import importlib.util
import math
import os
from pathlib import Path

os.environ.setdefault("DO_NOT_TRACK", "1")

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp, wasserstein_distance

from .runtime import write_json


# Chuyển chuỗi giá trị sang mảng số thực và lọc giữ lại các phần tử hữu hạn.
def finite_values(values) -> np.ndarray:
    array = np.asarray(values, dtype=float)
    return array[np.isfinite(array)]


# Tính chỉ số ổn định quần thể (PSI) theo các khoảng phân vị xác định từ tập
# tham chiếu, giữ hai đuôi vô cực và làm mượt giả đếm Jeffreys 0.5.
def population_stability_index(reference, current, max_bins: int = 10) -> dict:
    """Quantile bins, reference-only edges, outer tails, Jeffreys smoothing."""
    reference = finite_values(reference)
    current = finite_values(current)
    if not len(reference) or not len(current):
        return {"status": "NOT_AVAILABLE", "reason": "No finite values in one cohort."}
    bins = min(max_bins, len(reference) // 5)
    while bins >= 2:
        cuts = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)[1:-1]))
        # Inner edges equal to an extreme give empty reference tail bins.
        cuts = cuts[(cuts > reference.min()) & (cuts < reference.max())]
        edges = np.r_[-np.inf, cuts, np.inf]
        ref_counts = np.histogram(reference, bins=edges)[0]
        if len(ref_counts) >= 2 and ref_counts.min() >= 5:
            break
        bins -= 1
    else:
        return {"status": "NOT_AVAILABLE", "reason": "Reference constant/tied or too sparse for at least two bins with count >=5."}
    cur_counts = np.histogram(current, bins=edges)[0]
    p = (ref_counts + 0.5) / (len(reference) + 0.5 * len(ref_counts))
    q = (cur_counts + 0.5) / (len(current) + 0.5 * len(cur_counts))
    psi = float(np.sum((q - p) * np.log(q / p)))
    return {"status": "PASS", "value": psi, "edges": [None if not math.isfinite(float(edge)) else float(edge) for edge in edges], "outer_edges": "negative/positive infinity", "reference_counts": ref_counts.tolist(), "current_counts": cur_counts.tolist(), "pseudocount": 0.5, "threshold": 0.2, "threshold_is": "pilot diagnostic heuristic, not proof of a data error", "warning": psi >= 0.2}


# Hiệu chỉnh giá trị p kiểm định bội theo phương pháp Benjamini-Hochberg (FDR).
def bh_adjust(pvalues: list[float]) -> list[float]:
    """Benjamini-Hochberg adjusted p-values, only valid KS tests enter here."""
    if not pvalues:
        return []
    values = np.asarray(pvalues, dtype=float)
    if not np.isfinite(values).all() or ((values < 0) | (values > 1)).any():
        raise ValueError("P-values must be finite within [0,1].")
    order = np.argsort(values, kind="stable")
    adjusted = np.minimum.accumulate((values[order] * len(values) / np.arange(1, len(values) + 1))[::-1])[::-1]
    result = np.empty(len(values))
    result[order] = np.minimum(adjusted, 1)
    return result.tolist()


# So sánh phân phối một biến số giữa hai nhóm phim bằng thống kê KS hai mẫu,
# khoảng cách Wasserstein (thô và chuẩn hóa theo IQR) cùng chỉ số PSI.
def compare_numeric(reference, current, min_samples: int = 100) -> dict:
    raw_ref, raw_cur = np.asarray(reference, dtype=float), np.asarray(current, dtype=float)
    ref, cur = finite_values(raw_ref), finite_values(raw_cur)
    result = {"reference_rows": len(raw_ref), "current_rows": len(raw_cur), "reference_valid": len(ref), "current_valid": len(cur), "reference_missing_or_nonfinite": int(len(raw_ref) - len(ref)), "current_missing_or_nonfinite": int(len(raw_cur) - len(cur))}
    if min(len(ref), len(cur)) < min_samples:
        return {**result, "status": "NOT_RUN", "reason": f"Each cohort needs at least {min_samples} finite values."}
    ks = ks_2samp(ref, cur, alternative="two-sided", method="auto")
    distance = float(wasserstein_distance(ref, cur))
    iqr = float(np.quantile(ref, 0.75) - np.quantile(ref, 0.25))
    return {**result, "status": "PASS", "ks_D": float(ks.statistic), "ks_pvalue": float(ks.pvalue), "wasserstein_raw": distance, "wasserstein_reference_IQR": distance / iqr if iqr > 0 else None, "reference_IQR": iqr, "psi": population_stability_index(ref, cur), "limitations": ["Values are retrospective movie cohorts, not repeated measurements of one population.", "Ties and non-independent films limit interpretation of nominal KS p-values."]}


# [P02-COHORT-DRIFT] Kiểm định trôi dữ liệu tài chính/thuộc tính giữa các thập niên (KS + BH-FDR, Wasserstein, PSI)
class MovieDriftMonitor:
    # Khởi tạo bộ theo dõi trôi phân phối nhóm phim với kết nối DuckDB, thư mục
    # đích, mã ảnh chụp nguồn và ngưỡng cỡ mẫu tối thiểu.
    def __init__(self, connection, output_dir: Path, snapshot_id: str, min_samples: int = 100):
        self.connection = connection
        self.output_dir = Path(output_dir) / "drift"
        self.snapshot_id = snapshot_id
        self.min_samples = min_samples

    # Trích xuất hai nhóm phim Kaggle tin cậy, tính bộ chỉ số trôi, chạy kiểm tra
    # trôi đánh giá MovieLens và xuất các tệp manifest, JSON và HTML báo cáo.
    def run(self) -> dict:
        self.output_dir.mkdir(parents=True, exist_ok=False)
        # Coverage inspection found TMDB movies ONLY in 2026 and Kaggle ONLY
        # in 1980..2001. Preserve the planned 2020 comparison as NOT_RUN and
        # explicitly publish a different, feasible same-source comparison.
        sql = """SELECT m.movie_key, k.year AS release_year,
              CASE WHEN k.budget>0 AND isfinite(k.budget) THEN k.budget END AS budget,
              CASE WHEN k.gross>0 AND isfinite(k.gross) THEN k.gross END AS revenue,
              CASE WHEN k.runtime>0 THEN k.runtime END AS runtime,
              CASE WHEN k.score BETWEEN 0 AND 10 AND isfinite(k.score) THEN k.score END AS score,
              CASE WHEN k.budget>0 AND isfinite(k.budget) THEN ln(1+k.budget) END AS budget_log1p,
              CASE WHEN k.gross>0 AND isfinite(k.gross) THEN ln(1+k.gross) END AS revenue_log1p
            FROM _p02_trusted_kaggle k JOIN dim_movie m ON k.tmdb_id=m.movie_key
            WHERE k.year BETWEEN 1980 AND 2001 ORDER BY m.movie_key"""
        frame = self.connection.execute(sql).df()
        if frame["movie_key"].duplicated().any():
            raise ValueError("Drift movie population has duplicate keys.")
        cohorts = {"reference": frame[frame.release_year < 1990], "current": frame[frame.release_year >= 1990]}
        columns = ["budget", "revenue", "runtime", "score", "budget_log1p", "revenue_log1p"]
        for name, cohort in cohorts.items():
            write_json(self.output_dir / f"{name}_manifest.json", {"source_snapshot_id": self.snapshot_id, "unit": "one trusted Kaggle movie", "cohort": name, "filter": "1980 <= release_year < 1990" if name == "reference" else "1990 <= release_year <= 2001", "shared_filter": "Strict normalized title/year identity; Kaggle only; year precision is sufficient for these cohorts, not exact release time.", "sql": sql, "rows": len(cohort), "sampling": "All eligible movie rows; no sampling, stable key order.", "movie_keys": cohort.movie_key.tolist()})
        metrics = {column: compare_numeric(cohorts["reference"][column], cohorts["current"][column], self.min_samples) for column in columns}
        eligible = [name for name, result in metrics.items() if result["status"] == "PASS"]
        adjusted = bh_adjust([metrics[name]["ks_pvalue"] for name in eligible])
        for name, pvalue in zip(eligible, adjusted):
            metrics[name]["ks_pvalue_BH"] = pvalue
            metrics[name]["ks_warning_FDR_0_05"] = pvalue < 0.05
        planned_coverage = self.connection.execute("SELECT catalog_source, min(release_year), max(release_year), count(*) FROM dim_movie GROUP BY catalog_source ORDER BY catalog_source").fetchall()
        from .rating_drift import RatingEventDriftMonitor
        ratings_result = RatingEventDriftMonitor(self.connection, self.output_dir.parent, self.snapshot_id, self.min_samples).run()
        try:
            evidently_version = importlib.metadata.version("evidently") if importlib.util.find_spec("evidently") else None
        except importlib.metadata.PackageNotFoundError:
            evidently_version = None
        report = {"status": "WARN" if any(result.get("ks_warning_FDR_0_05") or result.get("psi", {}).get("warning") for result in metrics.values()) else "PASS", "comparison_kind": "1980s versus 1990..2001 trusted Kaggle movie cohorts from one snapshot", "scope": "Not concept drift, not streaming causality, not evidence of model performance degradation.", "planned_2020_comparison": {"financial_basis": "Movie release-year cohorts from common-source finance; not MovieLens rating event time", "status": "NOT_RUN", "reason": "TMDB supplied cohort contains only 2026; supplied Kaggle contains only 1980..2001. No common-source financial population spanning 2020.", "observed_gold_cohort_year_ranges": planned_coverage, "policy": "Cutoff adaptation is explicit; no invented post-2020 records."}, "source_snapshot_id": self.snapshot_id, "metrics": metrics, "eligible_KS_tests": eligible, "multiple_comparison": "Benjamini-Hochberg FDR alpha=0.05, including both raw/log financial representations (dependent tests).", "financial_unit": "Nominal source USD, no inflation or FX adjustment.", "ratings_2020_comparison": ratings_result, "evidently_version": evidently_version, "evidently_status": "NOT_RUN"}
        if eligible and evidently_version is not None:
            from evidently import DataDefinition, Dataset, Report
            from evidently.presets import DataDriftPreset
            definition = DataDefinition(numerical_columns=eligible)
            reference = Dataset.from_pandas(cohorts["reference"][eligible], data_definition=definition)
            current = Dataset.from_pandas(cohorts["current"][eligible], data_definition=definition)
            preset = Report([DataDriftPreset(columns=eligible)])
            result = preset.run(reference_data=reference, current_data=current)
            result.save_html(str(self.output_dir / "evidently_report.html"))
            report["evidently_status"] = "PASS"
            report["evidently_scope"] = "Default preset methods are automatically selected. Explicit KS/PSI/Wasserstein results are in summary.json/report.html, not inferred from the preset."
        else:
            report["status"] = "WARN"
            report["evidently_reason"] = "Evidently metadata unavailable." if evidently_version is None else "No feature meets minimum finite cohort size."
        if ratings_result["status"] != "PASS":
            report["status"] = "WARN"
        write_json(self.output_dir / "summary.json", report)
        rows = []
        for name, result in metrics.items():
            rows.append(f"<tr><td>{html.escape(name)}</td><td>{result['status']}</td><td>{result['reference_valid']}</td><td>{result['current_valid']}</td><td>{result.get('ks_D', '—')}</td><td>{result.get('ks_pvalue_BH', '—')}</td><td>{result.get('psi', {}).get('value', '—')}</td><td>{result.get('wasserstein_raw', '—')}</td></tr>")
        evidently_link = "<a href='evidently_report.html'>Evidently report với preset tự chọn method</a>" if report["evidently_status"] == "PASS" else "Evidently NOT_RUN: xem lý do trong summary.json."
        document = "<!doctype html><html lang='vi'><meta charset='utf-8'><title>P02 — So sánh cohort</title><style>body{font:16px system-ui;max-width:1200px;margin:32px auto;padding:16px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:8px}</style><h1>P02 — So sánh phân phối cohort phim</h1><p>Thiết kế TÀI CHÍNH theo năm phát hành phim trước/sau 2020: NOT_RUN vì nguồn không đủ coverage. Thiết kế khả dụng đã công bố: Kaggle 1980–1989 so với 1990–2001, chỉ nhận mapping đúng năm/tên phim. Không chứng minh concept drift hay tác động của streaming. Tài chính là USD nominal, không hiệu chỉnh lạm phát.</p><p>NULL/nonfinite được báo riêng trong summary.json. PSI bins cố định từ reference; KS p-values điều chỉnh BH. Ngưỡng là policy pilot.</p><table><tr><th>Biến</th><th>Status</th><th>n ref</th><th>n cur</th><th>KS D</th><th>p BH</th><th>PSI</th><th>Wasserstein</th></tr>" + "".join(rows) + "</table><h2>MovieLens rating theo thời gian sự kiện UTC</h2><p>2015–2019 so với 2020–2023 (khoảng UTC kết thúc tại 2024-01-01, dữ liệu thực tế có thể kết thúc sớm hơn). Status: " + html.escape(ratings_result["status"]) + " · <a href='ratings/report.html'>Báo cáo rating: histogram toàn bộ và mẫu giới hạn</a> · <a href='ratings/summary.json'>Rating metrics và provenance</a></p><p>" + evidently_link + " · <a href='summary.json'>Metric config, missingness và giới hạn</a></p></html>"
        (self.output_dir / "report.html").write_text(document, encoding="utf-8")
        return {"status": report["status"], "scope": report["scope"], "ratings_2020_comparison": ratings_result, "eligible_features": len(eligible), "evidently_status": report["evidently_status"], "summary": "drift/summary.json", "report": "drift/report.html"}
