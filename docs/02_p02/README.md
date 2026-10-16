# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — Mảng P02

> **Chuyên đề:** Data Quality Governance, Pandera Contracts & Feature Store  
> **Phụ trách:** Nguyễn Tất Lê Huy (MSSV: 20235109)  
> **Trạng thái:** ✅ Đã đóng gói bàn giao (`p02-release-02`) & Đã kiểm thử tự động (21/21 pytest passed)

---

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)

Mảng P02 chịu trách nhiệm kiểm toán chất lượng dữ liệu tầng Silver, giám sát trôi dạt phân phối (Data Drift) và xây dựng Kho đặc trưng (Feature Store) chuẩn hóa:

| Sản Phẩm Bàn Giao | Tệp / Định Dạng | Quy Mô & Phạm Vi | Phân Vùng Tiêu Thụ Phù Hợp |
| :--- | :--- | :--- | :--- |
| **Gói Artifacts Đóng Gói** | `deliveries/p02/p02-release-02/p02-release-02-team.zip` (~6.3MB) | SHA-256 đã kiểm toán | Giải nén dùng cho toàn bộ các mảng P03, P04, P08, P09, P10. |
| **Feature Store Snapshot** | `features/movie_features_snapshot.parquet` | **96,187 phim × 29 đặc trưng** | **P03 (EDA)** và **P10 (Dashboard Web)**. |
| **Candidate Features (Pre-Release)** | `features/p04_candidate_features.parquet` | **96,187 phim × 11 đặc trưng an toàn** | **P04 (Dự báo doanh thu)** — Tuyệt đối chống rò rỉ dữ liệu (Data Leakage). |
| **Trusted Franchise Pairs** | `features/trusted_franchise_membership.parquet` | **74 cặp `(movie_key, franchise_name)`** | **P08 (Khai phá chuỗi phim/Franchise)** — Đã chuẩn hóa qua NFKC & release year. |
| **Báo Cáo Kiểm Toán Chất Lượng** | `quality/report.html`, `summary.json`, `quarantine.json` | 20 Pandera Contracts (239 checks) | Kiểm tra vi phạm miền giá trị, kiểu dữ liệu và bản ghi bị cách ly. |
| **Báo Cáo Trôi Dạt Phân Phối** | `drift/report.html`, `drift/ratings/summary.json` | KS-test, PSI, Wasserstein | Giám sát trôi dạt phân phối đánh giá MovieLens qua các mốc thời gian. |

---

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)

### Bước 1: Giải nén gói bàn giao (Nếu chưa giải nén trong máy)
Mở PowerShell tại thư mục gốc repository và chạy:
```powershell
Expand-Archive -LiteralPath 'deliveries/p02/p02-release-02/p02-release-02-team.zip' -DestinationPath 'src/02_data_quality/artifacts/team-release-02'
```

### Bước 2: Nạp đặc trưng vào Python bằng Pandas / DuckDB

#### Dành cho P03 (EDA) & P10 (Web Dashboard): Đọc 29 đặc trưng
```python
import pandas as pd

# Đọc bảng snapshot đầy đủ 29 đặc trưng của 96,187 phim
df_features = pd.read_parquet(
    "src/02_data_quality/artifacts/team-release-02/delivery-656d7637f5714ca081ff/features/movie_features_snapshot.parquet"
)

print(f"Loaded {len(df_features)} movies with {len(df_features.columns)} features.")
print(df_features[["movie_key", "budget_raw", "revenue_raw", "director_prestige_score"]].head())
```

#### Dành riêng cho P04 (Dự báo doanh thu & Blockbuster): Đọc 11 đặc trưng tiền phát hành
```python
import pandas as pd

# Đọc bảng 11 đặc trưng an toàn thời điểm trước chiếu rạp
df_candidates = pd.read_parquet(
    "src/02_data_quality/artifacts/team-release-02/delivery-656d7637f5714ca081ff/features/p04_candidate_features.parquet"
)

# Khóa liên kết: movie_key
print(df_candidates.columns.tolist())
```

---

## 3. Quy Cách Lược Đồ & Ràng Buộc Chống Rò Rỉ Dữ Liệu (Data Contract)

### 3.1. Phân loại 29 đặc trưng trong Feature Store
1. **Nhóm tài chính (Financial):** `budget_raw`, `revenue_raw`, `budget_source_label`, `revenue_source_label`.
2. **Nhóm uy tín nhân sự (Crew/Cast Prestige):** `director_prestige_score`, `cast_star_power_index`, `lead_actor_popularity`.
3. **Nhóm thời gian & mùa vụ (Temporal):** `release_year`, `release_month`, `is_summer_release`, `is_holiday_season`.
4. **Nhóm đánh giá & danh tiếng (Reputation - Post Release):** `vote_average_tmdb`, `vote_count_tmdb`, `imdb_rating_score`, `imdb_votes_count`, `metascore_raw`.
5. **Nhóm chất lượng & độ hoàn chỉnh:** `data_quality_score`, `is_fully_observed`.

### 3.2. ⚠️ Cảnh báo bắt buộc chống Data Leakage dành cho P04 (Dự báo doanh thu)
- **TUYỆT ĐỐI KHÔNG** sử dụng các biến thuộc nhóm Đánh giá hậu phát hành (`imdb_votes_count`, `metascore_raw`, `vote_average_tmdb`, `vote_count_tmdb`) để làm biến đầu vào $X$ dự báo doanh thu phòng vé. Các biến này chỉ xuất hiện **sau khi phim đã chiếu rạp**, sử dụng chúng sẽ gây ra rò rỉ dữ liệu nghiêm trọng (Data Leakage) làm sai lệch kết quả mô hình.
- Hãy chỉ huấn luyện trên 11 biến có trong `p04_candidate_features.parquet`.

### 3.3. Quy ước giá trị `NULL`
- Trong Feature Store, `NULL` thể hiện sự **chưa quan sát hoặc thiếu bằng chứng xác thực**, tuyệt đối không tự ý điền `fillna(0)` khi chưa hiểu rõ bản chất (ví dụ: phim không có giải thưởng khác với phim được đề cử nhưng trượt).

---

## 4. Tài Liệu Kỹ Thuật Chi Tiết (Deep-Dive References)

- 📄 [00_setup.md](00_setup.md): Hướng dẫn thiết lập môi trường tách biệt, tái lập môi trường chuẩn qua `requirements-p02.lock` và cơ chế kiểm toán mã băm SHA256.
- 📄 [03_handoff_contract.md](03_handoff_contract.md): Hợp đồng bàn giao Feature Store chi tiết, Artifact Registry đầy đủ và phân định ranh giới trách nhiệm giữa các mảng chuyên môn (P02 vs P03/P04/P08/P09/P10).
