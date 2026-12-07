# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/run_extra.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Kịch bản điều phối chạy tuần tự toàn bộ 7 mô-đun phân tích mở rộng
#            (e1 đến e7) và tổng hợp kết quả vào extra_findings.json.
# ==============================================================================
"""
Chạy lại toàn bộ phân tích mở rộng: python src/03_eda_analytics/extra/run_extra.py  (~40 giây)
Cần bảng phân tích chính: chạy src/03_eda_analytics/run_all.py ít nhất một lần trước.
"""
import runpy
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from extra_config import EXTRA_FINDINGS  # noqa: E402

SCRIPTS = ["e1_portfolio_simulation", "e2_star_director_power", "e3_movielens_longtail",
           "e4_prediction_uncertainty", "e5_robustness", "e6_data_forensics", "e7_build_explorer"]


# Xóa tệp kết quả cũ và chạy lần lượt các kịch bản e1 đến e7 kèm đo thời gian thực thi.
def main():
    EXTRA_FINDINGS.unlink(missing_ok=True)
    for name in SCRIPTS:
        start = time.time()
        print(f"\n{'=' * 70}\n{name}\n{'=' * 70}")
        runpy.run_path(str(HERE / f"{name}.py"), run_name="__main__")
        print(f"({time.time() - start:.1f}s)")
    print(f"\nKết quả số: {EXTRA_FINDINGS}")


if __name__ == "__main__":
    main()
