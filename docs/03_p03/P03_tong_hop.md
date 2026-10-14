# P03 — TỔNG HỢP TOÀN BỘ: Movie EDA & Box Office Power-Law Dynamics

> **IT4930 — Nhóm 4 — Movie Intelligence Platform**
> Tập dữ liệu: 2,461 phim phát hành 1980–2001 (cohort chính) + 158 phim 2026 (phân tích riêng)
> Mọi con số từ `p03_key_findings.json` và `extra_findings.json`, tái tạo bằng `run_all.py` + `run_extra.py`

---

## MỤC LỤC

- [A. PHẦN CHÍNH — 13 Script, 30 Biểu đồ, 14 Insight](#a-phần-chính)
  - [01. Phân phối Budget / Revenue / Profit](#01-phân-phối-budget--revenue--profit)
  - [02. ROI — Hệ số thu hồi vốn](#02-roi--hệ-số-thu-hồi-vốn)
  - [03. Xu hướng theo thời gian (1980–2001)](#03-xu-hướng-theo-thời-gian)
  - [04. So sánh nhóm: Oscar, Blockbuster](#04-so-sánh-nhóm)
  - [05. Mối quan hệ giữa các biến](#05-mối-quan-hệ-giữa-các-biến)
  - [06. Kiểm định giả thuyết: Oscar](#06-kiểm-định-giả-thuyết-oscar)
  - [07. ANOVA thể loại](#07-anova-thể-loại)
  - [08. Pareto & tập trung lợi nhuận](#08-pareto--tập-trung-lợi-nhuận)
  - [09. Hiệu ứng mùa phát hành](#09-hiệu-ứng-mùa-phát-hành)
  - [10. Nghịch lý kinh phí (Budget Paradox)](#10-nghịch-lý-kinh-phí)
  - [11. Power-law & đuôi dày](#11-power-law--đuôi-dày)
  - [12. Mô hình đa biến — Revenue drivers](#12-mô-hình-đa-biến)
  - [13. Đối chiếu nguồn dữ liệu](#13-đối-chiếu-nguồn-dữ-liệu)
- [B. PHẦN MỞ RỘNG (EXTRA) — 7 Script, 6 Biểu đồ + 1 Tool](#b-phần-mở-rộng)
  - [E1. Mô phỏng danh mục phim (Monte Carlo)](#e1-mô-phỏng-danh-mục-phim)
  - [E2. Star & Director Power](#e2-star--director-power)
  - [E3. 32 triệu lượt đánh giá MovieLens](#e3-movielens-32m)
  - [E4. Khoảng dự báo — "Nobody knows anything"](#e4-khoảng-dự-báo)
  - [E5. Kiểm tra độ nhạy (Robustness)](#e5-kiểm-tra-độ-nhạy)
  - [E6. Pháp y dữ liệu (Data Forensics)](#e6-pháp-y-dữ-liệu)
  - [E7. Công cụ What-if tương tác](#e7-công-cụ-what-if)
- [C. TỔNG HỢP 14 INSIGHT CHÍNH](#c-tổng-hợp-14-insight)
- [D. ÁNH XẠ 12 CÂU HỎI EDA (SOICT)](#d-ánh-xạ-12-câu-hỏi-eda)
- [E. VẤN ĐỀ CHẤT LƯỢNG DỮ LIỆU](#e-vấn-đề-chất-lượng-dữ-liệu)
- [F. CÂU HỎI PHẢN BIỆN](#f-câu-hỏi-phản-biện)

---

<a id="a-phần-chính"></a>
## A. PHẦN CHÍNH — 13 Script, 30 Biểu đồ, 14 Insight

---

<a id="01-phân-phối-budget--revenue--profit"></a>
### 01. Phân phối Budget / Revenue / Profit

**Script:** `01_distribution.py` — Khảo sát phân phối ba biến tài chính cơ bản.

#### Biểu đồ 1: Phân phối Budget
![Phân phối Budget](../../src/03_eda_analytics/outputs/figures/01_budget_distribution.png)

**Giải thích:** Histogram cho thấy budget phân bố lệch phải rất mạnh. Phần lớn phim có budget dưới $30M, với một số ít phim đắt đỏ kéo dài phần đuôi.

**Số liệu:**
- Budget trung vị: **$17M** — phim điển hình
- Budget trung bình: **$24.5M** — gấp 1.44 lần trung vị do bị phim đắt kéo lên
- Khoảng: $100K → $200M (gấp 2,000 lần)
- Skewness: 2.08 (lệch phải mạnh)

---

#### Biểu đồ 2: Phân phối Revenue
![Phân phối Revenue](../../src/03_eda_analytics/outputs/figures/01_revenue_distribution.png)

**Giải thích:** Doanh thu còn lệch hơn budget nhiều lần. Trung bình gấp gần 3 lần trung vị, cho thấy một nhóm nhỏ phim siêu hit chi phối tổng doanh thu.

**Số liệu:**
- Doanh thu trung vị: **$19.9M**
- Doanh thu trung bình: **$58.5M** (gấp 2.9 lần trung vị)
- Khoảng: $309 (*Trojan War*) → $2.2 tỷ (*Titanic*)
- Skewness: 6.04, Kurtosis: 73.7 — đuôi cực dày

---

#### Biểu đồ 3: Phân phối Profit
![Phân phối Profit](../../src/03_eda_analytics/outputs/figures/01_profit_distribution.png)

**Giải thích:** Lợi nhuận lệch nhất trong ba biến. Trung bình ($34M) gấp **8.8 lần** trung vị ($3.9M). Điều này cho thấy phim điển hình chỉ lãi rất ít, trong khi một nhóm nhỏ phim lãi khổng lồ kéo trung bình lên.

> **Insight #1:** Dùng trung bình để mô tả ngành phim là sai lầm — trung bình mô tả "phim may mắn", trung vị mô tả "phim điển hình".

---

<a id="02-roi--hệ-số-thu-hồi-vốn"></a>
### 02. ROI — Hệ số thu hồi vốn

**Script:** `02_roi_analysis.py` — Phân tích hệ số thu hồi vốn (ROI = revenue/budget − 1).

#### Biểu đồ 4: Histogram ROI
![Histogram ROI](../../src/03_eda_analytics/outputs/figures/02_roi_histogram.png)

**Giải thích:** ROI phân bố với đỉnh ở khoảng 0 (hòa vốn trên giấy) và đuôi phải rất dài. Phần lớn phim có ROI thấp, nhưng vài phim siêu hit đạt ROI hàng chục lần.

---

#### Biểu đồ 5: Phân loại ROI (Pie chart)
![Phân loại ROI](../../src/03_eda_analytics/outputs/figures/02_roi_pie.png)

**Giải thích:** Chia phim thành 4 nhóm theo ngưỡng kinh tế:

| Nhóm | Tỷ lệ | Ý nghĩa |
|---|---|---|
| Lỗ trên giấy (ROI < 0) | **41.9%** | Doanh thu < budget |
| Lãi trên giấy, có thể lỗ thật (0 ≤ ROI < 1.5) | **26.9%** | Doanh thu chưa đủ bù chi phí marketing + phần rạp giữ |
| Lãi thật (1.5 ≤ ROI < 5) | **20.2%** | Vượt ngưỡng hòa vốn thật (~2.5× budget) |
| Siêu lãi (ROI ≥ 5) | **11.0%** | Hit lớn |

> **INSIGHT: 69% phim chưa hòa vốn thật** (doanh thu < 2.5× budget, tính cả marketing và phần rạp giữ). Chỉ ~31% phim thực sự có lãi.

---

#### Biểu đồ 6: Boxplot ROI với Outliers
![Boxplot ROI](../../src/03_eda_analytics/outputs/figures/02_roi_boxplot_outliers.png)

**Giải thích:** Boxplot cho thấy phân phối ROI nén ở phần thân (Q1 = −0.52, Q3 = 2.04) nhưng outlier kéo rất xa. Top 5 ROI:

1. *E.T.* (1982): ROI **74.5x** — budget $10.5M, doanh thu $793M
2. *The Full Monty* (1997): **72.7x** — $3.5M → $258M
3. *Friday the 13th* (1980): **71.3x** — $0.55M → $40M
4. *Four Weddings and a Funeral* (1994): **54.8x**
5. *Hollywood Shuffle* (1987): **51.3x** — budget chỉ $100K

> **INSIGHT:** Phim siêu lãi hầu hết có budget thấp — đây là "vé số" của ngành phim.

---

<a id="03-xu-hướng-theo-thời-gian"></a>
### 03. Xu hướng theo thời gian (1980–2001)

**Script:** `03_time_trends.py` — Phân tích xu hướng tài chính theo năm (quy về USD thực 2001 bằng CPI-U).

#### Biểu đồ 7: Xu hướng Revenue & Budget theo năm
![Xu hướng Revenue & Budget](../../src/03_eda_analytics/outputs/figures/03_revenue_budget_trend.png)

**Giải thích:** Hai đường xu hướng cho thấy chi phí sản xuất tăng nhanh hơn doanh thu:
- Budget thực tăng **+3.9%/năm** (CI 3.2–4.7%)
- Doanh thu thực chỉ tăng **+2.0%/năm** (CI 0.8–3.2%)
- 63% mức tăng doanh thu danh nghĩa là do lạm phát

---

#### Biểu đồ 8: Xu hướng ROI theo năm
![Xu hướng ROI](../../src/03_eda_analytics/outputs/figures/03_roi_trend.png)

**Giải thích:** ROI trung vị giảm đều theo thời gian (Kendall τ = −0.52, p = 0.0005). Tỷ lệ phim lỗ tăng từ 32% (1980–1985) lên 47% (1992–1999).

> **INSIGHT:** Chi phí tăng nhanh gấp đôi doanh thu → ngành phim ngày càng khó kiếm lời. Hệ số thu hồi vốn giảm −1.9%/năm.

---

#### Biểu đồ 9: Số phim theo năm
![Số phim theo năm](../../src/03_eda_analytics/outputs/figures/03_films_per_year.png)

**Giải thích:** Số phim trong dataset tăng từ 38 (1980) lên ~160 (2001). Đây phản ánh độ phủ của dữ liệu, không phải sản lượng toàn ngành. Lưu ý: phim cũ thất bại ít được lưu số liệu → **thiên lệch sống sót** khiến ROI nhóm phim cũ bị đánh giá cao hơn thực tế.

---

<a id="04-so-sánh-nhóm"></a>
### 04. So sánh nhóm: Oscar, Blockbuster

**Script:** `04_group_comparison.py` — So sánh doanh thu giữa các nhóm phim.

#### Biểu đồ 10: So sánh Oscar
![So sánh Oscar](../../src/03_eda_analytics/outputs/figures/04_oscar_comparison.png)

**Giải thích:** Phim Oscar (167 phim) có doanh thu trung vị **$90M** so với $18M của phim không Oscar — gấp **5.6 lần** (trung bình hình học). Phim Oscar cũng có budget cao hơn 1.4 lần, nên một phần chênh lệch là do budget.

Sau khi kiểm soát budget, năm, thể loại, mùa, MPAA → vẫn gấp **×4.7** (CI 3.9–5.7, p ≈ 3e−56).

> **INSIGHT:** Oscar gắn với doanh thu cao hơn ~4.7 lần ngay cả khi kiểm soát nhiễu. Nhưng đây là **liên hệ, không phải nhân quả**. Oscar là thông tin sau phát hành → không được dùng làm đặc trưng cho mô hình dự báo (P04).

---

#### Biểu đồ 11: Đầu vào của Blockbuster
![Blockbuster Inputs](../../src/03_eda_analytics/outputs/figures/04_blockbuster_inputs.png)

**Giải thích:** `is_blockbuster` = ROI ≥ 2.5 (21.5% phim). So doanh thu giữa blockbuster và không blockbuster là **vòng tròn** (kết quả đúng theo định nghĩa). Thay vào đó, so sánh **đầu vào**:
- Blockbuster có budget **thấp hơn**: trung vị $13M vs $18M (p = 2e−8)
- Thời lượng: như nhau (104 phút)
- Tỷ lệ blockbuster: hè 29% > lễ 21% > ngoài mùa 18%

> **INSIGHT:** Nhãn "blockbuster" dựa trên ROI nên ưu ái phim rẻ — nó đo hiệu quả vốn, không đo "phim bom tấn" theo nghĩa thông thường. Gợi ý cho P04: tỷ lệ dương 21.5% → cần xử lý mất cân bằng lớp.

---

<a id="05-mối-quan-hệ-giữa-các-biến"></a>
### 05. Mối quan hệ giữa các biến

**Script:** `05_relationships.py` — Phân tích tương quan và quan hệ giữa các biến.

#### Biểu đồ 12: Budget vs Revenue (Log-Log)
![Budget vs Revenue](../../src/03_eda_analytics/outputs/figures/05_budget_vs_revenue.png)

**Giải thích:** Scatter plot trên thang log cho thấy quan hệ gần tuyến tính. Đường hồi quy có **độ co giãn 0.96** (CI 0.89–1.02): budget tăng 10% → doanh thu tăng khoảng 9.6%. CI chứa 1 → doanh thu gần tỷ lệ thuận với budget → ROI trung bình **không** phụ thuộc budget.

**Spearman(budget, ROI) = −0.02 (p = 0.37):** không có quan hệ giữa budget và ROI.

---

#### Biểu đồ 13: Correlation Heatmap
![Correlation Heatmap](../../src/03_eda_analytics/outputs/figures/05_correlation_heatmap.png)

**Giải thích:** Ma trận tương quan cho thấy:
- **Budget–Revenue:** Spearman 0.57 (quan hệ vừa)
- **Budget–ROI:** −0.02 (gần như không có)
- **Profit–ROI:** Pearson 0.48 vs Spearman 0.89 → chênh lệch lớn nhất → outlier chi phối Pearson

> **INSIGHT:** Cần dùng Spearman thay vì Pearson khi dữ liệu có outlier. Pearson(budget, ROI) = −0.09 (p < 0.001) nhưng đây chỉ vì vài phim siêu rẻ có ROI khổng lồ.

---

#### Biểu đồ 14: Rating vs Revenue
![Rating vs Revenue](../../src/03_eda_analytics/outputs/figures/05_rating_vs_revenue.png)

**Giải thích:** Điểm IMDb có tương quan yếu với doanh thu (Spearman 0.25, Pearson trên log 0.23). Điểm đánh giá không phải yếu tố dự báo doanh thu mạnh.

---

<a id="06-kiểm-định-giả-thuyết-oscar"></a>
### 06. Kiểm định giả thuyết: Oscar

**Script:** `06_hypothesis_oscar.py` — Kiểm định t-test cho chênh lệch doanh thu Oscar.

#### Biểu đồ 15: T-test Oscar
![T-test Oscar](../../src/03_eda_analytics/outputs/figures/06_ttest_oscar.png)

**Giải thích:** Phân phối doanh thu (log) của phim Oscar và không Oscar rất khác biệt:
- Welch t = 15.0, p = 5e−35
- Mann–Whitney p = 1e−33
- Cohen's d = 0.97 (hiệu ứng lớn)
- Doanh thu trung vị: **$90M** (Oscar) vs **$18M** (không Oscar)

Đã kiểm soát budget + năm + thể loại + mùa + MPAA: vẫn ×4.7 (p = 3e−56, R² mô hình = 0.40).

---

<a id="07-anova-thể-loại"></a>
### 07. ANOVA thể loại

**Script:** `07_genre_analysis.py` — So sánh doanh thu và ROI giữa 8 thể loại chính.

#### Biểu đồ 16: ANOVA kết quả
![Genre ANOVA](../../src/03_eda_analytics/outputs/figures/07_genre_anova.png)

**Giải thích:** Box plot doanh thu (log) theo thể loại. ANOVA F = 16.8, p = 1e−21, nhưng **η² = 4.7%** — thể loại chỉ giải thích 4.7% biến thiên doanh thu; 95% còn lại nằm *trong* từng thể loại.

---

#### Biểu đồ 17: Tukey HSD — Các cặp khác biệt
![Genre Tukey](../../src/03_eda_analytics/outputs/figures/07_genre_tukey.png)

**Giải thích:** 13/28 cặp khác biệt có ý nghĩa về doanh thu, 8/28 về ROI. Khác biệt chủ yếu là Crime/Drama thấp hơn Action/Animation/Comedy/Horror.

---

#### Biểu đồ 18: Bản đồ Rủi ro – Lợi nhuận theo thể loại
![Genre Risk-Return](../../src/03_eda_analytics/outputs/figures/07_genre_risk_return.png)

**Giải thích:** Bubble chart với trục X = % lỗ (rủi ro), trục Y = % siêu lãi (phần thưởng), kích thước = số phim:

| Thể loại | n | % Lỗ | ROI trung vị | % Siêu lãi | Budget trung vị |
|---|---|---|---|---|---|
| **Horror** | 106 | **30%** (thấp nhất) | 1.25 | **20%** (cao nhất) | **$9M** (rẻ nhất) |
| Animation | 72 | 36% | **1.57** (cao nhất) | 14% | $35M |
| Action | 592 | 37% | 0.58 | 9% | $32M |
| Comedy | 776 | 40% | 0.35 | 13% | $19M |
| Biography | 102 | 45% | 0.25 | 10% | $24M |
| Adventure | 158 | 47% | 0.10 | 11% | $29M |
| Drama | 393 | 49% | 0.06 | 11% | $21M |
| **Crime** | 211 | **51%** (cao nhất) | **−0.06** (thấp nhất) | **4%** (thấp nhất) | $19M |

> **INSIGHT:** Horror là "cổ phiếu tốt nhất": budget thấp nhất, ít lỗ nhất, nhiều siêu hit nhất. Crime/Drama tệ nhất. Tuy nhiên, thể loại chỉ giải thích 4.7% biến thiên → "có ý nghĩa thống kê" ≠ "quan trọng thực tế".

---

<a id="08-pareto--tập-trung-lợi-nhuận"></a>
### 08. Pareto & Tập trung lợi nhuận

**Script:** `08_pareto.py` — Phân tích sự tập trung (winner-take-all).

#### Biểu đồ 19: Pareto Revenue
![Pareto Revenue](../../src/03_eda_analytics/outputs/figures/08_pareto_revenue.png)

**Giải thích:** Đường Lorenz so sánh phân phối đều với thực tế:
- **Gini budget = 0.45** → đầu vào đã không đều
- **Gini doanh thu = 0.68** → đầu ra còn lệch hơn nhiều
- Top 20% phim chiếm 71% doanh thu (gần quy tắc 80/20)
- Top 10% phim chiếm 52%, top 1% chiếm 12%

> **INSIGHT:** Thị trường khuếch đại chênh lệch: Gini 0.45 → 0.68. Doanh thu phim bất bình đẳng hơn thu nhập của gần như mọi quốc gia (Gini thu nhập thường 0.25–0.65).

---

#### Biểu đồ 20: Tập trung lợi nhuận
![Profit Concentration](../../src/03_eda_analytics/outputs/figures/08_profit_concentration.png)

**Giải thích:** Đường tích lũy lợi nhuận:
- Tổng lợi nhuận ròng: **$83.6 tỷ**
- **25 phim (top 1%) tạo 19%** tổng lợi nhuận
- **246 phim (top 10%) tạo 76%**
- 1,430 phim có lãi (58%) tạo ra **115%** lợi nhuận → 42% phim lỗ xóa đi 15%

> **INSIGHT: Winner-take-all** — ngành phim sống nhờ danh mục: cần nhiều "vé số" để có vài phim thắng lớn bù lỗ cho phần còn lại.

---

#### Biểu đồ 21: Summary Dashboard
![Summary Dashboard](../../src/03_eda_analytics/outputs/figures/08_summary_dashboard.png)

**Giải thích:** Dashboard tổng hợp 6 chỉ số chính: phân phối doanh thu, ROI, Lorenz, phân loại lãi/lỗ.

---

<a id="09-hiệu-ứng-mùa-phát-hành"></a>
### 09. Hiệu ứng mùa phát hành

**Script:** `09_season.py` — Phân tích ảnh hưởng của tháng/mùa phát hành.

*Lưu ý: tháng phát hành được khôi phục từ Bronze vì Gold đặt mọi phim vào 01/01.*

#### Biểu đồ 22: Hồ sơ tháng phát hành
![Month Profile](../../src/03_eda_analytics/outputs/figures/09_month_profile.png)

**Giải thích:** Biểu đồ theo 12 tháng cho thấy:
- **Tháng 6 tốt nhất:** lỗ chỉ 24%, ROI trung vị 1.35, doanh thu trung bình hình học $41M
- **Tháng 9–10 tệ nhất:** lỗ 51–52%, ROI trung vị âm (dump months)
- ANOVA 12 tháng: p = 8e−29 (doanh thu), Kruskal p = 4e−15 (ROI)

---

#### Biểu đồ 23: T-test mùa vụ
![Season T-test](../../src/03_eda_analytics/outputs/figures/09_season_ttest.png)

**Giải thích:** So sánh phim hè/lễ với phim ngoài mùa:

| So sánh | Doanh thu | Khi giữ nguyên budget |
|---|---|---|
| **Hè (T5–7)** | ×2.44 (p = 5e−22) | **×1.67** (p = 6e−12) |
| **Lễ (T11–12)** | ×1.98 (p = 4e−11) | **×1.30** (p = 0.002) |

> **INSIGHT:** Mùa hè có hiệu ứng thật, không chỉ do hãng xếp phim lớn vào hè. Budget phim hè cao hơn 47%, nhưng khi giữ nguyên budget, phim hè vẫn thu tốt hơn ×1.67.

---

<a id="10-nghịch-lý-kinh-phí"></a>
### 10. Nghịch lý kinh phí (Budget Paradox)

**Script:** `10_budget_paradox.py` — Phân tích ROI theo thập phân vị budget.

#### Biểu đồ 24: Budget Deciles
![Budget Deciles](../../src/03_eda_analytics/outputs/figures/10_budget_deciles.png)

**Giải thích:** Chia 2,461 phim thành 10 nhóm bằng nhau theo budget:

| Budget | ROI trung vị | % Lỗ | % Siêu lãi | Độ phân tán |
|---|---|---|---|---|
| **< $5M** | **1.22** | 34% | **26%** | **1.95** (cao nhất) |
| $23–28M | −0.01 | **51%** | 11% | 1.45 |
| $28–34M | 0.06 | 48% | 7% | 1.19 |
| $34–46M | 0.21 | 47% | 9% | 1.36 |
| **> $65M** | 0.81 | **31%** (thấp nhất) | 5% | **1.05** (thấp nhất) |

- Vùng giữa ($23–46M) lỗ 49% so với 32% ở hai đầu: **odds ratio = 2.0**, p = 1e−8
- Spearman(budget, ROI) = −0.02 (p = 0.37): không có quan hệ tuyến tính
- Độ phân tán giảm đều khi budget tăng (ρ = −0.92)

> **INSIGHT: Hình chữ U** — phim rẻ = "vé số" (lãi cao, rủi ro cao), phim đắt = "cược có bảo hiểm" (ổn định, ít siêu lãi), **phim kinh phí trung bình = tệ nhất** (không đủ rẻ để có upside, không đủ lớn để có sức marketing).

---

<a id="11-power-law--đuôi-dày"></a>
### 11. Power-law & Đuôi dày

**Script:** `11_powerlaw.py` — Kiểm định power-law theo phương pháp Clauset–Shalizi–Newman (2009).

#### Biểu đồ 25: CCDF Power-law
![Power-law CCDF](../../src/03_eda_analytics/outputs/figures/11_powerlaw_ccdf.png)

**Giải thích:** Complementary CDF trên thang log-log. Đường thẳng (trên log-log) ở phần đuôi = power-law.

| Biến | xmin | Đuôi | α (±SE) | GoF p | vs Lognormal | vs Exponential |
|---|---|---|---|---|---|---|
| Revenue (USD 2001) | $305M | 129 phim (5%) | 3.47 ± 0.22 | **0.19** (dat) | không phân biệt (p=0.52) | không phân biệt (p=0.38) |
| **Revenue/Budget** | 6.5× | 250 phim (10%) | **2.74 ± 0.11** | **0.87** (dat) | không phân biệt (p=0.39) | **power-law tốt hơn** (p=0.006) |

**Ý nghĩa α:**
- α > 3 → trung bình và phương sai hữu hạn
- **2 < α < 3** → trung bình hữu hạn nhưng **phương sai vô hạn** (lý thuyết)
- α < 2 → ngay cả trung bình cũng vô hạn

> **INSIGHT:** Revenue/budget có α = 2.74 < 3 → **phương sai vô hạn lý thuyết** → ROI trung bình và std ROI không bền vững (thêm/bớt một phim có thể thay đổi đáng kể). Đây là lý do toán học khiến ngành phim không thể dự báo chính xác.

---

#### Biểu đồ 26: Mean Instability
![Mean Instability](../../src/03_eda_analytics/outputs/figures/11_mean_instability.png)

**Giải thích:** Khi lấy mẫu 500 phim ngẫu nhiên nhiều lần, dải dao động 90% của ROI trung bình rộng 0.64, nhưng ROI trung vị chỉ dao động 0.32 → trung vị ổn định gấp đôi trung bình. Một phim duy nhất (*Obsession*, 2026, ROI 692x) làm std ROI tăng từ 5.3 → 14.5.

---

<a id="12-mô-hình-đa-biến"></a>
### 12. Mô hình đa biến — Revenue Drivers

**Script:** `12_revenue_drivers.py` — OLS hồi quy doanh thu theo mọi yếu tố biết trước khi ra rạp.

#### Biểu đồ 27: Phương sai giải thích
![Variance Explained](../../src/03_eda_analytics/outputs/figures/12_variance_explained.png)

**Giải thích:** So sánh R² của mô hình tiền phát hành và mô hình đầy đủ:
- **Tiền phát hành** (budget, thể loại, mùa, MPAA, thời lượng, năm): R² = **0.367**, CV R² = **0.357**
- **Thêm thông tin sau phát hành** (IMDb, votes, Oscar): R² = **0.616**, CV R² = **0.609**
- **39% biến thiên vẫn chưa giải thích được**

> **INSIGHT: "Nobody knows anything" được lượng hóa** — mọi thông tin biết trước khi ra rạp chỉ giải thích 36% biến thiên doanh thu.

---

#### Biểu đồ 28: Độ quan trọng từng yếu tố
![Driver Importance](../../src/03_eda_analytics/outputs/figures/12_driver_importance.png)

**Giải thích:**

| Yếu tố | R² khi đứng một mình | R² riêng phần |
|---|---|---|
| **Budget** | **32.7%** | **14.4%** |
| MPAA | 6.2% | 0.4% |
| Thời lượng | 5.8% | 1.1% |
| Mùa | 4.8% | 0.9% |
| Thể loại | 4.7% | 1.4% |
| Năm | 2.9% | 0.0% |

Budget áp đảo hoàn toàn; các yếu tố khác chỉ thêm ~1% mỗi cái.

---

#### Biểu đồ 29: Hệ số hồi quy
![Coefficients](../../src/03_eda_analytics/outputs/figures/12_coefficients.png)

**Giải thích:** Tác động riêng (giữ nguyên các yếu tố khác):

| Yếu tố | Tác động |
|---|---|
| Budget +10% | Doanh thu +8% |
| Mùa hè | **+56%** |
| Mùa lễ | +21% |
| Thời lượng +10 phút | +14% |
| MPAA G (vs R) | **+114%** |
| Horror (vs Comedy) | +50% |
| Crime (vs Comedy) | −36% |
| Drama (vs Comedy) | −35% |

> **INSIGHT:** Phim R chiếm 53% số phim nhưng lãi kém nhất. Phim G: +114% doanh thu so với R khi cùng điều kiện (CI +30% → +253%, p = 0.003). Phim G/PG mở cho khán giả gia đình = thị trường lớn hơn.

---

<a id="13-đối-chiếu-nguồn-dữ-liệu"></a>
### 13. Đối chiếu nguồn dữ liệu

**Script:** `13_cross_source.py` — So sánh giữa các nguồn (chỉ cohort 2026 có hai nguồn song song).

#### Biểu đồ 30: Cross-Source Comparison
![Cross Source](../../src/03_eda_analytics/outputs/figures/13_cross_source.png)

**Giải thích:** 4 panel:
1. **Doanh thu nội địa vs toàn cầu (93 phim):** nội địa chiếm trung vị 54% toàn cầu, Spearman 0.91. **6 phim có nội địa > toàn cầu — không thể xảy ra** → lỗi dữ liệu.
2. **TMDB vs IMDb rating (110 phim):** TMDB cao hơn +0.58 điểm (p = 3e−11). Bland-Altman: giới hạn đồng thuận [−1.04, +2.20]. Hai thang không thể dùng thay thế nhau.
3. **So sánh hai cohort:** archive ROI trung vị 0.37, 2026 ROI 0.22.

> **INSIGHT:** `vote_average` mang hai nghĩa khác nhau (IMDb ở archive, TMDB ở 2026) — cần ghi rõ khi phân tích.

---

<a id="b-phần-mở-rộng"></a>
## B. PHẦN MỞ RỘNG (EXTRA) — 7 Script, 6 Biểu đồ + 1 Tool

Mã nguồn: `src/03_eda_analytics/extra/`. Chạy: `python src/03_eda_analytics/extra/run_extra.py` (~30 giây).

---

<a id="e1-mô-phỏng-danh-mục-phim"></a>
### E1. Mô phỏng danh mục phim (Monte Carlo)

**Script:** `e1_portfolio_simulation.py` — Mô phỏng 20,000 danh mục cho mỗi kích thước N (rút ngẫu nhiên có hoàn lại từ 2,461 phim thật, USD 2001).

#### Biểu đồ E1: Portfolio Simulation
![Portfolio Simulation](../../src/03_eda_analytics/extra/outputs/figures/e1_portfolio_simulation.png)

**Giải thích:** 3 panel:
- **Panel trái:** Dải ROI (P5–P95) thu hẹp khi N tăng → đa dạng hóa giảm rủi ro
- **Panel giữa:** P(lỗ) giảm nhanh theo N
- **Panel phải:** So sánh 3 nhóm budget (phim rẻ/trung bình/đắt)

| Số phim N | P(lỗ) | ROI trung vị |
|---|---|---|
| 1 | 41.5% | 0.37 |
| 5 | 14.9% | 0.99 |
| **10** | **5.1%** | **1.17** |
| 20 | 0.9% | 1.29 |
| 50 | ~0% | 1.37 |

> **INSIGHT:** Phân phối đuôi dày khiến **kích thước danh mục trở thành lợi thế cạnh tranh**: cùng cách chọn phim, hãng làm 20 phim/năm có ROI điển hình 1.29, hãng làm 1 phim chỉ 0.37. 10 phim → xóa gần hết rủi ro lỗ (5%).

**Chữ U xuất hiện lại ở cấp danh mục (N=10):** phim rẻ lỗ 2.7%, phim đắt 0.5%, phim trung bình 7.0%.

---

<a id="e2-star--director-power"></a>
### E2. Star & Director Power

**Script:** `e2_star_director_power.py` — Đạo diễn/diễn viên từng có hit có giảm rủi ro không? (Phương pháp không rò rỉ dữ liệu: chỉ xét phim phát hành *trước* phim hiện tại.)

#### Biểu đồ E2: Star & Director Power
![Star Director Power](../../src/03_eda_analytics/extra/outputs/figures/e2_star_director_power.png)

**Giải thích:** 3 panel: violin+box, tỷ lệ lỗ/hit, độ phân tán.

| Nhóm | n | ROI trung vị | % Lỗ | % ROI ≥ 5 |
|---|---|---|---|---|
| Chưa ai có hit | 1,267 | 0.08 | 48% | 9% |
| Chỉ diễn viên hit | 356 | 0.34 | 42% | 9% |
| Chỉ đạo diễn hit | 191 | 0.29 | 45% | 8% |
| **Cả hai hit** | **224** | **1.11** | **25%** | **14%** |

Khi kiểm soát budget, năm, thể loại, mùa, MPAA:
- Diễn viên từng có hit: **+56%** doanh thu (CI +35% → +81%)
- Đạo diễn từng có hit: **+35%** (CI +15% → +60%)
- **Kinh nghiệm không kèm hit: không có tác dụng** (−5%, p = 0.53)

> **INSIGHT:** Thị trường trả tiền cho **thành tích**, không phải **thâm niên**. Ngôi sao giảm bất định nhưng không xóa nó: nhóm "cả hai hit" vẫn lỗ 25%.

---

<a id="e3-movielens-32m"></a>
### E3. 32 triệu lượt đánh giá MovieLens

**Script:** `e3_movielens_longtail.py` — Phân tích đuôi dài của sự chú ý từ 32M ratings.

#### Biểu đồ E3: MovieLens Long Tail
![MovieLens Long Tail](../../src/03_eda_analytics/extra/outputs/figures/e3_movielens_longtail.png)

**Giải thích:** 4 panel: power-law CCDF, Bland-Altman IMDb vs MovieLens, cult films, forgotten hits.

**Tập trung cực độ:** 1% phim (844 phim) nhận **55%** toàn bộ lượt đánh giá. Chỉ 691 phim chiếm một nửa.

**Power-law bị bác bỏ cho số ratings/phim** (GoF p < 0.01, lognormal tốt hơn hẳn) — tương phản với doanh thu ở phần chính → đuôi dày có nhiều dạng.

**So sánh IMDb vs MovieLens (2,437 phim):** Spearman **0.93**, lệch chỉ −0.17 → gần như thay thế được nhau.

**Phim cult** (được xem nhiều hơn hẳn mức doanh thu):
- *The Shawshank Redemption*: doanh thu rạp $34M nhưng 102,929 lượt đánh giá MovieLens (nhiều nhất)
- *Reservoir Dogs*, *Blade Runner*, *This Is Spinal Tap*, *The Boondock Saints*

**"Hit bị lãng quên"** (doanh thu ≥ $100M nhưng ít MovieLens): gần như toàn phim thiếu nhi (*Rugrats*, *Pokémon*, *Dinosaur*) → **MovieLens không đại diện cho khán giả rạp** → lưu ý cho P07 (hệ gợi ý).

> **INSIGHT:** Doanh thu rạp và mức được xem lâu dài tương quan Spearman 0.69 — liên quan nhưng không đồng nhất. MovieLens bias rõ: đánh giá thấp phim gia đình.

---

<a id="e4-khoảng-dự-báo"></a>
### E4. Khoảng dự báo — "Nobody knows anything" thành con số

**Script:** `e4_prediction_uncertainty.py` — Dùng mô hình tiền phát hành + sai số ngoài mẫu theo budget.

#### Biểu đồ E4: Prediction Uncertainty
![Prediction Uncertainty](../../src/03_eda_analytics/extra/outputs/figures/e4_prediction_uncertainty.png)

**Giải thích:** Khoảng dự báo 80% rộng khoảng **30 lần** (phim rẻ ~57×, phim đắt ~16×). Hiệu chuẩn: độ phủ thực tế 79% ≈ mục tiêu 80%.

| Kịch bản | Dự báo trung vị | Khoảng 80% | P(lỗ) | P(lãi thật) | P(ROI ≥ 5) |
|---|---|---|---|---|---|
| Horror $10M, R, T10 | $15M | $1.9M – $66M | 41% | 33% | 11% |
| Comedy $30M, PG-13, hè | $43M | $8.7M – $198M | 37% | 32% | 11% |
| **Action $80M, PG-13, hè** | **$219M** | **$53M – $553M** | **19%** | **55%** | 13% |
| Drama $25M, R, lễ | $20M | $3.8M – $99M | **57%** | 18% | 5% |
| **Animation $60M, G, hè** | **$178M** | $37M – $503M | 19% | **56%** | **22%** |
| Crime $35M, R, T9 | $21M | $4.3M – $90M | **67%** | 11% | 2% |

> **INSIGHT:** Với phim hài $30M ra mùa hè, mô hình tốt nhất chỉ nói doanh thu nằm đâu đó từ $9M đến $198M (xác suất 80%). Đó là lý do ngành phim được quản trị như **danh mục đầu tư**, không phải từng dự án.

---

<a id="e5-kiểm-tra-độ-nhạy"></a>
### E5. Kiểm tra độ nhạy (Robustness)

**Script:** `e5_robustness.py` — Tính lại các chỉ số dưới 6 biến thể + bootstrap CI.

#### Biểu đồ E5: Robustness
![Robustness](../../src/03_eda_analytics/extra/outputs/figures/e5_robustness.png)

**Giải thích:** 6 biến thể (gốc, budget ≥ $1M, bỏ 23 phim nối nhầm, cắt 1% ROI, hè = T5–8, chỉ phim Mỹ):

| Chỉ số | Gốc | Khoảng qua 6 biến thể | Bootstrap 95% CI |
|---|---|---|---|
| % lỗ | 41.9% | 40.7–42.4% | [40.1; 43.7] |
| ROI trung vị | 0.37 | 0.33–0.43 | [0.27; 0.47] |
| Gini doanh thu | 0.68 | 0.67–0.68 | [0.66; 0.69] |
| Hiệu ứng hè ×(cùng budget) | ×1.68 | ×1.57–1.76 | — |
| Oscar ×(có kiểm soát) | ×4.70 | ×4.09–4.72 | — |
| Top 10% lợi nhuận (%) | 76% | — | [72.5; 79.6] |

> **INSIGHT: Mọi kết luận giữ nguyên** qua 6 biến thể và bootstrap. Ngoại lệ: α tăng từ 2.74 → 3.24 khi cắt 1% ROI → kết luận "phương sai vô hạn" phụ thuộc ~25 phim cực đoan, nên trình bày là "đuôi rất dày, sát ngưỡng" thay vì khẳng định tuyệt đối.

---

<a id="e6-pháp-y-dữ-liệu"></a>
### E6. Pháp y dữ liệu (Data Forensics)

**Script:** `e6_data_forensics.py` + `er_audit.py` — Budget là "đo" hay "ước"? Ánh xạ nào sai?

#### Biểu đồ E6: Data Forensics
![Data Forensics](../../src/03_eda_analytics/extra/outputs/figures/e6_data_forensics.png)

**Giải thích:** 4 panel: heaping analysis, Benford's law, entity resolution audit.

**Budget là số ước, revenue là số đếm:**
- **86% budget** là bội số tròn $1M (39% tròn $5M)
- Chỉ **0.5% revenue** là bội số $1M
- → Sai số ROI chủ yếu đến từ budget

**Benford's law (chữ số đầu):**
- Budget MAD 0.008, Revenue MAD 0.011 — cả hai ở mức "chấp nhận được" (ngưỡng Nigrini)
- → Không có dấu hiệu số liệu bịa; budget tròn số chỉ do làm tròn khi công bố

**P01 nối nhầm 23 phim (0.9%):**
Ví dụ: *Harry Potter Sorcerer's Stone* → *Chamber of Secrets*, *Ghostbusters* → *Ghost*, *Romeo + Juliet* → *Tromeo and Juliet*. Tài chính vẫn đúng (lấy từ dòng Kaggle) nhưng mọi thứ qua tmdb_id (tiêu đề, Oscar, ratings) sai.

> **INSIGHT:** Loại 23 phim nối nhầm → tương quan IMDb–MovieLens tăng từ 0.922 → 0.930 — bằng chứng độc lập rằng đây là lỗi thật. Danh sách đầy đủ: `outputs/er_suspects.csv`.

---

<a id="e7-công-cụ-what-if"></a>
### E7. Công cụ What-if tương tác

**Script:** `e7_build_explorer.py` — Tạo file HTML chạy offline.

**File:** `src/03_eda_analytics/extra/p03_whatif_explorer.html` — Mở bằng trình duyệt (nhấp đúp).

Chọn budget (kéo thanh trượt $500K–$200M), thể loại, mùa, MPAA, thời lượng → trang hiện:
- Dự báo trung vị
- Khoảng 80%
- P(lỗ), P(lãi thật), P(ROI ≥ 5)
- Biểu đồ phân phối kết cục

6 kịch bản mẫu có sẵn. Có chế độ sáng/tối, giao diện mobile.

**Gợi ý demo bảo vệ:** Bắt đầu "Crime $35M, R, tháng 9" (P(lỗ) 67%) → đổi sang mùa hè, PG-13, Action → xem P(lỗ) giảm → kéo budget xuống $5M để thấy khoảng dự báo nở rộng (phim rẻ = vé số).

---

<a id="c-tổng-hợp-14-insight"></a>
## C. TỔNG HỢP 14 INSIGHT CHÍNH

| # | Insight | Con số then chốt | Biểu đồ |
|---|---|---|---|
| 1 | **Phần lớn phim không có lãi thật** | 42% lỗ ngay trên giấy; 69% dưới ngưỡng hòa vốn thật | `02_roi_pie`, `02_roi_histogram` |
| 2 | **Winner-take-all** | Top 10% phim tạo 76% lợi nhuận; top 1% tạo 19% | `08_profit_concentration`, `08_pareto_revenue` |
| 3 | **Thị trường khuếch đại chênh lệch** | Gini budget 0.45 → Gini doanh thu 0.68 | `08_pareto_revenue` |
| 4 | **Đuôi lũy thừa ở ROI, không phải revenue** | Revenue/budget: α = 2.74 < 3 → phương sai vô hạn | `11_powerlaw_ccdf`, `11_mean_instability` |
| 5 | **Thảm họa nhiều hơn mô hình dự đoán** | log(revenue) lệch trái (skew = −0.93) | `11_powerlaw_ccdf` |
| 6 | **Nghịch lý kinh phí — hình chữ U** | Vùng giữa $23–46M: 49% lỗ; hai đầu: 32% (OR 2.0) | `10_budget_deciles` |
| 7 | **Rủi ro giảm đều khi budget tăng** | Độ phân tán log(rev/bud): 1.95 → 1.05 (ρ = −0.92) | `10_budget_deciles` |
| 8 | **Mùa hè có hiệu ứng thật** | ×2.44 thô; ×1.67 cùng budget; T6 lỗ 24% vs T10 lỗ 52% | `09_month_profile`, `09_season_ttest` |
| 9 | **Thể loại: có ý nghĩa nhưng yếu** | ANOVA p = 1e−21, η² = 4.7%; Horror rủi ro thấp–lãi cao | `07_genre_risk_return`, `07_genre_anova` |
| 10 | **MPAA: phim R lãi kém nhất, G lãi nhất** | G: +114% doanh thu so với R (cùng điều kiện) | `12_coefficients` |
| 11 | **Chi phí tăng nhanh gấp đôi doanh thu** | Budget +3.9%/năm, revenue +2.0%/năm (thực) | `03_revenue_budget_trend`, `03_roi_trend` |
| 12 | **"Nobody knows anything"** | R² tiền phát hành = 36%; 39% vẫn chưa giải thích | `12_variance_explained`, `12_driver_importance` |
| 13 | **Blockbuster: vòng tròn nhưng có insight đầu vào** | Blockbuster có budget thấp hơn ($13M vs $18M) | `04_blockbuster_inputs` |
| 14 | **Các nguồn không đo cùng thứ** | TMDB > IMDb +0.58; 6 phim nội địa > toàn cầu | `13_cross_source` |

**Thêm từ phần mở rộng:**

| # | Insight | Con số then chốt | Biểu đồ |
|---|---|---|---|
| E1 | **Danh mục lớn = lợi thế cấu trúc** | 10 phim → P(lỗ) 5%; ROI điển hình 0.37→1.17 | `e1_portfolio_simulation` |
| E2 | **Thị trường trả tiền cho thành tích, không thâm niên** | Diễn viên hit +56%, đạo diễn hit +35%; kinh nghiệm = 0 | `e2_star_director_power` |
| E3 | **MovieLens bias: đánh giá thấp phim gia đình** | 1% phim = 55% ratings; cult ≠ hit rạp | `e3_movielens_longtail` |
| E4 | **Khoảng dự báo 80% rộng 30 lần** | Comedy $30M: $9M – $198M | `e4_prediction_uncertainty` |
| E5 | **Mọi kết luận vững qua 6 biến thể** | % lỗ 40.7–42.4% qua tất cả biến thể | `e5_robustness` |
| E6 | **86% budget là số tròn + 23 phim nối nhầm** | Benford OK; ER audit phát hiện 0.9% lỗi | `e6_data_forensics` |
| E7 | **Công cụ what-if cho bảo vệ** | HTML offline, kịch bản tương tác | `p03_whatif_explorer.html` |

---

<a id="d-ánh-xạ-12-câu-hỏi-eda"></a>
## D. ÁNH XẠ 12 CÂU HỎI EDA (SOICT)

| Câu hỏi | Script | Kết quả chính |
|---|---|---|
| **Q1** Giá trị điển hình | 01, 02 | Budget trung vị $17M; doanh thu $20M; ROI 0.37 |
| **Q2** Độ bất định | 01, 02, 11 | Std doanh thu $110M > trung bình $58M; std ROI không ổn định |
| **Q3** Phân phối phù hợp | 08, 11 | Thân lognormal lệch trái; đuôi power-law α = 3.47 (revenue), 2.74 (ROI) |
| **Q4** Tác động khi thay đổi | 05, 10 | Budget +10% → doanh thu +9.6% (đơn biến), +8% (đa biến) |
| **Q5** Tác động yếu tố | 04, 06, 07, 09 | Oscar ×4.7; hè ×1.67; thể loại η² = 4.7% |
| **Q6** Yếu tố quan trọng | 12 | Budget áp đảo (R² riêng 14.4%); thể loại, thời lượng, mùa ~1% mỗi yếu tố |
| **Q7** Tương đương giữa nguồn | 13, E3 | TMDB > IMDb +0.58; MovieLens ≈ IMDb (lệch −0.17); 6 phim lỗi |
| **Q8** Hàm phù hợp nhất | 05, 12 | Revenue ≈ A × Budget^0.96 (hàm lũy thừa trên log-log) |
| **Q9** Thiết lập tốt nhất | 07, 09, 10 | Horror/Animation, tháng 6–7, rating G/PG, tránh budget $23–46M |
| **Q10** Tín hiệu thời gian | 03, 09 | Budget thực +3.9%/năm > doanh thu +2.0%/năm; mùa vụ mạnh |
| **Q11** Cấu trúc đa biến | 05, 12 | Pearson vs Spearman khác nhiều (Profit–ROI 0.48 vs 0.89) → outlier chi phối |
| **Q12** Outliers | 02, 08, 11 | E.T. ROI 74.5x; Trojan War $309; Obsession (2026) 692x |

---

<a id="e-vấn-đề-chất-lượng-dữ-liệu"></a>
## E. VẤN ĐỀ CHẤT LƯỢNG DỮ LIỆU (GỬI P01/P02)

1. **Ngày phát hành giả:** Gold để `date_key = YYYY0101` cho toàn bộ 2,461 phim → mọi phân tích mùa trên Gold đều sai. Ngày thật trong Bronze.
2. **`vote_average` mang hai nghĩa:** IMDb (archive) vs TMDB (2026). Lệch ~0.58 điểm.
3. **Cột chỉ có ở 2026:** `popularity` (158), `imdb_votes` (112), `metascore` (98), `box_office_omdb` (93).
4. **`is_blockbuster` = ROI ≥ 2.5** → vòng tròn khi so doanh thu/ROI.
5. **6 phim nội địa > toàn cầu** — lỗi dữ liệu.
6. **Doanh thu 2026 chưa chốt** (crawl 26/09/2026); *Obsession* ROI 692x cần kiểm tra.
7. Chỉ 17 phim archive có `franchise_key`.
8. **23 phim nối nhầm tmdb_id** (ER audit) → tiêu đề, Oscar, ratings sai.

---

<a id="f-câu-hỏi-phản-biện"></a>
## F. CÂU HỎI PHẢN BIỆN — GỢI Ý TRẢ LỜI

| # | Câu hỏi | Trả lời ngắn |
|---|---|---|
| 1 | "Sao bỏ 158 phim 2026?" | Không bỏ, mà tách riêng. Khác nguồn, khác thời đại, doanh thu chưa chốt. Trộn vào: 1 phim 2026 làm std ROI tăng gấp 3. |
| 2 | "p-value nhỏ vậy, có chắc không?" | Với n lớn, p nhỏ dễ. Luôn báo effect size: thể loại p = 1e−21 nhưng η² chỉ 4.7%. |
| 3 | "Kiểm định nhiều lần = dương tính giả?" | Bonferroni ≈ 0.05/30 ≈ 0.0017. Các kết luận chính có p < 1e−4. Kết quả p trong 0.002–0.05 nên xem là gợi ý. |
| 4 | "Giả định ANOVA thỏa không?" | Kiểm tra Levene; dùng thêm Alexander–Govern + Kruskal khi phương sai không đều. Ba kiểm định đồng thuận. |
| 5 | "Sao không kết luận chắc power-law?" | Vuong không phân biệt với lognormal. Khẳng định chắc: đuôi dày, không phải exponential. Đúng khuyến nghị Clauset 2009. |
| 6 | "Oscar là nhân quả?" | Là liên hệ, không nhân quả. Đã loại trừ budget/thể loại/mùa/MPAA. |
| 7 | "Sao không kiểm định blockbuster?" | Nhãn = ROI ≥ 2.5 → vòng tròn. Thay vào đó so đầu vào. |
| 8 | "Survivorship bias?" | Phim thất bại không ra rạp không có trong dữ liệu → ROI nhóm budget thấp và phim cũ bị đánh giá cao. Đã ghi rõ ở insight. |
| 9 | "Tháng phát hành lấy đâu?" | Từ Bronze. Gold để 01/01. Khớp bằng `kaggle_key − 1`, phủ 99.9%. |
| 10 | "Kết quả giúp gì nhóm?" | Baseline R² 0.36 cho P04; đặc trưng tiền phát hành + rò rỉ; lỗi dữ liệu cho P01/P02; JSON cho P10. |

---

## G. CẤU TRÚC THƯ MỤC

```
src/03_eda_analytics/
├── config.py, data_loader.py, stats_utils.py      # Cấu hình & tiện ích
├── 01_distribution.py → 13_cross_source.py         # 13 script chính
├── run_all.py                                       # Chạy toàn bộ phần chính
├── outputs/
│   ├── figures/                                     # 30 biểu đồ PNG
│   └── p03_key_findings.json                        # Số liệu tái tạo được
├── extra/
│   ├── e1_portfolio_simulation.py → e7_build_explorer.py  # 7 script mở rộng
│   ├── er_audit.py, extra_config.py                 # Hỗ trợ
│   ├── run_extra.py                                 # Chạy toàn bộ mở rộng
│   ├── p03_whatif_explorer.html                     # Công cụ what-if (57KB, offline)
│   ├── outputs/
│   │   ├── figures/                                 # 6 biểu đồ PNG
│   │   ├── extra_findings.json
│   │   └── er_suspects.csv
│   └── README.md
docs/03_p03/
├── P03_insights.md                                  # Insights chi tiết (14 insight)
└── P03_tong_hop.md                                  # ← File này
tests/test_03_eda/                                   # 6 unit tests
```

---

## H. CÁCH CHẠY LẠI

```bash
# Phần chính (30 biểu đồ, ~60 giây)
python src/03_eda_analytics/run_all.py

# Phần mở rộng (6 biểu đồ + HTML, ~30 giây, cần chạy phần chính trước)
python src/03_eda_analytics/extra/run_extra.py

# Chạy tests
python -m pytest tests/test_03_eda/ -v

# Mở what-if explorer
open src/03_eda_analytics/extra/p03_whatif_explorer.html
```

---

## I. PHƯƠNG PHÁP LUẬN (TÓM TẮT)

| Mục đích | Phương pháp | Ghi chú |
|---|---|---|
| So 2 nhóm | Welch t-test + Mann–Whitney U + Cohen's d | Không giả định phương sai bằng nhau |
| So nhiều nhóm | ANOVA + Levene + Alexander–Govern + Kruskal–Wallis + Tukey HSD | 3 kiểm định đồng thuận |
| Tương quan | Spearman (ưu tiên) + Pearson | Spearman bền với outlier |
| Xu hướng | Kendall τ + hồi quy log theo năm | |
| Đa biến | OLS + HC3 robust SE + 5-fold CV | R² ngoài mẫu |
| Phân phối đuôi | Clauset 2009: KS-min xmin, MLE α, 1000 bootstrap GoF, Vuong LR | |
| So sánh nguồn | Bland–Altman | Giới hạn đồng thuận 95% |
| Lạm phát | CPI-U quy về USD 2001 | |
| Ngưỡng hòa vốn | 2.5× budget (quy tắc kinh nghiệm ngành) | Phân tích độ nhạy: 2.0×, 2.5×, 3.0× |

---

> *Tổng hợp bởi P03 — Movie EDA & Box Office Power-Law Dynamics*
> *Tái tạo hoàn toàn: `run_all.py` + `run_extra.py` → JSON + 36 biểu đồ*
