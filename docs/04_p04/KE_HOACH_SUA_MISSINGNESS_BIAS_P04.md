# Kế Hoạch Xử Lý Thiên Lệch Dữ Liệu Thiếu (*Missingness Bias*) Trong Mô Hình P04

> **Ngày lập:** 2026-11-30  
> **Phạm vi:** Phân hệ P04 — Dự báo phòng vé & Studio Simulator (`src/04_box_office_prediction/`, `tests/test_04_box_office_prediction/`, `src/10_web_dashboard/`)  
> **Trạng thái tổng quan:** Giai đoạn 1 ✅ Hoàn thành · Giai đoạn 2 ✅ Hoàn thành · Giai đoạn 3 ✅ Hoàn thành · Giai đoạn 4 ✅ Hoàn thành

---

## 1. Chẩn đoán nguyên nhân gốc (*Root Cause Diagnosis*)

Khi kiểm toán mô hình P04 (*sparse profile*) bằng TreeSHAP trên kịch bản chuẩn `Sci-Fi $150M · Tháng 7/2026`, hai tín hiệu đóng góp lớn nhất không phải biến nghiệp vụ mà là hai cờ khuyết dữ liệu: `missingindicator_genre_count (+0.343)` và `mpaa_missing (+0.276)`. Khi chọn `Phân loại độ tuổi = PG-13`, `mpaa_missing` đảo dấu thành `-0.348` và kéo tụt dự báo doanh thu từ `$386.3M` xuống `$137.8M` (`ROI -8.1%`).

Đo trực tiếp trên bảng nguồn P03/P04 (`src/03_eda_analytics/outputs/p03_analysis_table.parquet`) cho thấy **lệch cấu trúc theo nguồn dữ liệu (*Source-Schema Confounding*)**:

| Nguồn dữ liệu (`cohort`) | `mpaa_missing` | Số phim (`n`) | Doanh thu trung vị | Ngân sách trung vị | Giai đoạn |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`archive`** | `False` *(có MPAA)* | **`2,580`** (`99.7%`) | **`$20.6M`** | `$16.0M` | `1980–2001` |
| `archive` | `True` | `8` (`0.3%`) | `$15.6M` | `$3.5M` | `1981–2001` |
| **`tmdb_historical`** | **`True` (`100%` khuyết)** | **`1,462`** | **`$107.9M`** *(gấp 5.2×)* | `$30.0M` | `1925–2025` |
| **`recent_2026`** | **`True` (`100%` khuyết)** | **`158`** | `$16.0M` | `$17.0M` | `2026` |

- **Hệ quả:** Cây quyết định học nhầm `mpaa_missing = 1` là dấu hiệu của nhóm phim `tmdb_historical` (nhóm TMDB có thiên lệch bom tấn, doanh thu trung vị cao gấp 5.2×), còn `mpaa_missing = 0` bị quy về nhóm `archive` (1980–2001).
- **Lỗi phụ ở tiền xử lý:**
  1. Trong `src/04_box_office_prediction/preprocessing.py`, khi `mpaa == ""` thì **cả `mpaa_other = 1.0` lẫn `mpaa_missing = 1.0`** đều bật cùng lúc.
  2. `create_imputer()` đang dùng `SimpleImputer(strategy="median", add_indicator=True)`, tự động sinh `missingindicator_*` cho mọi cột số bị khuyết (bao gồm `missingindicator_genre_count`), dễ tiếp tục tạo biến đại diện cho nguồn dữ liệu.

---

## 2. Lộ trình thực hiện 4 giai đoạn

### Giai đoạn 1 — Khắc phục ở tầng Dữ liệu (*Data Layer*) ✅ ĐÃ HOÀN THÀNH
* **Mục tiêu:** Lấp đầy `mpaa` từ nguồn OMDb đã có sẵn (`data/02_silver/silver_movie_enrichment.parquet`) để xóa tương quan giả giữa `mpaa_missing` và `cohort`.
* **Công việc đã hoàn tất:**
  - Thêm `normalize_omdb_mpaa()` và `enrich_mpaa_from_omdb()` trong `src/04_box_office_prediction/data.py` (chỉ đọc `["imdb_id", "rated"]`, khớp chặt `^tt[0-9]+$`, 0 xung đột, không ghi đè `mpaa` gốc).
  - Tích hợp vào `attach_source_metadata()` và ghi kiểm toán `omdb_mpaa_enrichment` vào `provenance`.
  - Bổ sung unit test `test_enrich_mpaa_from_omdb_fills_missing_without_overwriting` (`35/35` test trong `test_data_pipeline.py` PASSED).
* **Kết quả thực tế:**
  - `tmdb_historical`: độ phủ MPAA tăng từ **`0.0%` → `98.6%`** (`1,442 / 1,462`).
  - `recent_2026`: độ phủ MPAA tăng từ **`0.0%` → `67.1%`** (`106 / 158`).
  - `archive`: **`99.7%` → `99.8%`** (`2,583 / 2,588`).
  - **Toàn catalog P04:** giảm số phim khuyết MPAA từ **`1,628` → `77`** (**độ phủ `98.2%`**).

### Giai đoạn 2 — Làm sạch Feature Engineering (*Preprocessing Layer*) ✅ ĐÃ HOÀN THÀNH
* **Mục tiêu:** Loại bỏ triệt để các cờ khuyết dữ liệu gây *source-schema confounding* khỏi pipeline đặc trưng.
* **Công việc đã hoàn tất:**
  1. Trong `src/04_box_office_prediction/preprocessing.py`:
     - Bỏ cột `mpaa_missing` khỏi `enrich_static_features()`.
     - Sửa logic `mpaa_other`: chỉ bật `1.0` khi `mpaa` **không rỗng** và không thuộc `{G, PG, PG-13, R}` (khi `mpaa` rỗng/khuyết thì tất cả 4 cột `mpaa_g_pg`, `mpaa_pg13`, `mpaa_r`, `mpaa_other` đều là `0.0`).
     - Chuyển mặc định `create_imputer(add_indicator=False)` (vẫn hỗ trợ tham số `add_indicator=True` tường minh nếu cần) để loại bỏ `missingindicator_genre_count` và các cờ missing tự động gây nhiễu.
  2. Cập nhật các unit test liên quan trong `tests/test_04_box_office_prediction/test_data_pipeline.py` xác nhận `mpaa_missing` đã bị loại bỏ, `mpaa=None` cho `mpaa_other == 0.0`, và `create_imputer()` mặc định không sinh `missingindicator_*`.
  3. Chạy kiểm định toàn bộ suite `tests/test_04_box_office_prediction/`.

### Giai đoạn 3 — Huấn luyện lại, So sánh A/B & Kiểm toán TreeSHAP (*Training & Auditing*) ✅ ĐÃ HOÀN THÀNH
* **Artifact mới (không ghi đè bản cũ):** `artifacts/p04_sparse_clean_v2/training_plan.joblib` và `model_selection.json`.
* **Sửa lỗi kỹ thuật nhỏ khi train:** Thêm `bundle.pop("blockbuster_refinement", None)` trong `train_sparse_input_profile()` (`src/04_box_office_prediction/models.py:2654`) để tách sạch cấu hình studio-refinement của full model khỏi sparse profile.
* **Kết quả kiểm toán A/B (Bản cũ `OLD_SPARSE` vs. Bản sạch `NEW_CLEAN`):**
  1. **Kiểm toán TreeSHAP (`Sci-Fi $150M · T7/2026`):**
     - **0 cờ `missingindicator_*`**, **0 cột `mpaa_missing`**.
     - Top 2 lực kéo trên toàn biểu đồ là đúng 2 biến nghiệp vụ cốt lõi: **`release_month_cos (+0.264)`** (#1 dương) và **`budget_log1p (-0.150)`** (#1 âm).
  2. **Kiểm tra độ nhạy `mpaa=None` vs `mpaa="PG-13"` (`Sci-Fi $150M · T7/2026`):**
     - Trước khi sửa (bản cũ gốc): `$386.3M` (`None`) → `$137.8M` (`PG-13`) — **sập `-64.3%` (`2.8×`)**.
     - Sau khi sửa (`NEW_CLEAN`): `$162.8M` (`None`) → `$148.3M` (`PG-13`) — **chênh lệch chỉ `-8.9%`**, loại bỏ hoàn toàn cú sập phi nhân quả.
  3. **Đối chiếu Validation theo thời gian (`n = 646` phim, chủ yếu thuộc `tmdb_historical`):**
     - `complete`: `MAE_USD` cải thiện nhẹ (`$90.7M` → **`$90.2M`**); `RMSE_log` `0.9086` → `0.9576`, `R²` `0.4653` → `0.4060`, `P10–P90 cov` `80.0%` → `76.8%`.
     - `basic`: `RMSE_log` `0.8920` → `0.9510`, `R²` `0.4846` → `0.4141`, `MAE_USD` `$90.1M` → `$92.0M`, `P10–P90 cov` `78.3%` → `72.8%`.
     - `minimal`: `RMSE_log` `0.8932` → `0.9474`, `R²` `0.4832` → `0.4186`, `MAE_USD` `$90.7M` → `$91.7M`, `P10–P90 cov` `76.6%` → `70.9%`.
     - *Diễn giải khách quan:* Bản cũ đạt `R²` cao hơn trên tập validation **nhờ "lối tắt" `mpaa_missing = 1`** (vì 100% phim validation `tmdb_historical` trước đây đều khuyết MPAA nên nhận thêm phần cộng ẩn `+0.276` đến `+0.62`). Khi gỡ lối tắt này, điểm validation giảm nhẹ về mặt số học nhưng **phản ánh trung thực hơn năng lực tổng quát hóa**, không còn ảo giác doanh thu `$386.3M` do thiên lệch nguồn TMDB.

### Giai đoạn 4 — Kiểm thử hồi quy & Đồng bộ Web/Kịch bản (*Verification & Sync*) ✅ ĐÃ HOÀN THÀNH
* **Công việc đã hoàn tất:**
  1. Gắn `artifacts/p04_sparse_clean_v2/training_plan.joblib` vào bundle đầy đủ (`artifacts/p04_attached_clean_v2/training_plan.joblib`) qua `models.py --attach-sparse-input` và đóng gói lại bản phát hành `deliveries/p04/p04-release-01/p04-release-01-team.zip` + `.sha256.json` qua `delivery.py --overwrite --selected`.
  2. Bổ sung unit test chống tái phát `test_p04_sparse_profile_has_no_missingness_bias_on_mpaa` trong `tests/test_04_box_office_prediction/test_data_pipeline.py` (xác nhận không có `mpaa_missing`, không có `missingindicator_*`, và tỷ số `PG-13 / None` nằm trong `[0.75, 1.25]`).
  3. Đồng bộ lại toàn bộ số liệu P04 (`2026`) trong `KICH_BAN_THUYET_TRINH_TAM_THOI_IT4930.md` (Bản đồ thời gian, Slide 5, Slide 6, Slide 8) khớp 100% với Web Gateway.
