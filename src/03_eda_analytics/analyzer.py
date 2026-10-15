"""
P03 - MovieEDAAnalyzer: OOP wrapper cho toàn bộ pipeline phân tích EDA.

Lớp này tổ chức các bước phân tích dưới dạng phương thức, giúp tái sử dụng
và mở rộng linh hoạt. Mỗi phương thức trả về dict kết quả và lưu vào self.results.
"""
import json
import numpy as np
import pandas as pd
from scipy import stats

from config import FINDINGS_PATH, OUTPUT_DIR, apply_style
from data_loader import load_all, load_main
from stats_utils import (compare_groups, compare_two, design_matrix, fit_powerlaw,
                         gini, lorenz, ols, pairwise_welch)


class MovieEDAAnalyzer:
    """Phân tích khám phá dữ liệu phim theo phương pháp khoa học dữ liệu."""

    def __init__(self, rebuild=False):
        self._rebuild = rebuild
        self.df_all = None
        self.df = None
        self.results = {}

    def load_data(self):
        """Nạp bảng phân tích và tách cohort archive."""
        self.df_all = load_all(rebuild=self._rebuild)
        self.df = self.df_all[self.df_all["cohort"] == "archive"].reset_index(drop=True)
        self.results["data"] = {
            "n_all": len(self.df_all),
            "n_archive": len(self.df),
            "n_recent": len(self.df_all) - len(self.df),
            "year_range": [int(self.df["year"].min()), int(self.df["year"].max())],
        }
        return self.results["data"]

    def compute_financial_distributions(self):
        """Thống kê mô tả phân phối tài chính: revenue, budget, ROI, profit."""
        fin = self.df
        out = {}
        for col in ["revenue_real", "budget_real", "roi", "profit"]:
            s = fin[col].dropna()
            out[col] = {
                "mean": s.mean(), "median": s.median(), "std": s.std(),
                "skew": s.skew(), "kurtosis": s.kurtosis(),
                "min": s.min(), "max": s.max(), "q25": s.quantile(0.25), "q75": s.quantile(0.75),
            }
        out["gini_revenue"] = gini(fin["revenue_real"].dropna().values)
        out["pct_loss"] = (fin["roi"] < 0).mean()
        out["pct_blockbuster"] = fin["is_blockbuster"].mean()
        self.results["distributions"] = out
        return out

    def test_powerlaw(self, col="revenue_real", min_tail=50, grid=400):
        """Kiểm định phân phối lũy thừa (Clauset 2009) trên cột chỉ định."""
        x = self.df[col].dropna().values
        fit = fit_powerlaw(x, min_tail=min_tail, grid=grid)
        self.results["powerlaw"] = {
            "column": col, "alpha": fit["alpha"], "alpha_se": fit["alpha_se"],
            "xmin": fit["xmin"], "n_tail": fit["n_tail"],
            "tail_share": fit["tail_share"], "ks_D": fit["ks_D"],
        }
        return self.results["powerlaw"]

    def run_genre_anova(self, col="log_revenue", min_n=50):
        """ANOVA/Kruskal-Wallis theo thể loại chính, kèm post-hoc."""
        fin = self.df[self.df["genre"].notna()].copy()
        counts = fin["genre"].value_counts()
        top_genres = counts[counts >= min_n].index.tolist()
        sub = fin[fin["genre"].isin(top_genres)]
        groups = {g: sub.loc[sub["genre"] == g, col].values for g in top_genres}
        cg = compare_groups(groups)
        if cg["levene_p"] < 0.05:
            posthoc = pairwise_welch(groups)
            method = "Pairwise Welch t + BH"
        else:
            posthoc_res = stats.tukey_hsd(*[groups[g] for g in top_genres])
            posthoc = pd.DataFrame(posthoc_res.pvalue, index=top_genres, columns=top_genres)
            method = "Tukey HSD"
        sig_pairs = []
        for i, g1 in enumerate(top_genres):
            for j, g2 in enumerate(top_genres):
                if i < j and posthoc.iloc[i, j] < 0.05:
                    sig_pairs.append((g1, g2, posthoc.iloc[i, j]))
        self.results["genre_anova"] = {
            **cg, "top_genres": top_genres, "posthoc_method": method,
            "posthoc_significant_pairs": sig_pairs,
        }
        return self.results["genre_anova"]

    def analyze_seasonality(self, col="log_revenue"):
        """So sánh doanh thu theo mùa phát hành (Summer / Holiday / Other)."""
        fin = self.df[self.df["season"].notna()]
        groups = {s: fin.loc[fin["season"] == s, col].values
                  for s in ["Summer", "Holiday", "Other"]}
        cg = compare_groups(groups)
        summer_vs_other = compare_two(groups["Summer"], groups["Other"])
        holiday_vs_other = compare_two(groups["Holiday"], groups["Other"])
        self.results["seasonality"] = {
            **cg,
            "summer_vs_other": {"diff": summer_vs_other["diff"],
                                "welch_p": summer_vs_other["welch_p"],
                                "cohen_d": summer_vs_other["cohen_d"]},
            "holiday_vs_other": {"diff": holiday_vs_other["diff"],
                                 "welch_p": holiday_vs_other["welch_p"],
                                 "cohen_d": holiday_vs_other["cohen_d"]},
        }
        return self.results["seasonality"]

    def export_findings_report(self, path=None):
        """Xuất toàn bộ kết quả phân tích ra JSON."""
        path = path or (OUTPUT_DIR / "p03_analyzer_findings.json")
        path.write_text(
            json.dumps(self.results, ensure_ascii=False, indent=2, default=_json_default),
            encoding="utf-8",
        )
        return str(path)

    def run_full_pipeline(self):
        """Chạy tuần tự toàn bộ phân tích và xuất báo cáo."""
        apply_style()
        self.load_data()
        self.compute_financial_distributions()
        self.test_powerlaw()
        self.run_genre_anova()
        self.analyze_seasonality()
        report_path = self.export_findings_report()
        return report_path


def _json_default(obj):
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return str(obj)


if __name__ == "__main__":
    analyzer = MovieEDAAnalyzer(rebuild=False)
    path = analyzer.run_full_pipeline()
    print(f"Pipeline OOP hoàn tất. Kết quả: {path}")
    for section, data in analyzer.results.items():
        if isinstance(data, dict):
            print(f"\n[{section}]")
            for k, v in data.items():
                if not isinstance(v, (dict, list)):
                    print(f"  {k}: {v}")
