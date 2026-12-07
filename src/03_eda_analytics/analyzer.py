# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/analyzer.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Lớp MovieEDAAnalyzer đóng gói toàn bộ quy trình phân tích EDA theo
#            hướng đối tượng, tổng hợp và xuất kết quả thống kê ra tệp JSON.
# ==============================================================================
"""
P03 - MovieEDAAnalyzer: OOP wrapper cho toàn bộ pipeline phân tích EDA.

Lớp này tổ chức các bước phân tích dưới dạng phương thức, giúp tái sử dụng
và mở rộng linh hoạt. Mỗi phương thức trả về dict kết quả và lưu vào self.results.
"""
import json
import numpy as np
import pandas as pd
from scipy import stats

from config import FINDINGS_PATH, OUTPUT_DIR, SILVER_DIR, apply_style
from data_loader import load_all, load_main
from stats_utils import (compare_groups, compare_two, design_matrix, fit_powerlaw,
                         gini, lorenz, ols, pairwise_welch)


class MovieEDAAnalyzer:
    """Phân tích khám phá dữ liệu phim theo phương pháp khoa học dữ liệu."""

    # Khởi tạo đối tượng phân tích EDA với tùy chọn dựng lại bảng dữ liệu và kho lưu kết quả rỗng.
    def __init__(self, rebuild=False):
        self._rebuild = rebuild
        self.df_all = None
        self.df = None
        self.results = {}

    # Nạp toàn bộ bảng phân tích, tách riêng cohort archive và lưu thống kê tổng quan mẫu dữ liệu.
    def load_data(self):
        """Nạp bảng phân tích và tách cohort archive."""
        self.df_all = load_all(rebuild=self._rebuild)
        self.df = self.df_all[self.df_all["cohort"] == "archive"].reset_index(drop=True)
        self.results["data"] = {
            "n_all": int(len(self.df_all)),
            "n_archive": int(len(self.df)),
            "n_recent": int(len(self.df_all) - len(self.df)),
            "year_range": [int(self.df["year"].min()), int(self.df["year"].max())],
        }
        return self.results["data"]

    # Tính thống kê mô tả, độ lệch, độ nhọn, hệ số Gini doanh thu, tỷ lệ lỗ và tỷ lệ phim bom tấn.
    def compute_financial_distributions(self):
        """Thống kê mô tả phân phối tài chính: revenue, budget, ROI, profit."""
        fin = self.df
        out = {}
        for col in ["revenue_real", "budget_real", "roi", "profit"]:
            s = fin[col].dropna()
            out[col] = {
                "mean": float(s.mean()), "median": float(s.median()), "std": float(s.std()),
                "skew": float(s.skew()), "kurtosis": float(s.kurtosis()),
                "min": float(s.min()), "max": float(s.max()),
                "q25": float(s.quantile(0.25)), "q75": float(s.quantile(0.75)),
            }
        out["gini_revenue"] = float(gini(fin["revenue_real"].dropna().values))
        out["pct_loss"] = float((fin["roi"] < 0).mean())
        out["pct_blockbuster"] = float(fin["is_blockbuster"].mean())
        self.results["distributions"] = out
        return out

    # Tính ma trận tương quan Pearson, Spearman và ma trận hiệp phương sai giữa các chỉ số tài chính và đánh giá.
    def compute_correlation_and_covariance(self, cols=None):
        """
        Trích xuất ma trận tương quan (Pearson & Spearman) và ma trận hiệp phương sai.
        Đặc tả dòng 552 KeHoach_BTL_IT4930_Nhom.tex.
        """
        if cols is None:
            cols = ["budget_real", "revenue_real", "log_budget", "log_revenue",
                    "roi", "runtime_min", "imdb_score", "imdb_votes_k"]
        sub = self.df[cols].dropna()
        pearson_mat = sub.corr(method="pearson").to_dict()
        spearman_mat = sub.corr(method="spearman").to_dict()
        cov_mat = sub.cov().to_dict()
        
        self.results["correlation_covariance"] = {
            "columns": cols,
            "n_obs": int(len(sub)),
            "pearson_correlation": pearson_mat,
            "spearman_correlation": spearman_mat,
            "covariance_matrix": cov_mat,
        }
        return self.results["correlation_covariance"]

    # Ước lượng và lưu các tham số phân phối luật lũy thừa (Clauset 2009) cho cột tài chính được chọn.
    def test_powerlaw(self, col="revenue_real", min_tail=50, grid=400):
        """Kiểm định phân phối lũy thừa (Clauset 2009) trên cột chỉ định."""
        x = self.df[col].dropna().values
        fit = fit_powerlaw(x, min_tail=min_tail, grid=grid)
        self.results["powerlaw"] = {
            "column": col, "alpha": float(fit["alpha"]), "alpha_se": float(fit["alpha_se"]),
            "xmin": float(fit["xmin"]), "n_tail": int(fit["n_tail"]),
            "tail_share": float(fit["tail_share"]), "ks_D": float(fit["ks_D"]),
        }
        return self.results["powerlaw"]

    # Kiểm định khác biệt doanh thu giữa các thể loại chính bằng ANOVA/Kruskal-Wallis và hậu nghiệm Welch hoặc Tukey HSD.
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
                    sig_pairs.append((g1, g2, float(posthoc.iloc[i, j])))
        self.results["genre_anova"] = {
            **cg, "top_genres": top_genres, "posthoc_method": method,
            "posthoc_significant_pairs": sig_pairs,
        }
        return self.results["genre_anova"]

    # So sánh doanh thu theo ba mùa phát hành (Summer, Holiday, Other) và kiểm định đối chiếu từng mùa cao điểm với mùa thường.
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
            "summer_vs_other": {"diff": float(summer_vs_other["diff"]),
                                "welch_p": float(summer_vs_other["welch_p"]),
                                "cohen_d": float(summer_vs_other["cohen_d"])},
            "holiday_vs_other": {"diff": float(holiday_vs_other["diff"]),
                                 "welch_p": float(holiday_vs_other["welch_p"]),
                                 "cohen_d": float(holiday_vs_other["cohen_d"])},
        }
        return self.results["seasonality"]

    # Phân tích nghịch lý kinh phí - ROI qua 10 nhóm thập phân vị, kiểm định Chi-square tỷ lệ lỗ và Levene phương sai.
    def analyze_budget_paradox(self):
        """Phân tích nghịch lý kinh phí - ROI (Deciles, tỷ lệ lỗ, U-shape)."""
        fin = self.df.copy()
        fin["decile"] = pd.qcut(fin["budget_real"], 10, labels=False)
        d = fin.groupby("decile").agg(
            n=("roi", "size"), med_roi=("roi", "median"), mean_roi=("roi", "mean"),
            p_loss=("is_loss", "mean"), p_hit=("is_hit_5x", "mean")
        )
        chi = stats.chi2_contingency(pd.crosstab(fin["decile"], fin["is_loss"]))
        lev = stats.levene(*[g["log_multiple"] for _, g in fin.groupby("decile")], center="median")
        
        self.results["budget_paradox"] = {
            "deciles_summary": d.to_dict(orient="index"),
            "chi2_p": float(chi.pvalue),
            "levene_p": float(lev.pvalue),
            "low_budget_median_roi": float(d.loc[0, "med_roi"]),
            "high_budget_median_roi": float(d.loc[9, "med_roi"]),
            "mid_budget_median_roi": float(d.loc[5, "med_roi"]),
        }
        return self.results["budget_paradox"]

    # Kiểm định sự khác biệt log doanh thu giữa phim đoạt giải Oscar và phim không đoạt giải bằng Welch t-test và Mann-Whitney U.
    def test_oscar_hypothesis(self):
        """Kiểm định giả thuyết Oscar: Welch t-test & Mann-Whitney U trên log revenue."""
        fin = self.df
        osc = fin[fin["is_oscar_winner"]]
        non = fin[~fin["is_oscar_winner"]]
        raw = compare_two(osc["log_revenue"], non["log_revenue"])
        self.results["hypothesis_oscar"] = {
            "n_oscar": int(len(osc)),
            "n_non_oscar": int(len(non)),
            "welch_p": float(raw["welch_p"]),
            "mw_p": float(raw["mw_p"]),
            "cohen_d": float(raw["cohen_d"]),
            "geometric_mean_ratio": float(np.exp(raw["diff"])),
        }
        return self.results["hypothesis_oscar"]

    # Ước lượng hồi quy OLS đa biến giải thích log doanh thu theo kinh phí, thời lượng, điểm IMDb, thể loại, mùa và MPAA.
    def analyze_revenue_drivers(self):
        """Hồi quy OLS đa biến giải thích doanh thu (log_revenue ~ log_budget + runtime + ...)."""
        model_df = self.df.dropna(subset=["log_budget", "runtime_min", "imdb_score", "imdb_votes_k", "season", "mpaa"]).copy()
        model_df["genre_grp"] = np.where(model_df.groupby("genre")["genre"].transform("size") >= 30, model_df["genre"], "Other")
        baselines = {"genre_grp": "Comedy", "season": "Other", "mpaa": "R"}
        X = design_matrix(model_df, ["log_budget", "runtime_min", "imdb_score", "imdb_votes_k"],
                          ["genre_grp", "season", "mpaa"], baselines)
        res = ols(model_df["log_revenue"], X)
        self.results["revenue_drivers"] = {
            "r2": float(res["r2"]),
            "adj_r2": float(res["adj_r2"]),
            "n_obs": int(res["n"]),
            "k_vars": int(res["k"]),
            "budget_elasticity": float(res["table"].loc["log_budget", "coef"]),
            "budget_elasticity_se": float(res["table"].loc["log_budget", "se_hc3"]),
        }
        return self.results["revenue_drivers"]

    # Gọi mô-đun 15_franchise_and_critics để tính thống kê động học thương hiệu phim và chênh lệch giới phê bình - khán giả.
    def analyze_franchise_and_critics(self):
        """Động học vũ trụ điện ảnh & bóc trần nghịch lý phê bình."""
        import importlib
        _fc = importlib.import_module("15_franchise_and_critics")
        f1 = _fc.analyze_franchise_dynamics(self.df_all)
        f2 = _fc.analyze_critics_vs_audience(self.df_all)
        self.results["franchise_and_critics"] = {**f1, **f2}
        return self.results["franchise_and_critics"]

    # Xuất toàn bộ từ điển kết quả phân tích ra tệp JSON và đồng bộ các khóa tắt sang p03_key_findings.json.
    def export_findings_report(self, path=None):
        """Xuất toàn bộ kết quả phân tích ra JSON."""
        path = path or (OUTPUT_DIR / "p03_analyzer_findings.json")
        path.write_text(
            json.dumps(self.results, ensure_ascii=False, indent=2, default=_json_default),
            encoding="utf-8",
        )
        # Đồng thời đồng bộ các alias tiện ích sang p03_key_findings.json
        self._sync_key_findings_aliases()
        return str(path)

    # Bổ sung các khóa alias cấp cao (alpha, summer_vs_other, holiday_vs_other) vào p03_key_findings.json cho các phân hệ sau.
    def _sync_key_findings_aliases(self):
        """Bổ sung các khóa tắt cấp cao trong p03_key_findings.json cho P04/P10."""
        if not FINDINGS_PATH.exists():
            return
        try:
            d = json.loads(FINDINGS_PATH.read_text(encoding="utf-8"))
            if "11_powerlaw" in d:
                if "revenue_multiple" in d["11_powerlaw"]:
                    d["11_powerlaw"]["alpha"] = d["11_powerlaw"]["revenue_multiple"]["alpha"]
                elif "revenue_real" in d["11_powerlaw"]:
                    d["11_powerlaw"]["alpha"] = d["11_powerlaw"]["revenue_real"]["alpha"]
            if "09_season" in d and "tests_vs_other" in d["09_season"]:
                tvo = d["09_season"]["tests_vs_other"]
                for k, v in tvo.items():
                    if "Hè" in k and "Revenue" in k and "Budget" not in k:
                        d["09_season"]["summer_vs_other"] = v
                    elif "Lễ" in k and "Revenue" in k and "Budget" not in k:
                        d["09_season"]["holiday_vs_other"] = v
            FINDINGS_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
        except Exception as e:
            print(f"Warning: could not sync key findings aliases: {e}")

    # Thực thi tuần tự toàn bộ các bước phân tích thống kê của MovieEDAAnalyzer và xuất báo cáo JSON.
    def run_full_pipeline(self):
        """Chạy tuần tự toàn bộ phân tích và xuất báo cáo."""
        apply_style()
        self.load_data()
        self.compute_financial_distributions()
        self.compute_correlation_and_covariance()
        self.test_powerlaw()
        self.run_genre_anova()
        self.analyze_seasonality()
        self.analyze_budget_paradox()
        self.test_oscar_hypothesis()
        self.analyze_revenue_drivers()
        self.analyze_franchise_and_critics()
        report_path = self.export_findings_report()
        return report_path


# Chuyển đổi các kiểu dữ liệu NumPy sang kiểu nguyên thủy Python khi tuần tự hóa JSON.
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
