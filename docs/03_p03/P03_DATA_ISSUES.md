# P03 — Các lỗi & vấn đề dữ liệu phát hiện trong quá trình phân tích

**Ngày:** 2026-10-14  
**Phạm vi:** 2,461 phim archive (1980–2001) + 158 phim recent_2026

---

## 1. Entity Resolution — 23 phim ánh xạ sai Kaggle → TMDB

Khi P01 nối Kaggle `movie_id` với TMDB `tmdb_id` bằng Jaro-Winkler, **23 phim bị ghép nhầm** (0.9% tổng). Phát hiện bằng so sánh tên Kaggle vs tên TMDB (threshold similarity < 0.85 hoặc xung đột số phần phim).

| Ví dụ tiêu biểu | Kaggle name | TMDB title | Similarity |
|---|---|---|---|
| Harry Potter nhầm phần | Chamber of Secrets | Sorcerer's Stone | 0.72 |
| Ghost vs Ghostbusters | Ghost | Ghostbusters | 0.59 |
| Romeo nhầm phiên bản | Tromeo and Juliet | Romeo + Juliet | 0.85 |

**Hệ quả:** Tài chính (budget, revenue) đến từ Kaggle nên vẫn đúng với phim Kaggle. Nhưng mọi thông tin nối qua `tmdb_id` (tiêu đề, cờ Oscar, MovieLens ratings, franchise) **sẽ sai** cho 23 phim này.

**Xử lý:** Script `er_audit.py` export danh sách đầy đủ → `er_suspects.csv`. Script `e5_robustness.py` kiểm tra: bỏ 23 phim này, tất cả kết luận không thay đổi.

**File:** `src/03_eda_analytics/extra/outputs/er_suspects.csv`

---

## 2. Ngày phát hành giả trong Gold — date_key = YYYY0101

Tầng Gold của P01 gán `date_key = YYYY0101` (ngày 1/1) cho **toàn bộ phim archive** vì nguồn Kaggle chỉ có năm, không có ngày/tháng chính xác.

**Hệ quả:** Không thể dùng `date_key` từ Gold cho phân tích mùa vụ.

**Xử lý:** P03 khôi phục tháng phát hành thật từ cột `released` trong Bronze (`bronze_raw_kaggle_movies_dataset.parquet`). Kết quả: **2,458/2,461 phim** có tháng phát hành (3 phim thiếu hoàn toàn).

**File:** `data_loader.py`, hàm `_parse_release_month()`

---

## 3. Ba phim thiếu tháng phát hành

3 phim archive không có thông tin `released` trong Bronze → không xác định được mùa phát hành.

**Xử lý:** Các phân tích mùa vụ (script 09) tự động loại 3 phim này qua `dropna(subset=["season"])`. Không ảnh hưởng kết luận (3/2461 = 0.12%).

---

## 4. Budget là ước tính, không phải số chính xác

Phân tích heaping (script `e6_data_forensics.py`):
- **85.6%** budget là bội số của $1M
- **38.5%** là bội số của $5M
- **20.2%** là bội số của $10M

Ngược lại, revenue gần như không bị heaping (0.5% bội $1M) → revenue là số đếm thật, budget là ước tính/làm tròn.

**Hệ quả:** ROI = (revenue - budget) / budget chứa sai số từ budget. Kết luận nên diễn giải ở mức "khoảng" chứ không phải chính xác đến đồng.

**Kiểm chứng Benford:** Budget MAD = 0.0082 (chấp nhận được), Revenue MAD = 0.0105 (chấp nhận được) → không có dấu hiệu bịa số.

---

## 5. Nhầm lẫn tên cờ is_blockbuster

Cờ `is_blockbuster` trong Gold được định nghĩa là `ROI >= 2.5`, tức:

$$\frac{\text{revenue} - \text{budget}}{\text{budget}} \ge 2.5 \iff \text{revenue} \ge 3.5 \times \text{budget}$$

**Dễ nhầm:** Tên "blockbuster" gợi ý revenue >= 2.5× budget, nhưng thực tế là **3.5×**. Đây là ngưỡng "hòa vốn thật" sau marketing + phân phối (ước tính chi phí phụ = 1.5–2.5× budget).

**Xử lý:** P03 ghi rõ trong báo cáo: "ROI ≥ 2.5 tương đương revenue ≥ 3.5× budget".

---

## 6. vote_average có ý nghĩa khác nhau giữa 2 cohort

| Cohort | Nguồn vote_average | Ý nghĩa |
|---|---|---|
| archive (1980–2001) | Kaggle `score` | Điểm IMDb |
| recent_2026 | TMDB API | Điểm TMDB vote_average |

**Hệ quả:** Không được so sánh `vote_average` trực tiếp giữa 2 cohort. Script `13_cross_source.py` kiểm tra: trung bình TMDB cao hơn IMDb +0.58 điểm (p = 3.1×10⁻¹¹).

**Xử lý:** P03 chỉ dùng `vote_average` trong cohort archive (= IMDb score) và tách riêng so sánh cross-source cho recent_2026.

---

## 7. Sáu phim recent_2026 có doanh thu nội địa > toàn cầu

Script `13_cross_source.py` phát hiện 6 phim mà OMDB BoxOffice (domestic US) > TMDB revenue (worldwide):

Her Private Hell, I Love Boosters, Psycho Killer, Super Troopers 3, The Death of Robin Hood, Young Washington

**Nguyên nhân có thể:** TMDB chưa cập nhật đủ doanh thu quốc tế, hoặc nguồn OMDB lấy từ thời điểm khác.

**Xử lý:** Ghi nhận, không sửa dữ liệu. Những phim này chỉ ở cohort recent_2026 (không dùng trong phân tích chính).

---

## 8. Censoring doanh thu phim phát hành muộn (recent_2026)

Dữ liệu crawl ngày 26/09/2026, nên phim phát hành tháng 8–9/2026 **chưa chạy hết vòng đời phòng vé**. Script `13_cross_source.py` kiểm tra:

- Phim T8–9 thu hồi vốn chỉ ×0.54 so với T1–7 (Mann-Whitney p = 0.086, n = 28)
- Khác biệt gần ngưỡng ý nghĩa → cần thận trọng khi dùng cohort 2026

**Xử lý:** P03 phân tích chính chỉ dùng cohort archive (1980–2001, đã chạy hết vòng đời). Cohort 2026 chỉ dùng để so sánh cross-source và minh họa.

---

## 9. Phim doanh thu cực thấp — Trojan War ($309)

Phim có revenue thấp nhất: **Trojan War** với $309 (revenue_real = $341 giá 2001).

**Hệ quả:** log(revenue/budget) cực âm (budget = $15M → ROI = -99.998%). Không bị loại vì vẫn là dữ liệu hợp lệ (phim thật sự thất bại thảm hại).

**Kiểm chứng:** Script `e5_robustness.py` variant "Cắt 1% ROI hai đầu" loại phim này → kết luận không đổi.

---

## 10. clip(lower=1) cho log(revenue) trong data_loader

`data_loader.py` dùng `np.log(revenue.clip(lower=1))` để tránh log(0). Trong data hiện tại, min(revenue) = 309 nên clip không bao giờ kích hoạt.

**Rủi ro lý thuyết:** Nếu dataset mở rộng có phim revenue < $1, giá trị sẽ bị đẩy lên 0 (= log(1)), tạo `log_multiple` cực âm giả. Guard các script khác (03, 05, 06) cũng đã được thêm `.clip(lower=1)` trong audit.

---

## Tóm tắt tác động

| Vấn đề | Nghiêm trọng | Ảnh hưởng kết luận? |
|---|---|---|
| 23 phim ER nhầm | Trung bình | Không (kiểm tra robustness) |
| date_key giả | Cao | Đã khắc phục (khôi phục từ Bronze) |
| 3 phim thiếu tháng | Thấp | Không (0.12%) |
| Budget heaping | Thấp | Diễn giải "khoảng", không chính xác |
| is_blockbuster naming | Thấp | Ghi rõ trong báo cáo |
| vote_average khác cohort | Trung bình | Tách riêng phân tích |
| 6 phim revenue vô lý | Thấp | Chỉ ở recent_2026 |
| Censoring T8-9 2026 | Trung bình | Chỉ dùng archive cho phân tích chính |
| Trojan War $309 | Thấp | Robustness OK |
| clip(lower=1) | Thấp | Theoretical, không trigger |
