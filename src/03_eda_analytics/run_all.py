# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/run_all.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Kịch bản điều phối chạy lại toàn bộ 15 bước phân tích EDA chính,
#            đồng bộ kết quả qua MovieEDAAnalyzer và tùy chọn chạy phân tích mở rộng.
# ==============================================================================
"""
P03 - Chạy lại toàn bộ phân tích: python src/03_eda_analytics/run_all.py
       Hoặc chạy pipeline OOP:     python src/03_eda_analytics/run_all.py --oop
       Kèm phân tích mở rộng:      python src/03_eda_analytics/run_all.py --with-extra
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
    "14_plotly_interactive", "15_franchise_and_critics",
]


# Điều phối thực thi pipeline P03 theo chế độ chuẩn, chế độ OOP (--oop) hoặc kèm phân tích mở rộng (--with-extra).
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

    # Đồng bộ findings bằng MovieEDAAnalyzer
    print(f"\n{'=' * 70}\nĐồng bộ MovieEDAAnalyzer findings\n{'=' * 70}")
    from analyzer import MovieEDAAnalyzer
    analyzer = MovieEDAAnalyzer(rebuild=False)
    analyzer.run_full_pipeline()

    if "--with-extra" in sys.argv:
        print(f"\n{'=' * 70}\nChạy phân tích mở rộng extra/run_extra.py\n{'=' * 70}")
        runpy.run_path(str(HERE / "extra" / "run_extra.py"), run_name="__main__")

    print(f"\nToàn bộ kết quả số đã xuất: {FINDINGS_PATH}")


if __name__ == "__main__":
    main()
