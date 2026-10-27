# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — Mảng P03

> **Chuyên đề:** Movie EDA, Box Office Power-Law Dynamics & Statistical Hypothesis Testing  
> **Phụ trách:** Nguyễn Văn Phú Thái (MSSV: 20235214)  
> **Trạng thái:** ✅ Đã hoàn thành 15 kịch bản EDA, 7 phân tích mở rộng, OOP `MovieEDAAnalyzer` & Báo cáo kiểm toán khoa học

---

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)

Mảng P03 chịu trách nhiệm khám phá dữ liệu toàn diện (EDA), phân tích các quy luật thống kê, kiểm định giả thuyết và chứng minh toán học phân phối đuôi nặng (Power-Law) của doanh thu phòng vé:

| Sản Phẩm Bàn Giao | Vị Trí Lưu Trữ | Quy Mô & Nội Dung | Phân Vùng Tiêu Thụ Phù Hợp |
| :--- | :--- | :--- | :--- |
| **Bảng Phân Tích Chuẩn Hóa** | `src/03_eda_analytics/outputs/p03_analysis_table.parquet` | **4.208 phim (1925–2026)** có đủ budget $\ge \$100K$ & revenue $> 0$, 0 NaN tài chính CPI-U | **P04 (Mô hình hóa phòng vé)** — Tập dữ liệu sạch, đã kiểm soát lạm phát và phân định 3 cohort rõ ràng. |
| **Tổng Hợp Chỉ Số Thống Kê** | `src/03_eda_analytics/outputs/p03_key_findings.json` & `p03_analyzer_findings.json` | JSON chứa toàn bộ p-value, effect size, $\alpha$ Clauset, FDR, ma trận hiệp phương sai | **P10 (Streamlit Web Dashboard)** & Quyển Báo Cáo Tổng Kết LaTeX. |
| **Bộ Biểu Đồ Trực Quan Hóa** | `src/03_eda_analytics/outputs/figures/*.png` | **32 biểu đồ trực quan** chuẩn học thuật độ phân giải cao (**300 DPI**) | **P10 (Trưng bày Web)** và chèn vào Báo cáo LaTeX (`chapter_p03.tex`). |
| **Trình Khám Phá Plotly & HTML** | `src/03_eda_analytics/outputs/figures/14_plotly_*.html` & `extra/p03_whatif_explorer.html` | 3 biểu đồ Plotly tương tác + 1 bảng tra cứu trực quan HTML tự hành | Trực tiếp mở trên trình duyệt hoặc nhúng vào iframe Web Dashboard P10. |

---

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)

### Cách 1: Nạp bảng phân tích P03 làm tập huấn luyện cơ sở (Dành cho P04)
```python
import pandas as pd

# Đọc bảng 4.208 phim đã được P03 đối chiếu, quy đổi lạm phát CPI-U (1920-2026) và làm sạch
df_p03 = pd.read_parquet("src/03_eda_analytics/outputs/p03_analysis_table.parquet")

print(f"Loaded {len(df_p03)} verified movies for modeling.")
print(df_p03[["movie_key", "title", "cohort", "year", "budget_real", "revenue_real", "roi", "genre"]].head())

# Tập huấn luyện chuẩn kiểm soát (archive 1980-2001, 2.588 phim)
train_archive = df_p03[df_p03["cohort"] == "archive"].reset_index(drop=True)
```

### Cách 2: Đọc các chỉ số then chốt hiển thị lên Dashboard Web (Dành cho P10)
```python
import json

with open("src/03_eda_analytics/outputs/p03_key_findings.json", "r", encoding="utf-8") as f:
    key_findings = json.load(f)

# Lấy các tham số phân phối Power-Law và hiệu ứng mùa vụ
alpha = key_findings["11_powerlaw"]["alpha"]
summer_d = key_findings["09_season"]["summer_vs_other"]["cohen_d"]
fc = key_findings["15_franchise_and_critics"]

print(f"Alpha Clauset: {alpha:.2f}, Summer effect (Cohen d): {summer_d:.2f}")
print(f"Franchise median rev: ${fc['franchise_rev_real_median']/1e6:.1f}M vs Standalone: ${fc['standalone_rev_real_median']/1e6:.1f}M")
```

---

## 3. Khám Phá Cốt Lõi & Khuyến Nghị Quan Trọng Cho Các Mảng Sau

### 3.1. ⚠️ Khuyến nghị quan trọng cho P04 (Dự báo doanh thu & Blockbuster)
1. **Bắt buộc dùng thang Logarit:** Phân phối doanh thu và hệ số thu hồi vốn ($\text{Multiple} = \text{revenue} / \text{budget} = 1 + \text{ROI}$) tuân theo phân phối Pareto đuôi nặng với $\alpha = 2,79 < 3$ (phương sai vô hạn theo kiểm định Clauset 2009). Nếu P04 áp dụng hồi quy tuyến tính (OLS) trên giá trị doanh thu thô thì mô hình sẽ bị các ngoại lai (outliers) phá vỡ. Bắt buộc phải mô hình hóa trên thang đo $\log(\text{revenue})$ hoặc dùng Hồi quy phân vị (Quantile Regression) và GBDT với hàm mất mát Huber/MAE.
2. **"Vùng chết" kinh phí tầm trung:** Quan hệ giữa kinh phí và tỷ lệ thua lỗ không tuyến tính mà có dạng chữ U: các phim kinh phí trung bình (\$22M – \$33M) có tỷ lệ lỗ lên tới 47\%, trong khi phim kinh phí thấp ($< \$5M$) hoặc siêu bom tấn ($> \$64M$) chỉ lỗ khoảng 30\%.
3. **Cảnh báo định nghĩa vòng tròn:** Không sử dụng nhãn `is_blockbuster` được tính sẵn bằng công thức $\text{ROI} \ge 2.5$ làm biến mục tiêu cho bài toán phân loại nhị phân dựa trên doanh thu mà cần định nghĩa ngưỡng doanh thu tuyệt đối hoặc phân vị doanh thu hàng năm.
4. **Cảnh báo rò rỉ dữ liệu (Data Leakage):** Mô hình tiền phát hành thuần túy chỉ đạt $R^2 \approx 0,354$ ($R^2_{\text{CV}} \approx 0,343$). Nếu đưa các biến sau phát hành (IMDb votes, rating, Oscar) vào, $R^2$ nhảy vọt lên $0,616$. P04 cần bảo đảm tuyệt đối không sử dụng các đặc trưng hậu phát hành khi huấn luyện mô hình dự báo trước công chiếu.

### 3.2. Khuyến nghị cho P08 (Franchise) & P10 (Web)
- **Động học Franchise:** Phim thuộc thương hiệu mang lại doanh thu trung vị gấp 12 lần phim độc lập (\$536,3M so với \$43,8M, Mann--Whitney $p = 3,6 \times 10^{-35}$), tỷ lệ thua lỗ trong tập dữ liệu là 0,0\%. Tuy nhiên cần lưu ý hiện tượng Franchise Fatigue: ROI trung vị suy giảm từ Phần 1 ($4,59\times$) xuống Phần 2 ($3,17\times$) do chi phí gia tăng nhanh hơn tốc độ tăng trưởng doanh thu.
- **Nghịch lý phê bình:** Điểm Metascore của giới phê bình hàn lâm hoàn toàn không có tương quan với doanh thu phòng vé ($\rho = 0,05, p = 0,62$). Ngược lại, số lượt đánh giá đại chúng IMDb (\texttt{imdb\_votes}) tương quan rất mạnh với doanh thu ($\rho = 0,59, p < 10^{-200}$).
- **Hiệu ứng mùa hè (Summer Lift):** Doanh thu phim hè cao gấp 1,66 lần so với các tháng khác ngay cả khi đã kiểm soát cùng mức kinh phí và năm phát hành ($p = 4,2 \times 10^{-12}$).
- **Xếp hạng độ tuổi (MPAA):** Phim xếp hạng G và PG mang lại doanh thu trung bình hình học cao hơn đáng kể so với phim R khi kiểm soát cùng quy mô kinh phí.

---

## 4. Tài Liệu Kỹ Thuật Chi Tiết (Deep-Dive References)

Các báo cáo chuyên sâu đã được kiểm toán và phân tích toàn diện nằm cùng thư mục này:

- 📄 [chapter_p03.tex](chapter_p03.tex): Báo cáo học thuật toàn diện nhúng vào Quyển Báo Cáo Tổng Kết SOICT.
- 📄 [P03_insights.md](P03_insights.md): Bản tổng hợp các Insight kinh doanh then chốt.
- 📄 [P03_AUDIT_REPORT.md](P03_AUDIT_REPORT.md): Báo cáo kiểm toán phương pháp thống kê, giải trình việc loại bỏ hồi quy log-log sai lệch và áp dụng chuẩn Clauset (2009).
- 📄 [P03_DATA_ISSUES.md](P03_DATA_ISSUES.md): Tổng hợp 10 vấn đề bất thường dữ liệu thực tế phát hiện trong quá trình phân tích.
- 📄 [P03_tong_hop.md](P03_tong_hop.md): Báo cáo chi tiết toàn diện của các biểu đồ trực quan hóa.
