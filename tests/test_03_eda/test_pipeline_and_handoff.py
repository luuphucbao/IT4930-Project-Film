"""
P03 - Unit & Integration Tests: Pipeline, Lakehouse Cohorts, Handoff Contracts & Figures.
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
EDA_DIR = ROOT / "src" / "03_eda_analytics"
sys.path.insert(0, str(EDA_DIR))

from config import FIGURES_DIR, FINDINGS_PATH, ANALYSIS_TABLE_PATH  # noqa: E402
from data_loader import load_all, load_main, load_historical_all  # noqa: E402
from analyzer import MovieEDAAnalyzer  # noqa: E402


def test_build_analysis_table_cohorts_and_no_nan_real_financials():
    """Kiểm chứng 3 cohort, 0 giá trị NaN ở budget_real/revenue_real, đúng số lượng."""
    df = load_all()
    cohorts = set(df["cohort"].unique())
    assert cohorts == {"archive", "tmdb_historical", "recent_2026"}
    
    arch = df[df["cohort"] == "archive"]
    rec = df[df["cohort"] == "recent_2026"]
    tmdb_hist = df[df["cohort"] == "tmdb_historical"]
    
    assert len(arch) >= 2460
    assert set(rec["year"].unique()) == {2026}
    assert len(rec) == 158
    assert len(df) == 4208
    
    # 0 NaN ở tiền quy đổi thực tế
    assert df["budget_real"].isna().sum() == 0
    assert df["revenue_real"].isna().sum() == 0
    assert (df["budget_real"] > 0).all()
    assert (df["revenue_real"] > 0).all()


def test_archive_cohort_metadata_completeness():
    """Kiểm chứng độ phủ metadata trên tập chính archive đạt >= 99%."""
    arch = load_main()
    assert len(arch) >= 2460
    assert arch["genre"].notna().mean() >= 0.99
    assert arch["release_month"].notna().mean() >= 0.99
    assert arch["season"].notna().mean() >= 0.99
    assert arch["mpaa"].notna().mean() >= 0.99
    assert arch["runtime_min"].notna().mean() >= 0.99


def test_load_historical_all_scope():
    """Kiểm chứng hàm load_historical_all trả về toàn bộ phim lịch sử <= 2025."""
    hist = load_historical_all()
    assert hist["year"].max() <= 2025
    assert len(hist) == 4050
    assert set(hist["cohort"].unique()) == {"archive", "tmdb_historical"}


def test_movie_eda_analyzer_full_pipeline_and_covariance():
    """Kiểm chứng MovieEDAAnalyzer chạy trọn vẹn và trả về ma trận hiệp phương sai + tương quan."""
    analyzer = MovieEDAAnalyzer(rebuild=False)
    data = analyzer.load_data()
    assert data["n_archive"] >= 2460
    
    dist = analyzer.compute_financial_distributions()
    assert 0 < dist["gini_revenue"] < 1.0
    assert 0 < dist["pct_loss"] < 1.0
    
    cov_res = analyzer.compute_correlation_and_covariance()
    assert "covariance_matrix" in cov_res
    assert "pearson_correlation" in cov_res
    assert "spearman_correlation" in cov_res
    assert len(cov_res["columns"]) == 8
    
    for c in cov_res["columns"]:
        assert c in cov_res["covariance_matrix"]
        assert c in cov_res["pearson_correlation"]
        assert c in cov_res["spearman_correlation"]
        
    pl = analyzer.test_powerlaw()
    assert pl["alpha"] > 1.0
    
    ga = analyzer.run_genre_anova()
    assert ga["anova_p"] < 0.05
    
    sea = analyzer.analyze_seasonality()
    assert "summer_vs_other" in sea
    
    bp = analyzer.analyze_budget_paradox()
    assert "chi2_p" in bp
    
    osc = analyzer.test_oscar_hypothesis()
    assert osc["welch_p"] < 0.05
    
    rd = analyzer.analyze_revenue_drivers()
    assert rd["r2"] > 0.3
    
    fc = analyzer.analyze_franchise_and_critics()
    assert fc["franchise_vs_standalone_mannwhitney_p"] < 0.05


def test_readme_quick_consumption_snippets_work():
    """Đảm bảo đoạn mã tiêu thụ dữ liệu mẫu trong docs/03_p03/README.md chạy thành công 100%."""
    # Cách 1: Nạp bảng phân tích
    assert ANALYSIS_TABLE_PATH.exists()
    df = pd.read_parquet(ANALYSIS_TABLE_PATH)
    assert len(df) == 4208
    assert "revenue_real" in df.columns
    assert "budget_real" in df.columns
    
    # Cách 2: Nạp các chỉ số quan trọng
    assert FINDINGS_PATH.exists()
    key_findings = json.loads(FINDINGS_PATH.read_text(encoding="utf-8"))
    
    # Kiểm tra các khóa chính mà P04/P10 cần
    alpha = key_findings["11_powerlaw"]["alpha"]
    assert isinstance(alpha, (int, float)) and alpha > 0
    
    cohen_d = key_findings["09_season"]["summer_vs_other"]["cohen_d"]
    assert isinstance(cohen_d, (int, float))
    
    # Kiểm tra khóa insight franchise và critics mới
    assert "15_franchise_and_critics" in key_findings
    fc = key_findings["15_franchise_and_critics"]
    assert "franchise_rev_real_median" in fc
    assert "metascore_revenue_spearman_rho" in fc


def test_figures_exist_and_are_300_dpi():
    """Kiểm tra các biểu đồ cốt lõi tồn tại và đạt độ phân giải chuẩn 300 DPI."""
    core_figures = [
        "15_franchise_dynamics.png",
        "15_critic_vs_audience_paradox.png",
    ]
    for fn in core_figures:
        p = FIGURES_DIR / fn
        assert p.exists(), f"Thiếu biểu đồ {fn}"
        with Image.open(p) as img:
            dpi = img.info.get("dpi")
            assert dpi is not None, f"Không tìm thấy DPI metadata ở {fn}"
            assert dpi[0] >= 295 and dpi[1] >= 295, f"{fn} có DPI {dpi} < 300"


def test_critic_vs_audience_paradox_values():
    """Kiểm chứng bản chất nghịch lý phê bình: Metascore không tương quan, IMDb votes tương quan mạnh."""
    assert FINDINGS_PATH.exists()
    key_findings = json.loads(FINDINGS_PATH.read_text(encoding="utf-8"))
    fc = key_findings["15_franchise_and_critics"]
    
    rho_meta = fc["metascore_revenue_spearman_rho"]
    p_meta = fc["metascore_revenue_spearman_p"]
    rho_votes = fc["imdb_votes_revenue_spearman_rho"]
    
    # Metascore tương quan yếu với doanh thu (|rho| < 0.25)
    assert abs(rho_meta) < 0.25
    # IMDb votes tương quan mạnh với doanh thu (rho > 0.45)
    assert rho_votes > 0.45
