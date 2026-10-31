"""Đường dẫn mặc định và mốc năm của thực nghiệm P04."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
P03_PATH = PROJECT_ROOT / "src" / "03_eda_analytics" / "outputs" / "p03_analysis_table.parquet"
P02_RUN = (PROJECT_ROOT / "src" / "02_data_quality" / "artifacts" / "team-release-02"
           / "delivery-656d7637f5714ca081ff")
TRAIN_END_YEAR = 2001
VALIDATION_END_YEAR = 2009
TEST_END_YEAR = 2025
