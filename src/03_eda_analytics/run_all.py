"""
P03 - Chạy lại toàn bộ phân tích: python src/03_eda_analytics/run_all.py
       Hoặc chạy pipeline OOP:     python src/03_eda_analytics/run_all.py --oop
"""
import runpy
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from config import FINDINGS_PATH  # noqa: E402
from data_loader import load_all  # noqa: E402

SCRIPTS = [
    "01_distribution", "02_roi_analysis", "03_time_trend", "04_group_compare", "05_relationships",
    "06_hypothesis", "07_genre_analysis", "08_pareto_summary", "09_season_analysis",
    "10_budget_paradox", "11_powerlaw", "12_revenue_drivers", "13_cross_source",
    "14_plotly_interactive",
]


def main():
    if "--oop" in sys.argv:
        from analyzer import MovieEDAAnalyzer
        analyzer = MovieEDAAnalyzer(rebuild=True)
        path = analyzer.run_full_pipeline()
        print(f"\nPipeline OOP hoàn tất. Kết quả: {path}")
        return

    FINDINGS_PATH.unlink(missing_ok=True)
    load_all(rebuild=True)
    for name in SCRIPTS:
        start = time.time()
        print(f"\n{'=' * 70}\n{name}\n{'=' * 70}")
        runpy.run_path(str(HERE / f"{name}.py"), run_name="__main__")
        print(f"({time.time() - start:.1f}s)")
    print(f"\nKết quả số: {FINDINGS_PATH}")


if __name__ == "__main__":
    main()
