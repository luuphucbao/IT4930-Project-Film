# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — Mảng P03

> **Chuyên đề:** Movie EDA & Box Office Power-Law Dynamics  
> **Phụ trách:** Thái Phú  
> **Trạng thái:** ✅ Đã hoàn thành 13 kịch bản EDA, 7 phân tích mở rộng & Báo cáo kiểm toán khoa học

---

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)

Mảng P03 chịu trách nhiệm khám phá dữ liệu toàn diện (EDA), phân tích các quy luật thống kê, kiểm định giả thuyết và chứng minh toán học phân phối đuôi nặng (Power-Law) của doanh thu phòng vé:

| Sản Phẩm Bàn Giao | Vị Trí Lưu Trữ | Quy Mô & Nội Dung | Phân Vùng Tiêu Thụ Phù Hợp |
| :--- | :--- | :--- | :--- |
| **Bảng Phân Tích Chuẩn Hóa** | `src/03_eda_analytics/outputs/p03_analysis_table.parquet` | **2,461 phim (1980–2001)** có đầy đủ budget & revenue | **P04 (Mô hình hóa phòng vé)** — Tập dữ liệu sạch, đã kiểm soát lạm phát và chuẩn hóa khóa nối. |
| **Tổng Hợp Chỉ Số Thống Kê** | `src/03_eda_analytics/outputs/p03_key_findings.json` | JSON chứa toàn bộ p-value, effect size, $\alpha$ Clauset, FDR | **P10 (Streamlit Web Dashboard)** & Quyển Báo Cáo Tổng Kết. |
| **Bộ Biểu Đồ Trực Quan Hóa** | `src/03_eda_analytics/outputs/figures/*.png` | **30 biểu đồ trực quan** chuẩn học thuật (300 DPI) | **P10 (Trưng bày Web)** và chèn vào Báo cáo LaTeX. |
| **Trình Tra Cứu Tương Tác** | `src/03_eda_analytics/outputs/p03_interactive_explorer.html` | Bảng tra cứu trực quan HTML tự hành | Trực tiếp mở trên trình duyệt hoặc nhúng vào Iframe Web. |

---

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)

### Cách 1: Nạp bảng phân tích P03 làm tập huấn luyện cơ sở (Dành cho P04)
```python
import pandas as pd

# Đọc bảng 2,461 phim đã được P03 đối chiếu và làm sạch kỹ lưỡng
df_p03 = pd.read_parquet("src/03_eda_analytics/outputs/p03_analysis_table.parquet")

print(f"Loaded {len(df_p03)} verified movies for modeling.")
print(df_p03[["movie_key", "title", "release_year", "budget", "revenue", "roi", "main_genre"]].head())
```

### Cách 2: Đọc các chỉ số then chốt hiển thị lên Dashboard Web (Dành cho P10)
```python
import json

with open("src/03_eda_analytics/outputs/p03_key_findings.json", "r", encoding="utf-8") as f:
    key_findings = json.load(f)

# Lấy các tham số phân phối Power-Law và hiệu ứng mùa hè
alpha_clauset = key_findings.get("power_law", {}).get("alpha_clauset")
summer_multiplier = key_findings.get("seasonal_effects", {}).get("summer_lift")

print(f"Alpha Clauset: {alpha_clauset}, Summer Lift: {summer_multiplier}")
```

---

## 3. Khám Phá Cốt Lõi & Khuyến Nghị Quan Trọng Cho Các Mảng Sau

### 3.1. ⚠️ Khuyến nghị quan trọng cho P04 (Dự báo doanh thu & Blockbuster)
1. **Bắt buộc dùng thang Logarit:** Phân phối doanh thu và hệ số hoàn vốn ($ROI = \text{revenue} / \text{budget}$) tuân theo phân phối Pareto đuôi nặng với $\alpha = 2.74 < 3$ (phương sai vô hạn theo kiểm định Clauset 2009). Nếu P04 áp dụng hồi quy tuyến tính (OLS) trên giá trị doanh thu thô thì mô hình sẽ bị các ngoại lai (outliers) phá vỡ. Bắt buộc phải mô hình hóa trên thang đo $\log(\text{revenue})$ hoặc dùng Hồi quy phân vị (Quantile Regression) và GBDT với hàm mất mát Huber/MAE.
2. **"Vùng chết" kinh phí tầm trung:** Quan hệ giữa kinh phí và tỷ lệ thua lỗ không tuyến tính mà có dạng chữ U: các phim kinh phí trung bình ($23M – $46M) có tỷ lệ lỗ lên tới 49%, trong khi phim kinh phí thấp hoặc siêu bom tấn chỉ lỗ khoảng 32%.
3. **Cảnh báo định nghĩa vòng tròn:** Không sử dụng nhãn `is_blockbuster` được tính sẵn bằng công thức $ROI \ge 2.5$ làm biến mục tiêu cho bài toán phân loại nhị phân mà cần định nghĩa ngưỡng doanh thu tuyệt đối hoặc phân vị doanh thu hàng năm.

### 3.2. Khuyến nghị cho P08 (Franchise) & P10 (Web)
- **Hiệu ứng mùa hè (Summer Lift):** Doanh thu phim hè cao gấp 1.67 lần so với các tháng khác ngay cả khi đã kiểm soát cùng mức kinh phí và thể loại.
- **Xếp hạng độ tuổi (MPAA):** Phim xếp hạng G mang lại doanh thu trung bình hình học cao hơn +114% so với phim R khi kiểm soát cùng quy mô kinh phí.

---

## 4. Tài Liệu Kỹ Thuật Chi Tiết (Deep-Dive References)

Các báo cáo chuyên sâu đã được kiểm toán và phân tích toàn diện nằm cùng thư mục này:

- 📄 [P03_insights.md](P03_insights.md): Bản tổng hợp 12-14 Insight kinh doanh then chốt (bản tóm tắt đọc nhanh 2 phút).
- 📄 [P03_AUDIT_REPORT.md](P03_AUDIT_REPORT.md): Báo cáo kiểm toán phương pháp thống kê, giải trình việc loại bỏ hồi quy log-log sai lệch và áp dụng chuẩn Clauset (2009).
- 📄 [P03_DATA_ISSUES.md](P03_DATA_ISSUES.md): Tổng hợp 10 vấn đề bất thường dữ liệu thực tế phát hiện trong quá trình phân tích.
- 📄 [P03_tong_hop.md](P03_tong_hop.md): Báo cáo chi tiết toàn diện của 30 biểu đồ trực quan hóa.
