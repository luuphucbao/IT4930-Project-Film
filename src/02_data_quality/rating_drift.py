# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/rating_drift.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Đo lường trôi phân phối sự kiện đánh giá MovieLens theo thời gian
#            UTC (2015–2019 so với 2020–2023) bằng biểu đồ tần suất cố định,
#            KS/Wasserstein/PSI và báo cáo Evidently trên mẫu giới hạn.
# ==============================================================================

"""Full MovieLens event histograms; bounded samples carry nominal inference only."""
from __future__ import annotations
import hashlib
import html
import importlib.metadata
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
from .runtime import write_json

VALUES = np.arange(.5, 5.01, .5)
COHORTS = {"reference": (1420070400, 1577836800), "current": (1577836800, 1704067200)}
VALID = "rating IS NOT NULL AND isfinite(rating) AND rating BETWEEN .5 AND 5 AND rating*2=floor(rating*2)"

# Tính các chỉ số KS, Wasserstein và PSI trên hai biểu đồ tần suất 10 mức điểm
# đánh giá (0.5 đến 5.0) có làm mượt giả đếm Jeffreys 0.5.
def fixed_histogram_metrics(reference, current):
    a, b = np.asarray(reference, dtype=float), np.asarray(current, dtype=float)
    if a.shape != (10,) or b.shape != (10,) or (a < 0).any() or (b < 0).any() or not np.isfinite(a).all() or not np.isfinite(b).all() or min(a.sum(), b.sum()) <= 0:
        raise ValueError("Ten finite nonnegative rating-bin counts with positive totals required")
    p, q = a/a.sum(), b/b.sum()
    cdf = np.cumsum(p-q)
    ps, qs = (a+.5)/(a.sum()+5), (b+.5)/(b.sum()+5)
    return {"ks_D_full": float(np.max(np.abs(cdf))), "wasserstein_full_rating_units": float(np.sum(np.abs(cdf[:-1]))*.5), "psi_fixed_bins_full": float(np.sum((qs-ps)*np.log(qs/ps))), "pseudocount": .5, "bin_values": VALUES.tolist(), "psi_warning_threshold": .2}

# [P02-RATING-DRIFT] Đo trôi phân phối toàn quần thể 32M đánh giá MovieLens (2015-2019 vs. 2020-2023) bằng KS/PSI
class RatingEventDriftMonitor:
    # Khởi tạo bộ theo dõi trôi sự kiện đánh giá với kết nối DuckDB, thư mục xuất
    # và giới hạn kích thước mẫu kiểm định.
    def __init__(self, connection, output_dir: Path, snapshot_id: str, min_samples=100, sample_rows=10000):
        self.connection=connection
        self.output_dir=Path(output_dir)/"drift"/"ratings"
        self.snapshot_id=snapshot_id
        self.min_samples=min_samples
        if not 1 <= sample_rows <= 10000: raise ValueError("sample_rows must be 1..10000")
        self.sample_rows=sample_rows

    # Chạy báo cáo DataDriftPreset của Evidently trên hai mẫu điểm đánh giá giới
    # hạn và xuất tệp HTML nếu thư viện khả dụng.
    def _evidently(self, reference, current):
        try:
            version=importlib.metadata.version("evidently")
        except importlib.metadata.PackageNotFoundError:
            return {"status":"NOT_RUN", "reason":"Evidently distribution metadata unavailable"}
        try:
            from evidently import DataDefinition, Dataset, Report
            from evidently.presets import DataDriftPreset
        except ModuleNotFoundError as exc:
            if exc.name != "evidently": raise
            return {"status":"NOT_RUN", "reason":"Evidently dependency unavailable", "version":version}
        definition=DataDefinition(numerical_columns=["rating"])
        report=Report([DataDriftPreset(columns=["rating"])])
        result=report.run(reference_data=Dataset.from_pandas(pd.DataFrame({"rating":reference}),data_definition=definition),current_data=Dataset.from_pandas(pd.DataFrame({"rating":current}),data_definition=definition))
        result.save_html(str(self.output_dir/"evidently_report.html"))
        return {"status":"PASS","version":version,"scope":"Bounded rating-only samples; preset automatic method differs from explicit full-population metrics"}

    # Tổng hợp histogram toàn quần thể và mẫu băm ổn định cho hai nhóm thời gian
    # đánh giá, tính chỉ số trôi và xuất manifest JSON cùng báo cáo HTML.
    def run(self):
        self.output_dir.mkdir(parents=True,exist_ok=False)
        present=self.connection.execute("SELECT count(*) FROM information_schema.tables WHERE table_name='silver_ratings'").fetchone()[0]
        report={"source_snapshot_id":self.snapshot_id,"status":"NOT_RUN","scope":"MovieLens event-time descriptive drift, not causal/concept drift or model degradation", "time_basis":"rating_timestamp epoch seconds; explicit UTC boundaries, rating_date ignored", "limitations":["Repeated users and movies violate independent-event inference; sample KS p-value is nominal.","Discrete ties, selection and unequal cohort durations affect interpretation.","No entity join: unmapped TMDB events remain included."]}
        samples={}; manifests={}
        if not present:
            report["reason"]="silver_ratings unavailable in fixture/runtime"
        else:
            coverage=self.connection.execute("SELECT count(*), count(*) FILTER(WHERE rating_timestamp IS NULL), min(rating_timestamp) FILTER(WHERE rating_timestamp BETWEEN 0 AND 253402300799), max(rating_timestamp) FILTER(WHERE rating_timestamp BETWEEN 0 AND 253402300799), strftime(to_timestamp(min(rating_timestamp) FILTER(WHERE rating_timestamp BETWEEN 0 AND 253402300799)) AT TIME ZONE 'UTC','%Y-%m-%dT%H:%M:%SZ'), strftime(to_timestamp(max(rating_timestamp) FILTER(WHERE rating_timestamp BETWEEN 0 AND 253402300799)) AT TIME ZONE 'UTC','%Y-%m-%dT%H:%M:%SZ') FROM silver_ratings").fetchone()
            report["source_event_coverage"]={"rows":coverage[0],"missing_epoch":coverage[1],"invalid_epoch":self.connection.execute("SELECT count(*) FROM silver_ratings WHERE rating_timestamp IS NOT NULL AND (rating_timestamp < 0 OR rating_timestamp > 253402300799)").fetchone()[0],"outside_requested_intervals":self.connection.execute("SELECT count(*) FROM silver_ratings WHERE rating_timestamp BETWEEN 0 AND 253402300799 AND (rating_timestamp < 1420070400 OR rating_timestamp >= 1704067200)").fetchone()[0],"earliest_epoch":coverage[2],"latest_epoch":coverage[3],"earliest_utc":coverage[4],"latest_utc":coverage[5]}
            for name,(start,end) in COHORTS.items():
                where=f"rating_timestamp >= {start} AND rating_timestamp < {end}"
                counts=self.connection.execute(f"SELECT count(*),count(*) FILTER(WHERE rating IS NULL),count(*) FILTER(WHERE rating IS NOT NULL AND NOT ({VALID})),count(*) FILTER(WHERE {VALID}),count(DISTINCT movielens_user_id),count(DISTINCT movielens_movie_id) FROM silver_ratings WHERE {where}").fetchone()
                hist=dict(self.connection.execute(f"SELECT rating,count(*) FROM silver_ratings WHERE {where} AND {VALID} GROUP BY rating").fetchall())
                histogram=[hist.get(float(v),0) for v in VALUES]
                # Full tuple order resolves hash collisions. Exact duplicate tuples are
                # exchangeable identical events and keep their multiplicity.
                rows=self.connection.execute(f"SELECT movielens_user_id,movielens_movie_id,rating_timestamp,rating FROM silver_ratings WHERE {where} AND {VALID} ORDER BY hash(movielens_user_id,movielens_movie_id,rating_timestamp,rating),movielens_user_id NULLS FIRST,movielens_movie_id NULLS FIRST,rating_timestamp,rating LIMIT {self.sample_rows}").fetchall()
                samples[name]=[r[3] for r in rows]
                signature=hashlib.sha256(repr(rows).encode()).hexdigest()
                manifests[name]={"source_snapshot_id":self.snapshot_id,"cohort":name,"filter_sql":where,"utc_interval":"2015-01-01 inclusive to 2020-01-01 exclusive" if name=="reference" else "2020-01-01 inclusive to 2024-01-01 exclusive","epoch_valid_events":counts[0],"rating_missing":counts[1],"rating_invalid_domain_or_nonfinite":counts[2],"rating_valid_events":counts[3],"distinct_users":counts[4],"distinct_movies":counts[5],"rating_histogram":histogram,"bin_values":VALUES.tolist(),"sample_rows":len(rows),"sample_signature_sha256":signature,"sampling":"DuckDB hash of user/movie/epoch/rating then full tuple order; duplicates exchangeable, multiplicity retained; stable within recorded DuckDB version", "duckdb_version":self.connection.execute("SELECT version()").fetchone()[0],"invalid_epoch_policy":"NULL or epoch outside 1970..9999 cannot be assigned to a cohort; reported globally; otherwise valid epochs outside requested interval excluded explicitly"}
                write_json(self.output_dir/f"{name}_manifest.json",manifests[name])
            report["cohorts"]=manifests
            if min(m["rating_valid_events"] for m in manifests.values()) < self.min_samples or min(map(len,samples.values())) < self.min_samples:
                report["reason"]=f"Each cohort/sample needs at least {self.min_samples} valid events"
            else:
                metrics=fixed_histogram_metrics(manifests["reference"]["rating_histogram"],manifests["current"]["rating_histogram"])
                ks=ks_2samp(samples["reference"],samples["current"],alternative="two-sided",method="auto")
                metrics.update({"ks_D_sample":float(ks.statistic),"ks_pvalue_sample_nominal":float(ks.pvalue),"sample_ref_rows":len(samples["reference"]),"sample_cur_rows":len(samples["current"]),"full_metrics_scope":"All valid cohort events, fixed 10 rating bins; no population p-value claimed"})
                report["metrics"]=metrics
                report["evidently"]=self._evidently(samples["reference"],samples["current"])
                report["status"]="WARN" if metrics["psi_fixed_bins_full"]>=.2 or ks.pvalue<.05 or report["evidently"]["status"]!="PASS" or coverage[1] or report["source_event_coverage"]["invalid_epoch"] or any(m["rating_missing"] or m["rating_invalid_domain_or_nonfinite"] for m in manifests.values()) else "PASS"
        if "evidently" not in report: report["evidently"]={"status":"NOT_RUN","reason":report.get("reason")}
        for name in COHORTS:
            if name not in manifests: write_json(self.output_dir/f"{name}_manifest.json",{"source_snapshot_id":self.snapshot_id,"status":"NOT_RUN","reason":report.get("reason")})
        write_json(self.output_dir/"summary.json",report)
        content=html.escape(__import__('json').dumps(report,ensure_ascii=False,indent=2))
        (self.output_dir/"report.html").write_text("<!doctype html><meta charset='utf-8'><title>MovieLens event-time drift</title><h1>MovieLens epoch UTC drift</h1><p>Full histogram metrics and bounded nominal sample inference. No raw user/movie event records are published.</p><pre>"+content+"</pre>",encoding="utf-8")
        return {"status":report["status"],"summary":"drift/ratings/summary.json","report":"drift/ratings/report.html","evidently_status":report["evidently"]["status"]}
