# P03 — Tổng hợp insight: Movie EDA & Box Office Power-Law Dynamics

> Mọi con số trong tài liệu này lấy từ `src/03_eda_analytics/outputs/p03_key_findings.json`,
> được tạo lại bằng `python src/03_eda_analytics/run_all.py`. Biểu đồ nằm trong
> `src/03_eda_analytics/outputs/figures/`.

---

## 0. Đọc trong 2 phút — 12 insight chính

| # | Insight | Con số then chốt |
|---|---|---|
| 1 | **Phần lớn phim không có lãi thật** | 42% lỗ ngay trên giấy; 69% dưới ngưỡng hòa vốn thật (doanh thu < 2.5 × budget) |
| 2 | **Thắng thì thắng hết (winner-take-all)** | 10% phim tạo 76% tổng lợi nhuận; 25 phim (1%) tạo 19% |
| 3 | **Thị trường khuếch đại chênh lệch** | Gini budget 0.45 → Gini doanh thu 0.68 |
| 4 | **Đuôi lũy thừa nằm ở hệ số thu hồi vốn, không phải ở doanh thu** | revenue/budget: α = 2.74 < 3 → phương sai vô hạn về lý thuyết → ROI trung bình không đáng tin |
| 5 | **Không có "càng chi nhiều càng lãi"** | Spearman(budget, ROI) = −0.02 (p = 0.37); độ co giãn doanh thu theo budget ≈ 0.96 |
| 6 | **…nhưng có hình chữ U: phim kinh phí trung bình là vùng chết** | budget $23–46M: 49% lỗ; hai đầu: 32% lỗ (odds ratio 2.0, p = 1e−8) |
| 7 | **Rủi ro giảm đều khi budget tăng** | độ phân tán log(revenue/budget) giảm từ 1.95 → 1.05 (ρ = −0.92) |
| 8 | **Mùa hè có hiệu ứng thật, không chỉ do hãng xếp phim lớn vào hè** | doanh thu ×2.44 thô; ×1.67 khi cùng budget; tháng 6 lỗ 24% vs tháng 10 lỗ 52% |
| 9 | **Thể loại có ý nghĩa thống kê nhưng yếu** | ANOVA p = 1e−21 nhưng η² = 4.7%; Horror rủi ro thấp–lãi cao; Crime tệ nhất |
| 10 | **Phim R chiếm đa số nhưng lãi kém nhất; phim G lãi nhất** | G: +114% doanh thu so với R khi cùng budget, thể loại, mùa |
| 11 | **Chi phí tăng nhanh gấp đôi doanh thu (1980–2001)** | budget thực +3.9%/năm, doanh thu thực +2.0%/năm; % phim lỗ tăng từ 32% lên 47% |
| 12 | **"Nobody knows anything" được lượng hóa** | mọi thông tin biết trước khi ra rạp chỉ giải thích 36% biến thiên doanh thu |

Ngoài ra: 2 lỗi phương pháp nghiêm trọng đã được phát hiện và sửa (blockbuster vòng tròn, power-law
bằng hồi quy log-log), và 6 vấn đề chất lượng dữ liệu cần báo cho P01/P02 (mục 5).

---

## 1. Những gì đã thay đổi so với bản ngày 07–08/10 (và vì sao)

Đọc mục này trước để không bị nhầm giữa số cũ và số mới.

| Bản cũ | Bản mới | Lý do |
|---|---|---|
| 2,619 phim (trộn) | **2,461 phim 1980–2001** + 158 phim 2026 phân tích riêng | Hai nhóm khác nguồn, khác thời đại (lạm phát ~2.2 lần từ 1980 đến 2001), và doanh thu phim 2026 chưa chốt (crawl 26/09/2026, phim chiếu đến 17/09/2026) |
| Std ROI = 14.48 | **5.27** | Một phim duy nhất (*Obsession*, 2026, ROI 692x) làm độ lệch chuẩn tăng gần 3 lần → bằng chứng std không bền vững với outlier |
| "Blockbuster doanh thu gấp 4.9x, p = 1.6e−35" | **Bỏ kiểm định này** | `is_blockbuster` được định nghĩa là ROI ≥ 2.5 (`gold_builder.py`). So doanh thu/ROI giữa 2 nhóm là vòng tròn: kết quả đúng theo định nghĩa, không phải phát hiện |
| Power-law α = 0.62, R² = 0.827 (hồi quy trên log-log) | **Phương pháp Clauset (2009)**: α = 3.47 (revenue), 2.74 (revenue/budget) | Hồi quy log-log cho α lệch; R² cao không chứng minh power-law |
| "Popularity r = 0.65, IMDb votes r = 0.65" | Bỏ khỏi heatmap chính | Hai cột này chỉ có ở 158 / 112 phim 2026; ma trận cũ tính mỗi ô trên một tập phim khác nhau |
| Thể loại: 158 phim (19 thể loại TMDB), "Romance ROI cao nhất" | **2,410 phim, 8 thể loại chính (Kaggle)** | 19 thể loại TMDB chỉ phủ 158 phim có tài chính và là đa nhãn (vi phạm giả định ANOVA). Romance n = 21 quá nhỏ |
| "Doanh thu TB tăng mạnh theo thời gian" | Doanh thu **thực** trung vị gần như đi ngang; ROI giảm | 63% mức tăng doanh thu danh nghĩa là do lạm phát; biểu đồ "tổng doanh thu/năm" phản ánh số phim trong dataset chứ không phải quy mô ngành → đã bỏ |
| Oscar "gấp 3.6x" | **5.6x** (thô), **4.7x** (có kiểm soát) | 3.6x là tỷ lệ của trung bình cộng (bị outlier chi phối). Bản mới dùng trung bình hình học trên thang log và kiểm soát budget, năm, thể loại, mùa, MPAA |
| Nhóm "Hòa vốn (0 ≤ ROI < 1)" | "Lãi trên giấy, có thể lỗ thật (0 ≤ ROI < 1.5)" | ROI 0–1 nghĩa là lãi 0–100%, không phải hòa vốn. Thêm ngưỡng hòa vốn thật 2.5 × budget |
| Tháng phát hành | Lấy từ Bronze | Gold đặt mọi phim archive vào ngày 01/01 → mọi phân tích mùa vụ trên Gold đều sai |

---

## 2. Dữ liệu và phương pháp (ngắn gọn)

**Tập phân tích chính:** 2,461 phim phát hành 1980–2001 có cả budget và revenue (budget ≥ $100K),
nguồn Kaggle *Movie Industry* (qua P01). Khóa nối `movie_key = tmdb_id`, đối chiếu budget khớp 100%.
Thêm từ Silver/Bronze: thể loại chính, MPAA, thời lượng, ngày công chiếu thật, đạo diễn, diễn viên, hãng.

**Vì sao dùng log:** doanh thu trải từ $309 đến $2.2 tỷ (gấp 7 triệu lần). Trên thang log, phân phối gần
hình chuông → các kiểm định t/ANOVA hợp lệ hơn, và chênh lệch đọc theo **tỷ lệ** ("gấp 2 lần") thay vì
số tuyệt đối. `exp(chênh lệch trung bình log)` = tỷ lệ của **trung bình hình học**.

**Vì sao dùng trung vị:** trung bình doanh thu ($58M) gấp 2.9 lần trung vị ($20M); trung bình lợi nhuận
gấp 8.8 lần trung vị. Trung bình mô tả "phim may mắn", trung vị mô tả "phim điển hình".

**Lạm phát:** quy budget/revenue về USD năm 2001 bằng CPI-U của BLS khi so sánh giữa các năm.

**Kiểm định đã dùng:**
- 2 nhóm: Welch t-test (không giả định phương sai bằng nhau) + Mann–Whitney U (phi tham số), kèm effect size (Cohen's d, tỷ lệ trung bình hình học, 95% CI).
- Nhiều nhóm: Levene (kiểm tra phương sai đều) → one-way ANOVA + η²; Alexander–Govern (bền khi phương sai không đều); Kruskal–Wallis + ε²; Tukey HSD để biết cặp nào khác nhau.
- Bảng chéo: χ², Fisher exact.
- Xu hướng: Kendall τ; hồi quy log theo năm.
- Đa biến: OLS với sai số chuẩn bền vững HC3; R² ngoài mẫu bằng 5-fold cross-validation.
- Phân phối: Gini/Lorenz; power-law theo Clauset–Shalizi–Newman (2009) với 1,000 bootstrap; kiểm định Vuong so với lognormal/exponential.
- Đối chiếu nguồn: Bland–Altman.

**Giải thích nhanh vài khái niệm:**
- **p-value:** xác suất thấy chênh lệch lớn như vậy *nếu thật ra không có khác biệt*. p nhỏ → khó tin là ngẫu nhiên. p **không** nói khác biệt lớn hay nhỏ.
- **Effect size (η², Cohen's d, tỷ lệ):** khác biệt lớn cỡ nào. Với 2,461 phim, khác biệt rất nhỏ cũng có p cực nhỏ → luôn đọc effect size đi kèm.
- **Biến gây nhiễu (confounder):** một biến ảnh hưởng tới cả hai thứ đang so. Ví dụ: phim Oscar có budget lớn hơn, nên một phần doanh thu cao là do budget chứ không phải do Oscar. Hồi quy đa biến "giữ nguyên" các biến này.

---

## 3. Insight chi tiết

### Insight 1 — Phần lớn phim không có lãi thật
Biểu đồ: `02_roi_pie.png`, `02_roi_histogram.png`, `08_summary_dashboard.png`

- 41.9% phim lỗ ngay trên giấy (doanh thu < budget).
- ROI trung vị = 0.37: phim điển hình thu về 1.37 lần vốn. ROI trung bình = 1.84 — gấp 5 lần trung vị vì vài phim siêu lãi.
- **Doanh thu phòng vé không phải tiền hãng nhận.** Rạp giữ một phần lớn doanh thu vé, còn chi phí marketing không nằm trong budget. Quy tắc kinh nghiệm hay được trích dẫn trong ngành: doanh thu cần khoảng **2.5 × budget** mới hòa vốn thật (ROI ≈ 1.5). Theo ngưỡng này, **68.8% phim chưa hòa vốn thật**, chỉ khoảng 31% có lãi thật.
- 11% phim đạt ROI ≥ 5 (siêu lãi).

*Hiểu đơn giản:* làm phim giống mua vé số có xác suất trúng cao hơn bình thường — đa số thua, một số ít thắng rất lớn.

*Nếu bị hỏi "ngưỡng 2.5 lấy ở đâu":* đây là quy tắc kinh nghiệm của ngành, dùng như phân tích độ nhạy, không phải số đo chính xác. Kết luận "đa số phim không có lãi thật" vẫn đúng với cả ngưỡng 0 (42%).

### Insight 2 — Winner-take-all: lợi nhuận của cả ngành do một nhóm nhỏ tạo ra
Biểu đồ: `08_profit_concentration.png`, `08_pareto_revenue.png`

- Tổng lợi nhuận ròng (danh nghĩa) của 2,461 phim: **$83.6 tỷ**.
- **25 phim (top 1%) tạo 19%** tổng lợi nhuận; **246 phim (top 10%) tạo 76%**.
- Đường tích lũy lợi nhuận vượt 100% rồi đi xuống: **1,430 phim có lãi (58%) tạo ra 115%** lợi nhuận ròng; 42% phim còn lại lỗ, xóa đi 15%.
- Về doanh thu: top 20% phim chiếm 71% doanh thu (gần với quy tắc 80/20), top 10% chiếm 52%, top 1% chiếm 12%.

*Ý nghĩa kinh doanh:* hãng phim sống nhờ danh mục (portfolio): cần nhiều "vé số" để có vài phim thắng lớn bù lỗ cho phần còn lại. Đánh giá một hãng theo phim trung bình là sai; phải đánh giá theo khả năng có được phim đuôi phải.

### Insight 3 — Thị trường khuếch đại chênh lệch: Gini 0.45 → 0.68
Biểu đồ: `08_pareto_revenue.png`

- Gini của budget (đầu vào) = **0.45**; Gini của doanh thu (đầu ra) = **0.68**.
- Để so sánh: hệ số Gini thu nhập của hầu hết quốc gia nằm khoảng 0.25–0.65. Doanh thu phim bất bình đẳng hơn thu nhập của gần như mọi quốc gia.
- Đầu vào đã không đều, nhưng đầu ra còn lệch hơn nhiều → khán giả "dồn" về một số phim (hiệu ứng truyền miệng, hiệu ứng đám đông).

### Insight 4 — Power-law: đuôi dày nằm ở hệ số thu hồi vốn
Biểu đồ: `11_powerlaw_ccdf.png`, `11_mean_instability.png`

**Cách làm đúng (Clauset, Shalizi & Newman 2009):**
1. Power-law thường chỉ đúng ở phần đuôi x ≥ xmin. Chọn xmin sao cho khoảng cách KS giữa dữ liệu và mô hình nhỏ nhất.
2. Ước lượng α bằng maximum likelihood trên phần đuôi (không dùng hồi quy log-log).
3. Kiểm tra độ phù hợp bằng 1,000 lần bootstrap: p > 0.1 → power-law là giả thuyết **chấp nhận được**.
4. So sánh với lognormal và exponential bằng likelihood ratio (kiểm định Vuong).

**Kết quả:**

| Biến | xmin | Đuôi | α (±SE) | GoF p | So với lognormal | So với exponential |
|---|---|---|---|---|---|---|
| Doanh thu (USD 2001) | $305M | 129 phim (5%) | 3.47 ± 0.22 | 0.19 | không phân biệt được (p = 0.52) | không phân biệt được (p = 0.38) |
| Doanh thu / budget | 6.5 lần | 250 phim (10%) | **2.74 ± 0.11** | **0.87** | không phân biệt được (p = 0.39) | **power-law tốt hơn** (p = 0.006) |

**Ý nghĩa của α** (mật độ p(x) ∝ x^−α):
- α > 3: trung bình và phương sai hữu hạn.
- 2 < α < 3: trung bình hữu hạn nhưng **phương sai vô hạn** (về lý thuyết) → độ lệch chuẩn mẫu không bao giờ ổn định.
- α < 2: ngay cả trung bình cũng vô hạn.

→ **Doanh thu** (α = 3.47) có đuôi dày vừa phải. **Hệ số thu hồi vốn** (α = 2.74 < 3) mới là nơi đuôi cực dày: đây là lý do toán học khiến ROI trung bình và std ROI vô nghĩa. Biểu đồ `11_mean_instability.png` minh họa: với mẫu 500 phim, dải dao động 90% của ROI trung bình rộng 0.64, của ROI trung vị chỉ 0.32. Một phim duy nhất (*Obsession*) từng làm std ROI tăng từ 5.3 lên 14.5.

**Kết luận trung thực:** power-law là mô hình *chấp nhận được* cho phần đuôi, nhưng dữ liệu không đủ để loại lognormal. Đây là tình huống phổ biến (Clauset 2009 gặp điều này ở nhiều bộ dữ liệu thực). Ta khẳng định chắc: phân phối có **đuôi dày, không phải exponential**; ta **không** khẳng định "chắc chắn là power-law".

*Nếu bị hỏi "sao không dùng hồi quy log-log như nhiều bài":* hồi quy trên đồ thị log-log cho α lệch, sai số chuẩn sai, và R² cao xuất hiện ngay cả với phân phối không phải power-law. Bản cũ của chính nhóm cho α = 0.62 — vô lý, vì α ≤ 1 nghĩa là không thể chuẩn hóa thành phân phối xác suất.

### Insight 5 — Thảm họa phòng vé nhiều hơn mô hình dự đoán
Biểu đồ: `11_powerlaw_ccdf.png` (panel trái)

- Trên thang log, doanh thu có thân gần hình chuông (lognormal) nhưng **lệch trái** (skew = −0.93): phần doanh thu cực thấp dày hơn lognormal dự đoán.
- Ví dụ có thật trong dữ liệu: *Trojan War* (1997) budget $15M, doanh thu **$309**; *Philadelphia Experiment II* (1993) $5M → $2,970.
- Nghĩa là rủi ro nằm ở **cả hai đuôi**: đuôi phải (siêu hit) và đuôi trái (thảm họa gần như mất trắng).

### Insight 6 — Nghịch lý kinh phí: không có quan hệ tuyến tính, nhưng có hình chữ U
Biểu đồ: `05_budget_vs_revenue.png`, `10_budget_deciles.png`

**Quan hệ trung bình:**
- Độ co giãn doanh thu theo budget = **0.96** (95% CI 0.89–1.02): budget tăng 10% → doanh thu tăng khoảng 9.6%. CI chứa 1 → doanh thu tăng gần tỷ lệ thuận với budget → ROI trung bình **không** phụ thuộc budget.
- Spearman(budget, ROI) = −0.02, p = 0.37 (không có quan hệ). Pearson = −0.09 (p < 0.001) chỉ vì vài phim siêu rẻ có ROI khổng lồ → minh họa Pearson bị outlier kéo.

**Theo thập phân vị budget (mỗi nhóm ~246 phim, USD 2001):**

| Budget | ROI trung vị | % lỗ | % siêu lãi | Độ phân tán |
|---|---|---|---|---|
| < $5M | **1.22** | 34% | **26%** | **1.95** (cao nhất) |
| $23–28M | **−0.01** | **51%** | 11% | 1.45 |
| $28–34M | 0.06 | 48% | 7% | 1.19 |
| $34–46M | 0.21 | 47% | 9% | 1.36 |
| > $65M | 0.81 | **31%** (thấp nhất) | 5% (thấp nhất) | **1.05** (thấp nhất) |

- % lỗ khác nhau giữa các nhóm: χ² = 37.5, p = 2e−5.
- Vùng giữa ($23–46M) lỗ 49% so với 32% ở hai đầu: **odds ratio = 2.0**, Fisher p = 1e−8.
- Mô hình P(lỗ) theo log budget có hệ số bậc hai âm (p = 2e−12) → hình chữ U ngược của xác suất lỗ.
- Độ phân tán giảm đều khi budget tăng (Spearman ρ = −0.92, Levene p = 1e−15).

**Ba chiến lược rõ ràng:**
- **Phim rất rẻ = vé số:** lãi điển hình cao, nhiều siêu hit, nhưng kết quả phân tán nhất.
- **Phim rất đắt = cược có bảo hiểm:** ít lỗ nhất, ổn định nhất, nhưng gần như không có cú x5.
- **Phim kinh phí trung bình = tệ nhất của cả hai:** không đủ rẻ để có upside lớn, không đủ lớn để có sức mạnh marketing/ngôi sao. Điều này phù hợp với xu hướng sau này của Hollywood thu hẹp mảng phim kinh phí trung bình.

*Lưu ý quan trọng — thiên lệch sống sót (survivorship bias):* phim kinh phí thấp thất bại thường không được phát hành rạp nên không có doanh thu trong dữ liệu. Vì vậy ROI của nhóm < $5M nhiều khả năng bị **đánh giá cao**. Kết luận về vùng giữa và nhóm budget lớn ít bị ảnh hưởng hơn.

### Insight 7 — Mùa phát hành: hiệu ứng thật, không chỉ do chọn lọc
Biểu đồ: `09_month_profile.png`, `09_season_ttest.png`

Tháng phát hành được khôi phục từ Bronze (Gold để mọi phim vào 01/01). Mùa theo định nghĩa của P01: Hè = T5–7, Lễ = T11–12.

**t-test (Welch, trên log):**

| So với ngoài mùa | Doanh thu | Budget | Doanh thu / budget |
|---|---|---|---|
| Hè (T5–7) | ×2.44 (p = 5e−22) | ×1.47 (p = 2e−12) | ×1.66 (p = 4e−12) |
| Lễ (T11–12) | ×1.98 (p = 4e−11) | ×1.56 (p = 8e−14) | ×1.27 (p = 0.003) |
| Cao điểm (Hè + Lễ) | ×2.23 (p = 3e−26, Mann–Whitney p = 2e−33) | ×1.51 | ×1.48 |

**Câu hỏi quan trọng:** phim hè doanh thu cao vì *mùa hè*, hay vì hãng phim *xếp phim lớn vào mùa hè*?
- Budget phim hè cao hơn 47% → có chọn lọc thật.
- Nhưng khi **giữ nguyên budget và năm** (hồi quy), phim hè vẫn **×1.67** (95% CI 1.45–1.94), phim lễ **×1.30** (1.10–1.53).
- Hệ số thu hồi vốn cũng cao hơn ở mùa hè (×1.66) → mùa hè không chỉ "bán được nhiều hơn vì phim to hơn", mà phim cùng cỡ cũng thu hồi tốt hơn.

**Theo tháng:**
- Tháng 6 tốt nhất: lỗ 24%, ROI trung vị 1.35. Tháng 7: lỗ 28%.
- Tháng 9 và 10 tệ nhất: lỗ 51–52%, ROI trung vị âm.
- ANOVA 12 tháng: p = 8e−29 (doanh thu), Kruskal p = 4e−15 (hệ số thu hồi).
- Kết quả nhất quán với khái niệm "dump months" của Hollywood: các tháng hãng phim thường phát hành phim họ ít kỳ vọng.

### Insight 8 — Thể loại: có ý nghĩa thống kê nhưng giải thích rất ít
Biểu đồ: `07_genre_anova.png`, `07_genre_tukey.png`, `07_genre_risk_return.png`, `12_coefficients.png`

**ANOVA trên 8 thể loại chính (≥ 30 phim/nhóm, 2,410 phim):**

| Biến | Levene p | ANOVA F, p | η² | Alexander–Govern p | Kruskal p | Cặp khác nhau (Tukey) |
|---|---|---|---|---|---|---|
| log doanh thu | 0.11 (phương sai đều, OK) | 16.8, 1e−21 | **4.7%** | 3e−21 | 6e−21 | 13/28 |
| log(doanh thu/budget) | 0.002 (không đều) | 6.2, 4e−7 | **1.8%** | 1e−6 | 2e−7 | 8/28 |

- Khi Levene báo phương sai không đều, ta dựa vào Alexander–Govern và Kruskal — cả ba kiểm định đều đồng thuận.
- **η² = 4.7%**: biết thể loại chỉ giải thích 4.7% biến thiên doanh thu; 95% còn lại nằm *trong* từng thể loại. "Có ý nghĩa thống kê" ≠ "quan trọng".

**Bản đồ rủi ro – lợi nhuận:**

| Thể loại | n | % lỗ | ROI trung vị | % siêu lãi | Budget trung vị |
|---|---|---|---|---|---|
| Animation | 72 | 36% | **1.57** | 14% | $35M |
| Horror | 106 | **30%** | 1.25 | **20%** | **$9M** |
| Action | 592 | 37% | 0.58 | 9% | $32M |
| Comedy | 776 | 40% | 0.35 | 13% | $19M |
| Biography | 102 | 45% | 0.25 | 10% | $24M |
| Adventure | 158 | 47% | 0.10 | 11% | $29M |
| Drama | 393 | 49% | 0.06 | 11% | $21M |
| Crime | 211 | **51%** | **−0.06** | **4%** | $19M |

- **Horror** là "cổ phiếu tốt nhất": budget thấp nhất, ít lỗ nhất, nhiều siêu hit nhất. Khi giữ nguyên budget, mùa, MPAA, Horror vẫn hơn Comedy **+50%** doanh thu (p = 0.017).
- **Crime và Drama** kém nhất: so với Comedy cùng điều kiện, −36% và −35% (p < 0.001).
- Tukey: khác biệt có ý nghĩa về ROI chủ yếu là Crime/Drama thấp hơn Action/Animation/Comedy/Horror.

*Vì sao không làm ANOVA 19 thể loại như kế hoạch ban đầu:* 19 thể loại TMDB chỉ có ở 158 phim có tài chính, và mỗi phim có nhiều thể loại (đa nhãn) → các nhóm không độc lập, vi phạm giả định của one-way ANOVA. Thể loại chính của Kaggle gán đúng 1 thể loại/phim, phủ 100% → ANOVA hợp lệ.

### Insight 9 — MPAA: phim R chiếm đa số nhưng kém nhất
Biểu đồ: `12_coefficients.png`

- Phim R chiếm 53% số phim nhưng có ROI trung vị thấp nhất (0.27) và lỗ nhiều nhất (43%).
- Phim G: ROI trung vị 1.16, chỉ 32% lỗ. Khi giữ nguyên budget, thể loại, mùa, thời lượng, năm: phim G có doanh thu **+114%** so với phim R (95% CI +30% đến +253%, p = 0.003). CI rộng vì chỉ có 63 phim G.
- Kết quả phù hợp với De Vany & Walls (2002), nghiên cứu đặt câu hỏi "Hollywood có làm quá nhiều phim R không?" và cho thấy phim R kém hấp dẫn về lợi nhuận và rủi ro so với G/PG/PG-13.
- Cách giải thích: phim G/PG mở cho khán giả gia đình (thị trường lớn hơn), phim R tự giới hạn khán giả.

### Insight 10 — Oscar gắn với doanh thu cao hơn ~4.7 lần, kể cả khi kiểm soát nhiễu
Biểu đồ: `04_oscar_comparison.png`, `06_ttest_oscar.png`

- H0: doanh thu (log) của phim Oscar và phim không Oscar như nhau.
- Welch t = 15.0, p = 5e−35; Mann–Whitney p = 1e−33; Cohen's d = 0.97 (hiệu ứng lớn).
- Doanh thu trung vị: **$90M** (Oscar, n = 167) vs **$18M** (không Oscar, n = 2,294). Tỷ lệ trung bình hình học **×5.6** (95% CI 4.5–7.1).
- Phim Oscar có budget cao hơn (×1.4) → một phần chênh lệch là do budget. Sau khi kiểm soát budget, năm, thể loại, mùa, MPAA: vẫn **×4.7** (95% CI 3.9–5.7).

*Cẩn thận khi diễn giải:*
- Đây là **liên hệ, không phải nhân quả**. Có thể (a) phim hay vừa đoạt giải vừa bán chạy, (b) Oscar làm phim được chiếu lại và bán thêm vé (doanh thu ở đây là tổng doanh thu, gồm cả phần sau lễ trao giải).
- Oscar là thông tin **sau khi phát hành** → không được dùng làm đặc trưng cho mô hình dự báo trước phát hành (P04).

### Insight 11 — Chi phí tăng nhanh gấp đôi doanh thu (1980–2001)
Biểu đồ: `03_revenue_budget_trend.png`, `03_roi_trend.png`

- Budget thực tăng **3.9%/năm** (95% CI 3.2–4.7%); doanh thu thực chỉ tăng **2.0%/năm** (0.8–3.2%).
- Hệ số thu hồi vốn giảm 1.9%/năm (p = 0.0002). ROI trung vị theo năm giảm rõ (Kendall τ = −0.52, p = 0.0005).
- Tỷ lệ phim lỗ: 32% (1980–1985) → 47% (1992–1999) (Kendall τ = 0.45, p = 0.003).
- Doanh thu danh nghĩa tăng 5.4%/năm, nhưng **63% mức tăng đó là lạm phát**.

*Hai điều cần nói rõ khi trình bày:*
- Số phim/năm trong dataset tăng từ 38 lên ~160 — phản ánh độ phủ của dữ liệu, không phải sản lượng ngành.
- Dữ liệu phim cũ có thể thiên về phim thành công (phim cũ thất bại ít được lưu số liệu) → một phần xu hướng "ROI giảm" có thể do thiên lệch sống sót. Hướng xu hướng nhất quán qua nhiều chỉ số, nhưng độ lớn nên diễn giải thận trọng.

### Insight 12 — "Nobody knows anything" được lượng hóa
Biểu đồ: `12_variance_explained.png`, `12_driver_importance.png`, `12_coefficients.png`

Câu nói nổi tiếng của biên kịch William Goldman (1983) về Hollywood: *"Nobody knows anything."*

Hồi quy OLS log(doanh thu) với **mọi thông tin biết trước khi ra rạp** (budget, thể loại, mùa, MPAA, thời lượng, năm), n = 2,451:
- R² = 0.367; **R² ngoài mẫu (5-fold CV) = 0.357** → mô hình không overfit.
- Thêm thông tin **chỉ biết sau khi ra rạp** (điểm IMDb, số vote, Oscar): R² CV tăng lên 0.609 (+25 điểm %).
- **39% biến thiên vẫn chưa giải thích được.**

**Độ quan trọng từng yếu tố:**

| Yếu tố | R² khi đứng một mình | R² riêng phần (mất khi bỏ ra) |
|---|---|---|
| Budget | **32.7%** | **14.4%** |
| MPAA | 6.2% | 0.4% |
| Thời lượng | 5.8% | 1.1% |
| Mùa | 4.8% | 0.9% |
| Thể loại | 4.7% | 1.4% |
| Năm | 2.9% | 0.0% |

**Tác động riêng (giữ nguyên các yếu tố khác):** độ co giãn budget 0.82 (budget +10% → doanh thu +8%); mùa hè +56%; mùa lễ +21%; thời lượng +10 phút → +14%; G +114% so với R; Horror +50%, Crime −36%, Drama −35% so với Comedy.

*Ý nghĩa cho P04:* trần thực tế của một mô hình tuyến tính tiền phát hành trên bộ đặc trưng này là R² ≈ 0.36 (thang log). Mô hình GBDT của P04 nên được so với baseline này. Nếu P04 đạt R² ~0.6, cần kiểm tra **rò rỉ dữ liệu** (dùng nhầm số vote, điểm, giải thưởng — những thứ chỉ có sau khi phát hành).

### Insight 13 — Blockbuster: vòng tròn khi so kết quả, nhưng có insight ở đầu vào
Biểu đồ: `04_blockbuster_inputs.png`

- `is_blockbuster = ROI ≥ 2.5` (21.5% phim). So doanh thu/ROI giữa blockbuster và không blockbuster chỉ xác nhận lại định nghĩa → đã bỏ kiểm định cũ.
- So sánh **không vòng tròn** (đầu vào):
  - Blockbuster có budget **thấp hơn**: trung vị $13M vs $18M (Mann–Whitney p = 2e−8). Nhãn này dựa trên ROI nên ưu ái phim rẻ — nó đo "hiệu quả vốn", không đo "phim bom tấn" theo nghĩa thông thường.
  - Thời lượng như nhau (104 phút, p = 0.69).
  - Tỷ lệ đạt blockbuster: hè 29%, lễ 21%, ngoài mùa 18%.
- *Gợi ý cho P04:* nhãn P04 dự đoán (ROI ≥ 2.5) có tỷ lệ dương 21.5% → cần xử lý mất cân bằng lớp, và nên đổi tên cho đúng nghĩa (ví dụ "high-ROI").

### Insight 14 — Các nguồn dữ liệu không đo cùng một thứ (Q7)
Biểu đồ: `13_cross_source.png`

Chỉ cohort 2026 có hai nguồn cho cùng một phim:
- **Doanh thu:** OMDB BoxOffice (nội địa Mỹ) vs TMDB revenue (toàn cầu), 93 phim. Nội địa chiếm trung vị 54% toàn cầu (IQR 40–77%), Spearman 0.91. **6 phim có nội địa > toàn cầu — không thể xảy ra** → lỗi dữ liệu: *Her Private Hell, I Love Boosters, Psycho Killer, Super Troopers 3, The Death of Robin Hood, Young Washington*.
- **Điểm đánh giá:** TMDB vote_average vs IMDb rating, 110 phim. TMDB cao hơn **+0.58 điểm** có hệ thống (p = 3e−11); giới hạn đồng thuận 95%: [−1.04, +2.20]; tương quan 0.62. → Không thể dùng thay thế cho nhau mà không hiệu chỉnh.
- So sánh cohort: phim 2026 có ROI trung vị 0.22 (archive 0.37), 45% lỗ (archive 42%). Phim 2026 phát hành T8–9 có hệ số thu hồi chỉ bằng 0.54 lần phim T1–7 (p = 0.086, n = 28) — gợi ý doanh thu các phim mới chưa chốt.

---

## 4. Ánh xạ 12 câu hỏi EDA (slide SOICT)

| Câu hỏi | Trả lời ở | Kết quả chính |
|---|---|---|
| Q1 Giá trị điển hình | 01, 02 | Budget trung vị $17M; doanh thu $20M; ROI 0.37 |
| Q2 Độ bất định | 01, 02, 11 | Std doanh thu $110M > trung bình $58M; std ROI không ổn định |
| Q3 Phân phối phù hợp | 08, 11 | Thân lognormal lệch trái; đuôi power-law α = 3.47 (doanh thu), 2.74 (hệ số thu hồi) |
| Q4 Tác động khi thay đổi | 05, 10 | Budget +10% → doanh thu +9.6% (đơn biến), +8% (đa biến) |
| Q5 Tác động yếu tố | 04, 06, 07, 09 | Oscar ×4.7; hè ×1.67; thể loại η² = 4.7% |
| Q6 Yếu tố quan trọng | 12 | Budget áp đảo (R² riêng 14.4%); thể loại, thời lượng, mùa ~1% mỗi yếu tố |
| Q7 Tương đương giữa nguồn | 13 | TMDB cao hơn IMDb +0.58; 6 phim nội địa > toàn cầu |
| Q8 Hàm phù hợp nhất | 05, 12 | Revenue ≈ A · Budget^0.96 (hàm lũy thừa, tuyến tính trên log-log) |
| Q9 Thiết lập tốt nhất | 07, 09, 10 | Horror/Animation, phát hành tháng 6–7, rating G/PG, tránh budget $23–46M |
| Q10 Tín hiệu thời gian | 03, 09 | Budget thực +3.9%/năm > doanh thu +2.0%/năm; mùa vụ mạnh |
| Q11 Cấu trúc đa biến | 05, 12 | Pearson vs Spearman khác nhiều (Profit–ROI 0.48 vs 0.89) → outlier chi phối |
| Q12 Outliers | 02, 08, 11 | E.T. ROI 74.5x; Trojan War $309; *Obsession* (2026) 692x cần kiểm tra |

---

## 5. Vấn đề chất lượng dữ liệu phát hiện được (gửi P01/P02)

1. **Ngày phát hành giả:** `gold_builder.py` đặt `date_key = YYYY0101` cho toàn bộ 2,461 phim archive. Mọi phân tích theo tháng/mùa trên Gold đều sai. Ngày thật có trong cột `released` của Bronze Kaggle nhưng bị bỏ ở Silver.
2. **`vote_average` mang hai nghĩa:** điểm IMDb (Kaggle) ở phim archive, điểm TMDB ở phim 2026. Hai thang lệch nhau ~0.58 điểm.
3. **Cột chỉ có ở 2026:** `popularity` (158), `imdb_votes` (112), `metascore` (98), `box_office_omdb` (93). Tính tương quan trên toàn bảng sẽ trộn hai tập phim khác nhau.
4. **`is_blockbuster` định nghĩa bằng ROI ≥ 2.5** → không dùng làm biến giải thích cho doanh thu/ROI; tên gọi dễ gây hiểu nhầm.
5. **OMDB BoxOffice > TMDB revenue** ở 6 phim (nội địa không thể lớn hơn toàn cầu).
6. **Doanh thu 2026 có thể chưa chốt** (crawl 26/09/2026); *Obsession* (budget $0.75M → $520M, ROI 692x) cần kiểm tra lại nguồn.
7. Chỉ 17 phim archive có `franchise_key` → không đủ để phân tích franchise trên dữ liệu tài chính lịch sử (lưu ý cho P08).
8. **P01 nối nhầm 23 phim (0.9%) sang `tmdb_id` của phim khác** (ví dụ *Harry Potter and the Sorcerer's Stone* → *Chamber of Secrets*, *Ghostbusters* → *Ghost*). Chi tiết và danh sách: `src/03_eda_analytics/extra/README.md` (E6).

---

## 6. Câu hỏi phản biện có thể gặp — gợi ý trả lời

1. **"Sao bỏ 158 phim 2026?"** — Không bỏ, mà tách riêng. Khác nguồn, khác thời đại (không quy đổi lạm phát được chung), doanh thu chưa chốt. Trộn vào làm sai lệch: một phim 2026 làm std ROI tăng gấp 3.
2. **"p-value nhỏ vậy, có chắc không?"** — Với n lớn, p nhỏ là dễ. Chúng em luôn báo effect size: ví dụ thể loại p = 1e−21 nhưng chỉ giải thích 4.7%.
3. **"Kiểm định nhiều lần thì có bị dương tính giả không?"** — Có khoảng 30 kiểm định. Ngưỡng Bonferroni ≈ 0.05/30 ≈ 0.0017. Các kết luận chính (Oscar, mùa hè, chữ U, xu hướng, thể loại) có p < 1e−4, vẫn vững. Các kết quả p trong khoảng 0.002–0.05 (Horror +50%, mùa lễ +21% trong mô hình đa biến, MPAA Kruskal p = 0.01) nên xem là *gợi ý*.
4. **"Giả định ANOVA có thỏa không?"** — Kiểm tra bằng Levene; với doanh thu thì thỏa (p = 0.11). Với ROI thì không (p = 0.002) nên dùng thêm Alexander–Govern và Kruskal–Wallis; ba kiểm định đồng thuận.
5. **"Sao không kết luận chắc là power-law?"** — Vì kiểm định Vuong không phân biệt được với lognormal (p = 0.39–0.52). Khẳng định chắc được là đuôi dày và không phải exponential. Đây đúng là khuyến nghị của Clauset 2009.
6. **"Oscar làm tăng doanh thu à?"** — Là liên hệ, không phải nhân quả; có thể ngược chiều hoặc do chất lượng phim. Đã loại trừ phần do budget/thể loại/mùa/MPAA.
7. **"Sao không kiểm định blockbuster?"** — Vì nhãn định nghĩa từ ROI → vòng tròn. Thay vào đó so đầu vào: blockbuster có budget thấp hơn.
8. **"Survivorship bias ảnh hưởng gì?"** — Phim thất bại nặng/không ra rạp không có trong dữ liệu → ROI nhóm budget thấp và phim cũ bị đánh giá cao. Đã ghi rõ ở từng insight bị ảnh hưởng.
9. **"Tháng phát hành lấy ở đâu?"** — Từ Bronze, vì Gold để ngày 01/01. Khớp dòng bằng `kaggle_key − 1`, phủ 99.9%.
10. **"Kết quả giúp gì cho nhóm?"** — Baseline R² 0.36 cho P04; danh sách đặc trưng tiền phát hành và đặc trưng rò rỉ; danh sách lỗi dữ liệu cho P01/P02; bảng phân tích làm giàu và JSON số liệu cho P10.

---

## 7. Giới hạn

- Dữ liệu tài chính lịch sử chỉ là một tập con (~2,461 phim 1980–2001, 96% phát hành tại Mỹ), không phải toàn bộ ngành.
- Budget chỉ là chi phí sản xuất (không có marketing); doanh thu là doanh thu phòng vé toàn cầu, gồm cả các lần chiếu lại.
- CPI Mỹ được dùng cho doanh thu toàn cầu (xấp xỉ).
- Mọi kết quả là quan sát, không phải nhân quả.
- Mô hình OLS tuyến tính trên log; quan hệ phi tuyến (ví dụ chữ U) chỉ được mô tả, chưa đưa vào mô hình.

---

## 8. Tài liệu tham khảo

- Clauset, A., Shalizi, C. R., & Newman, M. E. J. (2009). Power-law distributions in empirical data. *SIAM Review*, 51(4), 661–703.
- Vuong, Q. H. (1989). Likelihood ratio tests for model selection and non-nested hypotheses. *Econometrica*, 57(2), 307–333.
- De Vany, A., & Walls, W. D. (1999). Uncertainty in the movie industry: Does star power reduce the terror of the box office? *Journal of Cultural Economics*, 23(4), 285–318.
- De Vany, A., & Walls, W. D. (2002). Does Hollywood make too many R-rated movies? Risk, stochastic dominance, and the illusion of expectation. *Journal of Business*, 75(3), 425–451.
- Goldman, W. (1983). *Adventures in the Screen Trade*. Warner Books.
- Alexander, R. A., & Govern, D. M. (1994). A new and simpler approximation for ANOVA under variance heterogeneity. *Journal of Educational Statistics*, 19(2), 91–101.
- MacKinnon, J. G., & White, H. (1985). Some heteroskedasticity-consistent covariance matrix estimators with improved finite sample properties. *Journal of Econometrics*, 29(3), 305–325.
- Bland, J. M., & Altman, D. G. (1986). Statistical methods for assessing agreement between two methods of clinical measurement. *The Lancet*, 327(8476), 307–310.
- U.S. Bureau of Labor Statistics. Consumer Price Index for All Urban Consumers (CPI-U), annual average.

---

## 9. Phân tích mở rộng

7 phân tích bổ sung (danh mục phim Monte Carlo, star/director power, 32 triệu lượt đánh giá MovieLens, khoảng dự báo, độ nhạy, pháp y dữ liệu, công cụ what-if tương tác) nằm trong `src/03_eda_analytics/extra/` — đọc `extra/README.md`.
