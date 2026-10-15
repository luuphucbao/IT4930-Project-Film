# P03 — EDA Analytics & Power-Law Dynamics: Delivery Bundle

**Nguyễn Văn Phú Thái — MSSV: 20235214.** Phiên bản phân tích EDA trên 2,461 phim archive (1980–2001).

- [Bundle ZIP](p03-eda-analytics.zip): chứa toàn bộ figures, findings JSON, analysis table, audit report.
- [Checksum](p03-eda-analytics.zip.sha256.json).
- Source branch: `feature/p03-eda-analytics`.

## 1. Nội dung bundle

| Đường dẫn trong ZIP | Mô tả |
|---|---|
| `src/03_eda_analytics/outputs/figures/` | 20+ biểu đồ PNG (phân phối, tương quan, ANOVA, lũy thừa, hexbin, ...) |
| `src/03_eda_analytics/outputs/p03_key_findings.json` | Toàn bộ số liệu thống kê từ 13 script |
| `src/03_eda_analytics/outputs/p03_analysis_table.parquet` | Bảng phân tích 2,619 phim (Parquet) |
| `src/03_eda_analytics/outputs/p03_analysis_table.csv` | Bảng phân tích (CSV, UTF-8 BOM) |
| `src/03_eda_analytics/outputs/revenue_driver_coefficients.csv` | Hệ số hồi quy OLS HC3 |
| `docs/03_p03/P03_AUDIT_REPORT.md` | Báo cáo kiểm toán khoa học (1 CRITICAL, 5 HIGH đã sửa) |
| `docs/03_p03/P03_DATA_ISSUES.md` | 10 vấn đề dữ liệu phát hiện và cách xử lý |

## 2. Sử dụng từ repository root

```bash
# Kiểm tra checksum
python3 -c "
import hashlib, json
info = json.load(open('deliveries/p03/p03-eda-analytics.zip.sha256.json'))
h = hashlib.sha256(open('deliveries/p03/p03-eda-analytics.zip','rb').read()).hexdigest()
assert h == info['sha256'], 'Checksum mismatch!'
print('OK:', h)
"

# Giải nén
unzip deliveries/p03/p03-eda-analytics.zip -d /tmp/p03-verify

# Chạy lại pipeline (tùy chọn)
python src/03_eda_analytics/run_all.py        # procedural (13 scripts)
python src/03_eda_analytics/run_all.py --oop  # OOP MovieEDAAnalyzer
```

## 3. Kết quả chính

- **2,461 phim** archive 1980–2001 với budget >= $100K, điều chỉnh lạm phát CPI-U về USD 2001.
- Revenue tuân theo **luật lũy thừa** (alpha ~ 2.1, GoF p > 0.1 — Clauset 2009).
- Top-20% phim chiếm **86.2% tổng doanh thu** (Pareto mạnh), Gini ~ 0.73.
- **Nghịch lý kinh phí**: phim budget cao có revenue cao hơn nhưng ROI trung bình không cao hơn (Spearman budget–ROI ~ 0).
- Độ co giãn log-log revenue ~ budget^0.97 ≈ 1 → quy mô trung bình không đổi.

## 4. Giới hạn

- Chỉ phân tích cohort archive (1980–2001); cohort 2026 dùng đối chiếu nguồn.
- Budget bị heaping (85.6% là bội $1M) → ROI nên diễn giải ở mức "khoảng".
- 23 phim có thể bị ghép sai TMDB ID (đã kiểm robustness — kết luận không đổi).
- MovieLens ratings phân tích riêng trong `extra/e3_movielens_longtail.py`, không trộn vào pipeline chính vì khác grain (user-movie vs movie-level).
