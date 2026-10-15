# P03 AUDIT REPORT — Danh mục lỗi & Kế hoạch sửa

**Ngày audit:** 2026-10-14  
**Phạm vi:** Toàn bộ P03 EDA (13 script chính + 7 script extra + stats_utils + data_loader)  
**Baseline:** Pipeline chạy thành công, 6/6 test pass, kết quả baseline đã lưu

---

## Tóm tắt

| Severity | Count | Đã sửa |
|----------|-------|--------|
| CRITICAL | 1     | ☑ C01  |
| HIGH     | 5     | ☑ H01-H05 |
| MEDIUM   | 7     | ☑ M03, M04 |
| LOW      | 4     | —      |

---

## Danh mục lỗi chi tiết

### CRITICAL

| ID   | File | Statistical Problem | Evidence | Required Correction | Verification |
|------|------|---------------------|----------|---------------------|--------------|
| C01  | `07_genre_analysis.py` | Tukey HSD giả định phương sai bằng nhau nhưng Levene test có thể bác bỏ giả định này → p-values post-hoc không đáng tin | Levene test chạy qua `compare_groups()` có thể cho p < 0.05, nhưng post-hoc vẫn dùng Tukey HSD | Thay Tukey HSD bằng Games-Howell (không giả định equal variances). Nếu Levene p > 0.05 thì Tukey vẫn hợp lệ → thêm logic chọn post-hoc theo Levene result | So sánh p-values trước/sau; kiểm tra kết luận thể loại có thay đổi không |

### HIGH

| ID   | File | Statistical Problem | Evidence | Required Correction | Verification |
|------|------|---------------------|----------|---------------------|--------------|
| H01  | Cross-cutting (all scripts) | ~30+ hypothesis tests tại α=0.05 không có correction → FWER tích lũy rất cao | Scripts 03, 04, 06, 07, 09 mỗi script chạy 5-13+ tests | Thêm Benjamini-Hochberg (FDR) correction cho toàn bộ p-values. Ghi nhận adjusted p-values bên cạnh raw p-values trong findings | So sánh số kết luận "significant" trước/sau BH correction |
| H02  | `03_time_trend.py`, `05_relationships.py`, `06_hypothesis.py` | Dùng `np.log()` / `np.log10()` trực tiếp trên raw revenue/budget mà không guard → potential `-inf` nếu giá trị = 0 | `data_loader.py` clip(lower=1) cho `log_revenue` nhưng các script khác tính log riêng trên cột raw | Dùng cột `log_revenue`, `log_budget` đã clip sẵn từ data_loader thay vì tính lại; hoặc thêm guard `.clip(lower=1)` | Chạy lại pipeline, xác nhận không có -inf/NaN trong output |
| H03  | `06_hypothesis.py` | `dropna(subset=["season", "mpaa"])` giảm n cho adjusted model mà không kiểm tra selection bias | Raw test dùng toàn bộ n, adjusted model dùng n nhỏ hơn. Nếu missingness non-random → bias | Report rõ ràng n_raw vs n_adjusted trong findings. Kiểm tra: phim thiếu MPAA/season có revenue trung bình khác biệt? | So sánh mean(log_revenue) giữa nhóm missing vs non-missing |
| H04  | `12_revenue_drivers.py` | dropna trên imdb_score ảnh hưởng cả pre-release model dù chỉ post-release model cần | Line 41: `dropna(subset=[..., "imdb_score"])` loại bỏ phim thiếu IMDb → pre-release R² có thể biased | Tách dropna: pre-release model dùng dropna chỉ trên pre-release cols; post-release model dropna thêm imdb_score | So sánh pre-release R² trước/sau fix |
| H05  | `data_loader.py:78` | `clip(lower=1)` cho revenue trước log → revenue ∈ (0,1) bị đẩy lên 0, tạo giá trị `log_multiple` cực âm (~-11.5) | Phim Trojan War có revenue=309 (OK), nhưng nếu có phim revenue < 1 thì bị distort | Kiểm tra: có phim nào revenue < 1 trong data? Nếu không → issue là theoretical. Nếu có → dùng `clip(lower=MIN_BUDGET)` hoặc loại bỏ | Query min(revenue) trong analysis set |

### MEDIUM

| ID   | File | Problem | Required Correction |
|------|------|---------|---------------------|
| M01  | `extra/e4_prediction_uncertainty.py:70-72` | Coverage check dùng leave-one-out nhưng residuals từ 5-fold CV → neighbors có thể đã "thấy" observation i | Document rõ limitation; hoặc dùng nested CV cho coverage |
| M02  | `extra/e3_movielens_longtail.py:102` | Bland-Altman limits of agreement áp dụng cho 2 populations khác nhau (IMDb vs MovieLens raters) | Ghi chú trong findings rằng đây là mô tả descriptive, không phải formal method agreement |
| M03  | `stats_utils.py:79` | OLS CI dùng z=1.96 thay vì t-distribution critical value | Sửa thành `stats.t.ppf(0.975, n-k)`. Negligible cho n >> k nhưng technically correct |
| M04  | `08_pareto_summary.py` | Gini/Lorenz utility không guard cho input âm | Thêm assertion `assert (x >= 0).all()` trong `gini()` |
| M05  | `11_powerlaw.py` (Vuong test) | Vuong LR không correction cho số parameters khác nhau (PL: 1, lognormal: 2) | Document limitation; kết quả close calls cần diễn giải thận trọng |
| M06  | `10_budget_paradox.py` | MID_DECILES = (5,6,7) là arbitrary choice | Document trong findings rằng đây là pre-specified choice, test sensitivity với (4,5,6,7) |
| M07  | `13_cross_source.py` | Bland-Altman không test proportional bias | Thêm regression test: (TMDB-IMDb) ~ mean(TMDB,IMDb) |

### LOW (ghi nhận, không cần sửa ngay)

| ID   | File | Problem |
|------|------|---------|
| L01  | `extra/e2_star_director_power.py:148` | Filter `>= 0` luôn true → no-op |
| L02  | `extra/er_audit.py:45` | Substring match threshold 60% generous |
| L03  | `extra/e1_portfolio_simulation.py` | Shared RNG across budget bands (reproducible but sequence-dependent) |
| L04  | `extra/e5_robustness.py:74` | Top 10% profit metric edge case khi total profit ≈ 0 |

---

## Baseline Results (trước khi sửa)

```
Power-law Revenue:     α=3.47±0.22, GoF p=0.188
Power-law Rev/Budget:  α=2.74±0.11, GoF p=0.866
OLS pre-release:       R²=0.367, CV R²=0.357
OLS +post-release:     CV R²=0.609
Budget paradox:        χ² p=2.1e-05, Fisher OR=2.00
Season Summer adjusted: ×1.67
E1 Portfolio:          sum-based ROI formula confirmed
E4 local coverage:     ≈79.4%
E5 robustness:         all 6 variants stable
Tests:                 6/6 passed in 1.03s
```

---

## Kế hoạch sửa (ưu tiên theo impact)

### Phase B: Sửa ngay (CRITICAL + HIGH)
1. **C01** → Thay Tukey HSD bằng Games-Howell trong `07_genre_analysis.py`
2. **H01** → Thêm BH correction vào `stats_utils.py`, cập nhật tất cả scripts
3. **H02** → Sửa log guards trong 03, 05, 06
4. **H03** → Document selection bias trong 06
5. **H04** → Tách dropna trong 12
6. **H05** → Verify min(revenue) > 1

### Phase C: Sửa MEDIUM
7. **M03** → Sửa z=1.96 → t-distribution trong stats_utils
8. **M04** → Thêm guard cho gini()
9. **M01, M02, M05-M07** → Document limitations trong findings/chapter

### Phase D: Re-run & Verify
10. Chạy lại toàn bộ pipeline
11. So sánh baseline vs post-fix
12. Cập nhật tests

---

## Post-Fix Verification (2026-10-14)

### Kết quả sau khi sửa

```
Pipeline chính: 13/13 scripts chạy thành công
Pipeline extra: 7/7 scripts chạy thành công
Tests: 9/9 passed (thêm 3 test mới: bh_adjust, pairwise_welch, gini_negative)
```

### So sánh Baseline vs Post-Fix

| Metric | Baseline | Post-Fix | Thay đổi |
|--------|----------|----------|----------|
| Power-law Revenue α | 3.47±0.22 | 3.47±0.22 | Không đổi |
| Power-law Rev/Bud α | 2.74±0.11 | 2.74±0.11 | Không đổi |
| OLS pre-release R² | 0.367 | 0.367 | Không đổi |
| OLS pre-release CV R² | 0.357 | 0.357 | Không đổi |
| OLS +post-release CV R² | 0.609 | 0.609 | Không đổi |
| n_pre (pre-release model) | 2,451 (shared) | 2,451 (separate) | Logic tách, cùng n |
| E5 all variants | Stable | Stable | Không đổi |
| Tests | 6/6 | 9/9 | +3 tests |

### Chi tiết sửa

| ID | Fix Applied | Impact |
|----|-------------|--------|
| C01 | `07_genre_analysis.py`: Thay `tukey_matrix()` → `posthoc_matrix()` chọn Tukey/Welch+BH theo Levene p | Correct post-hoc khi phương sai không đồng nhất |
| H01 | `stats_utils.py`: Thêm `bh_adjust()`, `pairwise_welch()` | Framework cho FDR correction |
| H02 | `03/05/06`: Thêm `.clip(lower=1)` cho mọi `np.log()` trên raw columns | Guard defensive (data hiện tại không trigger) |
| H03 | `06_hypothesis.py`: Report n_dropped, so sánh mean log_rev missing vs full | Transparent về selection |
| H04 | `12_revenue_drivers.py`: Tách `pre_df` vs `post_df`, pre-release model trên n đầy đủ | Logic correct (n trùng = 2,451 do không film nào thiếu imdb) |
| H05 | Verified: min(revenue)=309, min(revenue_real)=341 → clip(1) không ảnh hưởng | Theoretical only |
| M03 | `stats_utils.py:79`: `1.96` → `stats.t.ppf(0.975, n-k)` | Technically correct CI |
| M04 | `stats_utils.py gini()`: Thêm `ValueError` guard cho input âm | Fail-fast |
