# P03 — Movie EDA & Box Office Power-Law Dynamics

Khám phá dữ liệu tài chính phim, kiểm định giả thuyết (t-test, ANOVA) và kiểm tra phân phối
lũy thừa của doanh thu phòng vé. Đọc trực tiếp Parquet tầng Gold/Silver/Bronze của P01
(không dùng view DuckDB vì view trỏ tới ổ D: của máy P01).

Diễn giải đầy đủ các kết quả: [`docs/03_p03/P03_insights.md`](../../docs/03_p03/P03_insights.md).

## Chạy

```bash
pip install -r src/03_eda_analytics/requirements-p03.txt
python src/03_eda_analytics/run_all.py          # ~10 giây, tạo lại toàn bộ output
python -m pytest tests/test_03_eda -q            # kiểm tra các hàm thống kê trên dữ liệu giả lập
```

Mỗi script cũng chạy riêng được: `cd src/03_eda_analytics && python 11_powerlaw.py`.

## Tập phân tích

`data_loader.py` dựng một bảng duy nhất `outputs/p03_analysis_table.parquet` (+ `.csv` để mở bằng Excel/Numbers):

| Cohort | Số phim | Dùng cho |
|---|---|---|
| `archive` 1980–2001 (Kaggle Movie Industry, khóa `movie_key = tmdb_id`) | 2,461 | **Toàn bộ suy luận chính** |
| `recent_2026` (TMDB, phát hành 01–09/2026) | 158 | Đối chiếu nguồn (Q7) và so sánh cohort |

Điều kiện chung: có budget và revenue, budget ≥ $100K. Hai cohort không trộn khi suy luận vì khác
thời đại (lạm phát), khác nguồn và doanh thu 2026 có thể chưa chốt.

Các bổ sung so với Gold:
- **Tháng phát hành thật** lấy từ cột `released` của Bronze Kaggle (dòng Bronze = `kaggle_key − 1`),
  vì Gold đặt `date_key = YYYY0101` cho mọi phim archive.
- **Thể loại chính, MPAA, thời lượng, đạo diễn, diễn viên, hãng, quốc gia** từ `silver_kaggle_movie`
  (phủ 100% phim archive; 19 thể loại TMDB chỉ phủ 158 phim có tài chính).
- **USD thực giá 2001** (`budget_real`, `revenue_real`) theo CPI-U của BLS.

## Script → câu hỏi EDA (slide SOICT) → output

| Script | Câu hỏi | Biểu đồ |
|---|---|---|
| `01_distribution.py` | Q1 giá trị điển hình, Q2 độ bất định | `01_*_distribution.png` |
| `02_roi_analysis.py` | Q1, Q12 outliers | `02_roi_pie/histogram/boxplot_outliers.png` |
| `03_time_trend.py` | Q10 tín hiệu thời gian | `03_films_per_year`, `03_revenue_budget_trend`, `03_roi_trend` |
| `04_group_compare.py` | Q5 tác động yếu tố | `04_oscar_comparison`, `04_blockbuster_inputs` |
| `05_relationships.py` | Q4, Q8, Q11 | `05_budget_vs_revenue`, `05_rating_vs_revenue`, `05_correlation_heatmap` |
| `06_hypothesis.py` | Q5 — t-test Oscar có kiểm soát nhiễu | `06_ttest_oscar` |
| `07_genre_analysis.py` | Q5, Q9 — ANOVA thể loại + Tukey HSD | `07_genre_anova`, `07_genre_tukey`, `07_genre_risk_return` |
| `08_pareto_summary.py` | Q3, Q12 — Pareto, Gini, tập trung lợi nhuận | `08_pareto_revenue`, `08_profit_concentration`, `08_summary_dashboard` |
| `09_season_analysis.py` | Q5, Q10 — t-test mùa vụ | `09_month_profile`, `09_season_ttest` |
| `10_budget_paradox.py` | Q4, Q9 — nghịch lý kinh phí–ROI | `10_budget_deciles` |
| `11_powerlaw.py` | Q3 — power-law theo Clauset (2009) | `11_powerlaw_ccdf`, `11_mean_instability` |
| `12_revenue_drivers.py` | Q6, Q8, Q11 — OLS đa biến | `12_driver_importance`, `12_variance_explained`, `12_coefficients` |
| `13_cross_source.py` | Q7 tương đương giữa các nguồn | `13_cross_source` |

Hàm dùng chung: `config.py` (đường dẫn, màu, CPI), `data_loader.py`, `stats_utils.py`
(Welch/Mann-Whitney + effect size, ANOVA/Alexander-Govern/Kruskal, OLS sai số HC3 + CV,
Gini/Lorenz, power-law Clauset: xmin theo KS, α theo MLE, GoF bootstrap, kiểm định Vuong).

## Output cho nhóm

| Tệp | Nội dung | Consumer |
|---|---|---|
| `outputs/p03_key_findings.json` | Mọi con số mà các script in ra (nguồn số liệu cho báo cáo) | P10, báo cáo |
| `outputs/p03_analysis_table.parquet` / `.csv` | Bảng 2,619 phim đã làm giàu (cohort, tháng thật, mùa, genre, MPAA, USD thực) | P04, P10 |
| `outputs/revenue_driver_coefficients.csv` | Hệ số OLS tiền phát hành | P04 (baseline) |
| `outputs/descriptive_statistics.csv` | Thống kê mô tả | Báo cáo |
| `outputs/figures/*.png` | 30 biểu đồ | Báo cáo, P10 |

Lưu ý cho consumer:
- `is_blockbuster` được định nghĩa bằng `ROI ≥ 2.5` → không dùng để "giải thích" doanh thu/ROI (vòng tròn).
- `vote_average` mang hai nghĩa: điểm IMDb (Kaggle) ở cohort archive, điểm TMDB ở cohort 2026.
- `popularity`, `imdb_votes`, `metascore`, `box_office_omdb` chỉ có ở cohort 2026.
- Điểm IMDb, số vote, Oscar là thông tin **sau phát hành** → không dùng làm đặc trưng dự báo trước phát hành (P04).
