# P03 — EDA Analytics & Power-Law Dynamics: Delivery Bundle

**Nguyễn Văn Phú Thái — MSSV: 20235214.** Phiên bản phân tích EDA trên 4.208 phim Lakehouse (2.588 phim archive 1980–2001, 1.462 phim tmdb_historical 1925–2025, 158 phim recent_2026).

- [Bundle ZIP](p03-eda-analytics.zip): chứa toàn bộ figures, findings JSON, analysis table, audit report.
- [Checksum](p03-eda-analytics.zip.sha256.json).
- Đóng gói từ `main` ngày 2026-12-06 (46 tệp, khớp output chạy lại 4.208 phim).

## 1. Nội dung bundle

| Đường dẫn trong ZIP | Mô tả |
|---|---|
| `src/03_eda_analytics/outputs/figures/` | 33 biểu đồ PNG 300 DPI + 3 biểu đồ Plotly HTML tương tác |
| `src/03_eda_analytics/outputs/p03_key_findings.json` | Toàn bộ số liệu thống kê từ 15 script và MovieEDAAnalyzer |
| `src/03_eda_analytics/outputs/p03_analyzer_findings.json` | Findings từ pipeline OOP kèm ma trận hiệp phương sai |
| `src/03_eda_analytics/outputs/p03_analysis_table.parquet` | Bảng phân tích 4.208 phim (Parquet), 0 NaN tài chính CPI-U |
| `src/03_eda_analytics/outputs/p03_analysis_table.csv` | Bảng phân tích (CSV, UTF-8 BOM) |
| `src/03_eda_analytics/outputs/revenue_driver_coefficients.csv` | Hệ số hồi quy OLS HC3 |
| `src/03_eda_analytics/outputs/descriptive_statistics.csv` | Thống kê mô tả budget/revenue/profit |
| `src/03_eda_analytics/extra/outputs/er_suspects.csv` | 23 phim bị ghép nhầm định danh (P04 loại khỏi huấn luyện) |
| `docs/03_p03/chapter_p03.tex` | Báo cáo chuyên đề LaTeX chuẩn SOICT |
| `docs/03_p03/P03_AUDIT_REPORT.md` | Báo cáo kiểm toán khoa học (1 CRITICAL, 5 HIGH đã sửa) |
| `docs/03_p03/P03_DATA_ISSUES.md` | 10 vấn đề dữ liệu phát hiện và cách xử lý |

## 2. Sử dụng từ repository root

```bash
# Kiểm tra checksum
python -c "
import hashlib, json
info = json.load(open('deliveries/p03/p03-eda-analytics.zip.sha256.json'))
h = hashlib.sha256(open('deliveries/p03/p03-eda-analytics.zip', 'rb').read()).hexdigest()
print('OK' if h == info['sha256'] else 'MISMATCH', h)
"

# Nạp bảng phân tích (P04)
python -c "
import pandas as pd
df = pd.read_parquet('src/03_eda_analytics/outputs/p03_analysis_table.parquet')
print('Loaded:', len(df), 'movies')
"

# Chạy lại pipeline
python src/03_eda_analytics/run_all.py        # procedural (15 scripts) + OOP
python src/03_eda_analytics/run_all.py --oop  # OOP MovieEDAAnalyzer
```

## 3. Kết quả chính

- **4.208 phim** (2.588 phim archive 1980–2001, 1.462 phim tmdb_historical 1925–2025, 158 phim recent_2026) với budget >= $100K & revenue > 0, điều chỉnh lạm phát CPI-U (1920–2026) về USD 2001.
- Revenue và Hệ số thu hồi tuân theo **luật lũy thừa** (doanh thu $\alpha = 3,60 \pm 0,23$; hệ số thu hồi $\alpha = 2,79 \pm 0,12 < 3$ — phương sai vô hạn lý thuyết — Clauset 2009).
- Top-20% phim chiếm **70,5% tổng doanh thu** (Pareto), Gini doanh thu = 0,670 (so với Gini kinh phí 0,450).
- **Nghịch lý kinh phí**: kinh phí cao không đồng nghĩa ROI cao (Spearman budget–ROI = -0,038); phát hiện hình chữ U: vùng chết kinh phí tầm trung ($22M–$44M, decile 6–8) có tỷ lệ lỗ lên tới 47% so với ~30% ở hai đầu (Fisher OR = 2,0, $p = 4,3 \times 10^{-9}$).
- **Động học Franchise**: Phim thương hiệu đạt doanh thu trung vị $536,3M (gấp 12 lần phim độc lập $43,8M, Mann--Whitney $p = 3,6 \times 10^{-35}$), tỷ lệ lỗ 0,0% (lưu ý thiên lệch chọn mẫu: chỉ gồm 20 thương hiệu thành công nhất). ROI trung vị theo phần không giảm đơn điệu (Phần 1: $4,59\times$, Phần 2: $3,17\times$, Phần 3–4: $4,05\times$, Phần 5+: $4,87\times$).
- **Nghịch lý phê bình**: Metascore hàn lâm không tương quan doanh thu ($\rho = 0,05, p = 0,62$, trên 98 phim có Metascore); ngược lại số lượt bình chọn đại chúng IMDb tương quan rất mạnh với doanh thu ($\rho = 0,59, p < 10^{-200}$).
- **Mùa vụ**: Phim chiếu Hè đạt doanh thu gấp 1,66 lần các tháng khác khi kiểm soát cùng kinh phí và năm phát hành ($p = 4,2 \times 10^{-12}$).
- **Hồi quy tiền phát hành**: giải thích được $R^2 = 0,354$ ($R^2_{\text{CV}} = 0,343$); độ co giãn kinh phí $\beta = 0,798$ (CI 95%: $[0,725; 0,870]$).

## 4. Giới hạn

- Phân tích suy luận kiểm soát thực hiện trên cohort archive (1980–2001) bảo đảm 100% đồng nhất nguồn đo; mở rộng đa thời kỳ trên cohort tmdb_historical (1925–2025).
- Cohort 2026 (158 phim) bị right-censored do vừa ra rạp; dùng đối chiếu nguồn TMDB vs. OMDb.
- CPI Mỹ xấp xỉ cho doanh thu toàn cầu.
