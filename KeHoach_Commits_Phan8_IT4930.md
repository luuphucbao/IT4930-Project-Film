# KẾ HOẠCH CHI TIẾT CÁC COMMIT TRIỂN KHAI MẢNG CHUYÊN MÔN 8 (PHẦN 8 — CO-WATCHING MINING, ANIMATED TRENDS & FRANCHISE DYNAMICS)

> **Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) — Học kỳ 2024.1  
> **Phân hệ:** Phần 8 (P08) — Khai Phá Hành Vi Xem Phim Cùng Đợt, Phân Tích Mạng Lưới Vũ Trụ Điện Ảnh & Động Học Phim Hoạt Hình Kỷ Lục Bằng FP-Growth (*Co-Watching Behavior Mining, Franchise Association Networks & Animated Box Office Dynamics via FP-Growth*)  
> **Thư mục mã nguồn & tài liệu:** `src/08_association_franchise/`, `tests/test_08_association_franchise/`, `docs/08_p08/`  
> **Người phụ trách:** Thành viên 8 (*Data Mining Specialist*)  
> **Nhánh kiểm tra:** `origin/main`  
> **Nhánh phát triển đề xuất:** `feature/p08-association-franchise` (tạo mới từ `main`)

---

## 1. ĐÁNH GIÁ HIỆN TRẠNG & KHOẢNG TRỐNG KỸ THUẬT (GAP ANALYSIS)

Đối chiếu giữa bản đặc tả trong [`KeHoach_BTL_IT4930_Nhom.tex`](KeHoach_BTL_IT4930_Nhom.tex) (Mục 1.2 Bài toán 4 dòng 159–160, Bảng 1 dòng 178, Mục 2.1 dòng 209, Bảng 2 dòng 238, Mục 4.2 Insight 2 dòng 336, Bảng RACI dòng 464 và Hộp đặc tả Phần 8 dòng 664–682), quy chuẩn kỹ thuật trong [`huong_dan.txt`](huong_dan.txt) (Mục 1 đến Mục 9) và hiện trạng kho mã nguồn tại [`IT4930-Project-Film/`](IT4930-Project-Film/), tình trạng dữ liệu đầu vào và các bài toán kỹ thuật của **Mảng chuyên môn 8 (P08)** được tổng hợp chi tiết dưới đây.

### 1.1. Hiện trạng dữ liệu đầu vào đã được các phân hệ P01, P02, P03 bàn giao
Kiểm tra trực tiếp bằng DuckDB trên Hồ dữ liệu (`data/01_bronze/`, `data/02_silver/`, `data/03_gold/`) và gói bàn giao Feature Store P02 (`deliveries/p02/p02-release-02/p02-release-02-team.zip`) cho thấy toàn bộ dữ liệu nguồn phục vụ P08 đã sẵn sàng 100%:
1. **Dữ liệu tương tác người dùng quy mô lớn cho khai phá giỏ hàng (`fact_movie_ratings.parquet` & `dim_movie.parquet` — P01):**
   - Tổng cộng **`32.000.204` lượt đánh giá**, trong đó có **`15.938.231` lượt đánh giá tích cực ($\text{rating} \ge 4.0$)** đến từ **`200.726` người dùng (`user_key`)** trên **`55.071` bộ phim (`movie_key`)**.
   - Bảng `dim_movie.parquet` (`96.187` bộ phim) có sẵn trường `collection_id` và `collection_name` cho **`1.274` bộ phim thuộc `844` chuỗi phim/bộ sưu tập TMDB** (ví dụ: *The Avengers Collection*, *Star Wars Collection*, *Harry Potter Collection*, *Toy Story Collection*, *James Bond Collection*...).
2. **Dữ liệu 20 Vũ trụ Điện ảnh lớn nhất thế giới (`dim_franchise.parquet`, `silver_franchise.parquet`, `silver_franchise_movie.parquet`, `bronze_raw_wikipedia_franchise_movies.parquet` — P01 & P02):**
   - Bảng `dim_franchise.parquet` và `silver_franchise.parquet` lưu trữ **20 thương hiệu điện ảnh có doanh thu cao nhất lịch sử** (*Marvel Cinematic Universe* — 38 phim, 34,97 tỷ USD; *Spider-Man* — 17 phim, 13,63 tỷ USD; *Star Wars* — 13 phim, 10,75 tỷ USD; *Wizarding World* — 11 phim, 9,66 tỷ USD; *James Bond* — 27 phim, 7,84 tỷ USD; *Avengers*, *X-Men*, *Fast & Furious*, *DC Extended Universe*, *Batman*, *Middle-earth*, *Jurassic Park*, *Despicable Me*, *Transformers*, *Mission: Impossible*, *Shrek*, *Pirates of the Caribbean*, *Toy Story*, *The Twilight Saga*, *Avatar*).
   - Bảng `silver_franchise_movie.parquet` và `bronze_raw_wikipedia_franchise_movies.parquet` chứa **`217` bộ phim thành phần** thuộc 20 vũ trụ điện ảnh kèm năm phát hành (`release_year`) và doanh thu toàn cầu (`worldwide_gross_usd`).
   - Gói bàn giao P02 cung cấp bảng kiểm chứng nghiêm ngặt [`trusted_franchise_membership.parquet`](IT4930-Project-Film/docs/02_p02/03_handoff_contract.md) (**`74` cặp `(movie_key, franchise_name)`** khớp chính xác tuyệt đối cả tiêu đề chuẩn hóa lẫn năm phát hành) và bảng `movie_features_snapshot.parquet` (`96.187` dòng, chứa các đặc trưng `has_collection`, `franchise_membership_count`, `franchise_gross_snapshot_log1p`, `franchise_prior_film_count`, `franchise_momentum_snapshot`).
3. **Dữ liệu 50 Phim Hoạt hình Kỷ lục & Bảng Phân tích Tài chính Đã Điều chỉnh Lạm phát (`bronze_raw_wikipedia_animated.parquet`, `silver_wikipedia_benchmarks.parquet`, `p03_analysis_table.parquet` — P01 & P03):**
   - Bảng `silver_wikipedia_benchmarks.parquet` (`benchmark_type = 'animated'`) và `bronze_raw_wikipedia_animated.parquet` cung cấp **Top 50 bộ phim hoạt hình có doanh thu cao nhất mọi thời đại** (`44/50` phim đã ánh xạ `tmdb_id`), kết hợp với **`575` bộ phim hoạt hình (`genre_name = 'Animation'`)** trong `bridge_movie_genre.parquet` và chuỗi chỉ số lạm phát CPI-U (1920–2026) từ `src/03_eda_analytics/config.py`.

---

### 1.2. Các khoảng trống kỹ thuật & cạm bẫy dữ liệu cần giải quyết khi xây dựng P08 (7 Gaps cốt lõi)

Hiện tại trên nhánh `main`, phân hệ **P08 (`src/08_association_franchise/`, `tests/test_08_association_franchise/`, `docs/08_p08/`)** chưa được khởi tạo. Qua kiểm tra thực nghiệm cấu trúc dữ liệu thực tế trong Lakehouse, kế hoạch triển khai phải giải quyết triệt để **07 bài toán và cạm bẫy kỹ thuật** sau:

| Mã Gap | Hạng mục yêu cầu (Theo `KeHoach_BTL_IT4930_Nhom.tex` & `huong_dan.txt`) | Thách thức & Cạm bẫy dữ liệu thực tế trong Lakehouse | Giải pháp kỹ thuật & Tác động tới P09, P10 |
| :---: | :--- | :--- | :--- |
| **G1** | **Kiến trúc thu gọn giỏ hàng (Basket Construction) & Tối ưu bộ nhớ trên 15,94 triệu lượt thích ($\text{rating} \ge 4.0$)** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 159, 671, 674; `huong_dan.txt` Mục 2). | Tập `fact_movie_ratings.parquet` có `15.938.231` lượt đánh giá $\ge 4.0$ của `200.726` người dùng trên `55.071` bộ phim. Nếu khởi tạo ma trận One-Hot dày (`200.726 × 55.071`) sẽ tốn $> 11\text{ GB RAM}$, gây lỗi `MemoryError` trên máy cá nhân và làm thuật toán khai phá tập phổ biến bị treo. | - Dùng **DuckDB SQL vector hóa** thực hiện **Lần quét CSDL thứ 1** để lọc giỏ hàng người dùng hợp lệ ($5 \le |B_u| \le 500$, loại bỏ người dùng vãng lai và tài khoản bot đánh giá hàng nghìn phim) cùng các bộ phim đạt ngưỡng phổ biến tối thiểu ($\text{support} \ge s_{\min}$ hoặc thuộc tập Franchise/Animated mục tiêu).<br>- Thực hiện **Lần quét thứ 2** nén thành ma trận thưa `scipy.sparse.csc_matrix` / cấu trúc cây tiền tố **FP-Tree** chỉ chiếm $< 150\text{ MB RAM}$. |
| **G2** | **Khử thiên lệch phổ biến toàn cục (Popularity Bias) & Đa dạng hóa 6 độ đo luật kết hợp ($X \Rightarrow Y$)** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 159, 209, 238, 670, 675). | Trong MovieLens 32M, các siêu phẩm kinh điển (*The Shawshank Redemption*, *Pulp Fiction*, *Forrest Gump*, *The Matrix*) xuất hiện trong $> 25\%$–$35\%$ giỏ hàng. Nếu chỉ lọc theo `Confidence` sẽ sinh ra các luật tầm thường ($X \Rightarrow \text{Shawshank}$) do $P(Y)$ quá lớn chứ không phải do hai phim có mối liên hệ nội tại. | - Tính toán đầy đủ **6 độ đo kết hợp chuẩn học thuật**: $\text{Support}(X \cup Y)$, $\text{Confidence}(X \Rightarrow Y)$, $\text{Lift}(X \Rightarrow Y)$, $\text{Leverage}(X \Rightarrow Y)$, $\text{Conviction}(X \Rightarrow Y)$ và **$\text{Zhang's Metric} \in [-1, 1]$** (khử nhiễu thiên lệch xác suất biên $P(Y)$).<br>- Phân tầng luật thành 2 nhóm rõ rệt cho **P09**: (1) **Luật nội bộ vũ trụ điện ảnh (`intra_franchise`)** với $\text{Lift} > 2.5$ (điển hình chuỗi MCU / Star Wars / Lord of the Rings đạt $\text{Lift} > 4.0$) và (2) **Luật khám phá chéo (`cross_franchise` / `thematic_cowatch`)** với $\text{Lift} > 2.0, \text{Zhang} > 0.50$. |
| **G3** | **Xử lý cạm bẫy cột `movie_rank_in_franchise` & Mở rộng cầu nối thực thể Franchise không vi phạm hợp đồng P02** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 336, 464, 671; `docs/02_p02/03_handoff_contract.md` Mục 4 & 7). | Phát hiện **02 cạm bẫy nghiêm trọng** trong dữ liệu hiện tại:<br>1. Trong `silver_franchise_movie.parquet` (`217` phim), cột `movie_rank_in_franchise` của Wikipedia đang đánh số theo **thứ tự doanh thu giảm dần** (Rank 1 là phim doanh thu cao nhất thương hiệu), **KHÔNG PHẢI thứ tự phát hành theo thời gian**. Nếu dùng cột này làm trục phần phim $k = 1, 2, \dots, K$ sẽ tạo ra kết luận "Sequel Decay" giả tạo 100% do định nghĩa vòng tròn!<br>2. Bảng `trusted_franchise_membership.parquet` của P02 chỉ chứa `74` cặp khớp tuyệt đối vì tên phim MovieLens trong `dim_movie.title` có đuôi năm `" (YYYY)"` (ví dụ: `"Star Wars: Episode IV - A New Hope (1977)"`), làm mất kết nối tới `fact_movie_ratings` của $143/217$ phim nếu chỉ dùng bảng 74 dòng. | 1. **Tái lập chỉ số thứ tự phần phim lịch sử (`chronological_installment_index` $k = 1, 2, \dots, K$):** Sắp xếp nghiêm ngặt theo `(release_year ASC, release_date ASC, title_source ASC)` trong từng vũ trụ điện ảnh trước khi tính toán quỹ đạo doanh thu và hiệu ứng mệt mỏi thương hiệu.<br>2. **Cầu nối thực thể đa tầng có gắn nhãn nguồn (`franchise_resolver.py`):** Tôn trọng tuyệt đối `74` cặp `p02_trusted_exact` từ `trusted_franchise_membership.parquet`, đồng thời bổ sung tầng đối khớp chuẩn hóa khử hậu tố `" (YYYY)"` + kiểm tra `|Δyear| <= 1` (nâng độ phủ lên **`192/217` phim Wikipedia**) và kết hợp `dim_movie.collection_name` (**`1.274` phim thuộc `844` chuỗi TMDB**), giúp cả phân tích tài chính lẫn khai phá luật xem kèm đều đạt độ phủ tối đa. |
| **G4** | **Phân tích định lượng Động học "Mệt mỏi Thương hiệu" (`Franchise Fatigue`) & Xu hướng 50 Phim Hoạt hình Kỷ lục (`Animated Trends`)** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 159–160, 178, 336, 671, 676). | Cần định lượng rõ quy luật biến thiên doanh thu thực (điều chỉnh lạm phát CPI-U về USD chuẩn), tỷ suất ROI, điểm đánh giá khán giả và chỉ số suy giảm biên qua các phần phim tiếp theo ($k = 1 \to 2 \to 3\text{--}4 \to \ge 5$) của 20 thương hiệu lớn, cũng như giải mã động học phòng vé của 50 phim hoạt hình ăn khách nhất lịch sử. | - Xây dựng mô-đun `franchise_dynamics.py` & `animated_trends.py`: tính toán **Hệ số Giữ chân Doanh thu Phần tiếp theo (`Sequel Retention Rate`)**, **Tốc độ Suy giảm Biên (`Marginal Fatigue Slope`)**, kiểm định thống kê (Kruskal–Wallis, Mann–Whitney $U$, Spearman $\rho$) giữa các thế hệ phần phim.<br>- Phân tích **Top 50 Phim Hoạt hình Wikipedia** & **575 phim Animation**: chứng minh quy luật điểm rơi mùa vụ kép (Tháng 5–7 Hè và Tháng 11–12 Lễ Tạ ơn/Giáng sinh), lợi thế nhượng quyền thương mại gia đình (*Toy Story*, *Despicable Me*, *Shrek*) và độ ổn định lợi nhuận vượt trội. |
| **G5** | **Xây dựng lớp OOP `MovieFranchiseMiner`, Benchmark tốc độ FP-Growth vs. Apriori & Hợp đồng API cho P09 / P10** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 412, 464, 674–676, 692, 711). | **P09 (`HybridRecommenderPipeline`)** cần hàm tra cứu nhanh tập phim xem kèm và điểm cộng đồng vũ trụ (`cowatch_score`, `franchise_pathway_bonus`) theo `movie_key`. **P10 (`Subsystem 4: Cinematic Benchmarks & Franchise Explorer`)** cần bảng luật kết hợp, đồ thị mạng lưới và bảng chỉ số sức khỏe 20 thương hiệu. Ngoài ra cần số liệu thực nghiệm chứng minh FP-Growth nhanh hơn Apriori $\ge 10\times$. | - Thiết kế lớp OOP `MovieFranchiseMiner` (trong `src/08_association_franchise/miner.py`) tích hợp thuật toán **FP-Growth** (nén giỏ hàng vào cây tiền tố FP-Tree kèm bảng Header Table và liên kết ngang `node-link`) và hàm đối sánh trực tiếp với **Apriori** trên cùng tập dữ liệu.<br>- Cung cấp lớp giao diện tiêu thụ nhanh `CowatchFranchiseEngine` (tự động nạp từ `artifacts/` hoặc gói zip `deliveries/p08/`) với các phương thức `get_association_rules()`, `recommend_next_in_pathway()`, `score_candidates_for_p09()` và `get_franchise_summary_for_p10()`. |
| **G6** | **Hệ thống Trực quan hóa: Đồ thị Mạng lưới Vũ trụ Điện ảnh Tương tác (Interactive Network Graph) + 6 Biểu đồ Học thuật 300 DPI & Pipeline `run_all.py`** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 412, 676; `huong_dan.txt` Mục 2). | Cần cung cấp cả đồ thị mạng lưới tương tác (HTML Plotly/PyVis cho P10 nhúng vào Streamlit) lẫn bộ biểu đồ tĩnh độ phân giải cao **300 DPI** cho báo cáo LaTeX, được sinh tự động hoàn toàn qua 1 lệnh chạy duy nhất `run_all.py`. | Xây dựng `visualizations.py` và `run_all.py` xuất tự động:<br>1. `01_fpgrowth_vs_apriori_benchmark.png` (300 DPI)<br>2. `02_association_rules_support_conf_lift.png` (300 DPI)<br>3. `03_franchise_cowatch_network.png` (300 DPI) + `franchise_cowatch_network.html`<br>4. `04_franchise_sequel_decay_trajectories.png` (300 DPI)<br>5. `05_top20_franchises_efficiency_matrix.png` (300 DPI)<br>6. `06_animated_box_office_dynamics.png` (300 DPI). |
| **G7** | **Bộ Kiểm thử Tự động `tests/test_08_association_franchise/` & Đồng bộ Báo cáo Học thuật (`docs/08_p08/README.md`, `chapter_p08.tex`, `BaoCao_TongKet_IT4930.tex`)** (`huong_dan.txt` Mục 7, 8, 9). | Cần bộ unit tests & integration tests kiểm chứng toàn bộ thuật toán FP-Growth, công thức độ đo kết hợp, tính đúng đắn của thứ tự thời gian Franchise, hợp đồng bàn giao P09/P10 và tài liệu báo cáo LaTeX chuẩn SOICT. | - Viết $\ge 25$ bài kiểm thử tự động trong `tests/test_08_association_franchise/` đạt 100% PASS.<br>- Biên soạn `docs/08_p08/README.md` theo đúng 4 mục quy chuẩn, cập nhật bảng điều hướng tại `README.md` gốc, và tách mô-đun chương báo cáo `docs/08_p08/chapter_p08.tex` nhúng vào `BaoCao_TongKet_IT4930.tex` (biên dịch `xelatex` đạt 0 lỗi, 0 `Overfull \hbox`). |

---

## 2. LỘ TRÌNH 6 COMMIT NGUYÊN TỬ (ATOMIC COMMITS PLAN)

Toàn bộ quá trình phát triển **Mảng chuyên môn 8 (P08)** trên nhánh `feature/p08-association-franchise` được chia thành **06 Commits nguyên tử (Atomic Commits)** tuần tự theo chuẩn *Conventional Commits*, đảm bảo mỗi bước đều có đầu ra định lượng và lệnh kiểm thử xác nhận độc lập:

```text
Commit 1: feat(p08-data): khoi tao cau truc p08, bo nap du lieu zero-config va cau noi thuc the franchise-animated
   │
   ▼
Commit 2: feat(p08-fpgrowth): xay dung lop OOP MovieFranchiseMiner, khai pha luat ket hop fp-growth va benchmark apriori
   │
   ▼
Commit 3: feat(p08-dynamics): phan tich dong hoc sequel decay 20 vu tru dien anh va xu huong 50 phim hoat hinh ky luc
   │
   ▼
Commit 4: feat(p08-viz): xay dung do thi mang luoi cowatching tuong tac, bo 6 bieu do 300 dpi va pipeline run_all.py
   │
   ▼
Commit 5: test(p08): xay dung bo unit test va integration test cho MovieFranchiseMiner, sequel decay va hop dong p09/p10
   │
   ▼
Commit 6: docs(p08): hoan thien docs/08_p08/README.md, bien soan chapter_p08.tex va dong bo BaoCao_TongKet_IT4930.tex
```

---

## 3. ĐẶC TẢ CHI TIẾT TỪNG COMMIT

### 🔹 Commit 1: Khởi tạo Cấu trúc P08, Bộ Nạp Dữ liệu Zero-Config & Cầu nối Thực thể Franchise–Animated (`config.py`, `data_loader.py`, `franchise_resolver.py`)
- **Commit Message:**
  ```text
  feat(p08-data): khoi tao cau truc p08, bo nap du lieu zero-config va cau noi thuc the franchise-animated
  ```
- **Giải quyết Gap:** `G1` (phần nạp & lọc giỏ hàng DuckDB), `G3` (khử cạm bẫy thứ tự phần phim & cầu nối thực thể đa tầng).
- **Các tệp bổ sung / thay đổi:**
  - [NEW] `src/08_association_franchise/__init__.py`
  - [NEW] `src/08_association_franchise/config.py`
  - [NEW] `src/08_association_franchise/franchise_resolver.py`
  - [NEW] `src/08_association_franchise/data_loader.py`
  - [MODIFY] `requirements.txt` (bổ sung `mlxtend>=0.23.0` và `networkx>=3.2.1` nếu chưa có)
- **Nội dung công việc chi tiết:**
  1. **Thiết lập cấu hình tự động hóa (`src/08_association_franchise/config.py`):**
     - Định nghĩa đường dẫn chuẩn tới các tệp Parquet tầng Bronze (`bronze_raw_wikipedia_franchises.parquet`, `bronze_raw_wikipedia_franchise_movies.parquet`, `bronze_raw_wikipedia_animated.parquet`), tầng Silver (`silver_franchise.parquet`, `silver_franchise_movie.parquet`, `silver_wikipedia_benchmarks.parquet`), tầng Gold (`fact_movie_ratings.parquet`, `dim_movie.parquet`, `dim_franchise.parquet`, `fact_box_office_financials.parquet`, `bridge_movie_genre.parquet`, `dim_genre.parquet`).
     - Cài đặt hàm `ensure_p02_feature_store()` tự động định vị `trusted_franchise_membership.parquet` và `movie_features_snapshot.parquet` từ `src/02_data_quality/artifacts/` hoặc tự động giải nén từ `deliveries/p02/p02-release-02/p02-release-02-team.zip` (đảm bảo **Zero-Config Clone & Run**).
     - Khai báo bảng chỉ số lạm phát `CPI_U` (1920–2026, đồng bộ với P03) để quy đổi mọi giá trị doanh thu/kinh phí sang USD thực năm gốc 2026 (`worldwide_gross_real_usd`).
     - Đặt cấu hình đồ họa mặc định `"figure.dpi": 300`, `"savefig.dpi": 300` ngay từ `config.py`.
  2. **Xây dựng Cầu nối Thực thể Vũ trụ Điện ảnh & Khử cạm bẫy thứ tự phần phim (`src/08_association_franchise/franchise_resolver.py`):**
     - **Sửa cạm bẫy `movie_rank_in_franchise`:** Giữ nguyên cột gốc dưới tên `gross_rank_in_franchise` (thứ hạng doanh thu trong thương hiệu) và tính toán cột mới `installment_number` ($k = 1, 2, \dots, K$) bằng hàm cửa sổ sắp xếp nghiêm ngặt theo thứ tự thời gian phát hành `(release_year ASC, release_date ASC, title_source ASC)` cho từng thương hiệu trong 20 Franchise.
     - **Cầu nối thực thể 3 tầng (Multi-Tier Entity Resolution) từ 217 phim Franchise Wikipedia & 50 phim Animated sang `movie_key`:**
       - *Tầng 1 (`p02_trusted_exact`):* Nạp nguyên vẹn `74` cặp `(movie_key, franchise_name)` đã được P02 đóng dấu kiểm định trong `trusted_franchise_membership.parquet`.
       - *Tầng 2 (`p08_normalized_title_year`):* Chuẩn hóa tiêu đề `dim_movie.title` (cắt bỏ hậu tố năm `" (YYYY)"` của MovieLens archive, chuẩn hóa Unicode NFKC, chữ thường, bảng từ đồng nghĩa tên phim Anh–Mỹ như *Philosopher's Stone* $\leftrightarrow$ *Sorcerer's Stone*, *Star Wars*オリジナル titles) kết hợp ràng buộc chặt `|dim_movie.release_year - wiki.release_year| <= 1` để ánh xạ thành công **$\ge 192/217$ bộ phim thuộc 20 Franchise** và **$46/50$ bộ phim hoạt hình kỷ lục** sang `movie_key`.
       - *Tầng 3 (`tmdb_collection`):* Tích hợp thêm `1.274` bộ phim có `collection_id` / `collection_name` từ `dim_movie.parquet` (844 chuỗi phim TMDB) để mở rộng mạng lưới khai phá luật kết hợp xem kèm.
  3. **Xây dựng Bộ trích xuất Giỏ hàng 2 lần quét trên DuckDB (`src/08_association_franchise/data_loader.py`):**
     - Đọc trực tiếp từ `data/03_gold/fact_movie_ratings.parquet` bằng DuckDB (`read_only=True`) lọc các lượt đánh giá tích cực $\text{rating} \ge 4.0$ (`15.938.231` bản ghi).
     - Hỗ trợ 2 chế độ giỏ hàng:
       - **Giỏ hàng Phiên/Đợt xem cùng thời điểm (`session_cowatch_baskets`):** Nhóm theo `(user_key, time_window_bucket)` (các bộ phim được cùng một khán giả xem và đánh giá $\ge 4.0$ trong cùng một đợt/cửa sổ thời gian 30 ngày hoặc cùng phiên tương tác).
       - **Giỏ hàng Hồ sơ Khán giả Yêu thích (`user_liked_baskets`) & Giỏ hàng Chuyên biệt Vũ trụ Điện ảnh (`franchise_focused_baskets`):** Lọc người dùng hoạt động ($5 \le |B_u| \le 500$) và các bộ phim vượt ngưỡng phổ biến $\text{support} \ge s_{\min}$, xuất trực tiếp sang định dạng ma trận thưa `scipy.sparse.csc_matrix` kèm từ điển ánh xạ `movie_key <-> title <-> franchise_name`.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `py -3.12 -m src.08_association_franchise.data_loader` hoàn tất trong $< 10$ giây, tiêu thụ $< 500\text{ MB RAM}$, in rõ báo cáo đối khớp thực thể ($\ge 192/217$ phim Franchise khớp `movie_key`, $100\%$ thứ tự phần phim $k = 1, \dots, K$ đúng trình tự năm phát hành).

---

### 🔹 Commit 2: Xây dựng Lớp OOP `MovieFranchiseMiner`, Khai phá Luật Kết hợp FP-Growth & Benchmark Tốc độ với Apriori (`miner.py`, `association_metrics.py`)
- **Commit Message:**
  ```text
  feat(p08-fpgrowth): xay dung lop OOP MovieFranchiseMiner, khai pha luat ket hop fp-growth va benchmark apriori
  ```
- **Giải quyết Gap:** `G1`, `G2`, `G5` (phần thuật toán cốt lõi & lớp OOP).
- **Các tệp bổ sung:**
  - [NEW] `src/08_association_franchise/association_metrics.py`
  - [NEW] `src/08_association_franchise/miner.py`
  - [NEW] `src/08_association_franchise/engine.py`
- **Nội dung công việc chi tiết:**
  1. **Cài đặt Bộ 6 Độ đo Luật Kết hợp Chống Thiên lệch Phổ biến (`src/08_association_franchise/association_metrics.py`):**
     - Với mỗi luật kết hợp $X \Rightarrow Y$ ($X \cap Y = \varnothing$), tính toán chính xác và vector hóa:
       $$\text{Support}(X \cup Y) = P(X \cap Y), \quad \text{Confidence}(X \Rightarrow Y) = \frac{P(X \cap Y)}{P(X)}, \quad \text{Lift}(X \Rightarrow Y) = \frac{P(X \cap Y)}{P(X)P(Y)}$$
       $$\text{Leverage}(X \Rightarrow Y) = P(X \cap Y) - P(X)P(Y), \quad \text{Conviction}(X \Rightarrow Y) = \frac{1 - P(Y)}{1 - \text{Confidence}(X \Rightarrow Y)}$$
       $$\text{Zhang's Metric}(X \Rightarrow Y) = \frac{\text{Confidence}(X \Rightarrow Y) - \text{Confidence}(\bar{X} \Rightarrow Y)}{\max\big(\text{Confidence}(X \Rightarrow Y),\, \text{Confidence}(\bar{X} \Rightarrow Y)\big)} \in [-1, 1]$$
     - Phân loại tự động từng luật thành 3 nhãn nghiệp vụ:
       - `intra_franchise`: $X$ và $Y$ thuộc cùng một Vũ trụ Điện ảnh / Collection (ví dụ: *Iron Man* $\Rightarrow$ *The Avengers*, *The Fellowship of the Ring* $\Rightarrow$ *The Two Towers*).
       - `cross_franchise_animation`: Luật bắc cầu giữa các thương hiệu hoạt hình/gia đình (ví dụ: *Toy Story* $\Rightarrow$ *Monsters, Inc.* / *Shrek* $\Rightarrow$ *Finding Nemo*).
       - `cross_genre_cult`: Luật kết hợp khám phá liên thương hiệu có $\text{Lift} > 2.0$ và $\text{Zhang's Metric} > 0.55$.
  2. **Xây dựng Lớp OOP `MovieFranchiseMiner` (`src/08_association_franchise/miner.py`) đúng đặc tả `KeHoach_BTL_IT4930_Nhom.tex` (dòng 674–675):**
     - Phương thức `fit_fpgrowth(min_support, min_confidence, min_lift=2.0)`:
       - Nén hàng trăm nghìn giỏ hàng người dùng từ ma trận thưa vào cấu trúc cây tiền tố **FP-Tree** (với bảng Header Table sắp xếp giảm dần theo tần suất và các con trỏ ngang `node-link` nối các nút cùng `movie_key`), khai phá đệ quy qua cơ sở mẫu điều kiện (*Conditional Pattern Base*) và cây FP-Tree điều kiện (*Conditional FP-Tree*).
       - Khai phá đồng thời ở 2 tầng độ phân giải:
         1. **Tầng Toàn cục (`global_cowatch_rules`):** Trên toàn bộ giỏ hàng đánh giá cao ($\text{rating} \ge 4.0$), trích xuất **$> 250$ luật kết hợp chất lượng cao** ($\text{Lift} > 2.0$, $\text{Zhang's Metric} > 0.50$).
         2. **Tầng Vũ trụ Điện ảnh & Chuỗi Phim (`franchise_pathway_rules`):** Trên tập các bộ phim thuộc 20 Franchise Wikipedia & 844 TMDB Collections, khôi phục lộ trình xem phim tối ưu (*Optimal Viewing Pathways*, ví dụ chuỗi *Marvel Cinematic Universe*, *Star Wars*, *Middle-earth*, *Wizarding World*, *Toy Story* với $\text{Lift} \in [3.5, 12.0]$).
     - Phương thức `benchmark_vs_apriori(support_grid, sample_baskets)`:
       - Thực nghiệm đo thời gian chạy (wall-clock runtime ms) và đỉnh bộ nhớ (peak memory MB) giữa **FP-Growth** (2 lần quét CSDL, không sinh ứng viên) và **Apriori** (sinh ứng viên $C_k = L_{k-1} \bowtie L_{k-1}$ và quét lặp CSDL ở mỗi mức $k$) qua nhiều ngưỡng `min_support`, chứng minh thực nghiệm FP-Growth nhanh hơn **$> 10\times$–$15\times$**.
  3. **Xây dựng Giao diện Tiêu thụ Nhanh `CowatchFranchiseEngine` (`src/08_association_franchise/engine.py`) cho P09 và P10:**
     - Hỗ trợ nạp tự động (`CowatchFranchiseEngine.load()`) từ `src/08_association_franchise/outputs/` hoặc gói bàn giao `deliveries/p08/`.
     - Cung cấp các phương thức:
       - `recommend_cowatched(seed_movie_keys, top_k=20, include_intra_franchise=True)`: Trả về DataFrame ứng viên xem kèm có điểm tổng hợp $\text{CowatchScore}$ dựa trên $\text{Lift} \times \text{Confidence} \times \text{Zhang}$.
       - `score_candidate_pairs_for_p09(user_history_keys, candidate_movie_keys)`: Tính điểm thưởng đồng xem (`cowatch_lift_max`, `cowatch_conf_mean`, `same_franchise_sequel_bonus`) để **P09** tích hợp trực tiếp vào công thức xếp hạng lai ghép.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `py -3.12 -m src.08_association_franchise.miner` trích xuất thành công $\ge 250$ luật kết hợp có $\text{Lift} > 2.0$, xác nhận FP-Growth cho tập phổ biến trùng khớp 100% với Apriori nhưng thời gian chạy nhanh gấp $> 10\times$.

---

### 🔹 Commit 3: Phân tích Động học "Mệt mỏi Thương hiệu" (Sequel Decay 20 Franchises) & Xu hướng 50 Phim Hoạt hình Kỷ lục (`franchise_dynamics.py`, `animated_trends.py`)
- **Commit Message:**
  ```text
  feat(p08-dynamics): phan tich dong hoc sequel decay 20 vu tru dien anh va xu huong 50 phim hoat hinh ky luc
  ```
- **Giải quyết Gap:** `G3`, `G4`.
- **Các tệp bổ sung:**
  - [NEW] `src/08_association_franchise/franchise_dynamics.py`
  - [NEW] `src/08_association_franchise/animated_trends.py`
- **Nội dung công việc chi tiết:**
  1. **Phân tích Động học 20 Vũ trụ Điện ảnh & Kiểm định Hiện tượng "Mệt mỏi Thương hiệu" (`src/08_association_franchise/franchise_dynamics.py`):**
     - Kết hợp dữ liệu từ `dim_franchise.parquet` (20 thương hiệu), `silver_franchise_movie.parquet` (217 phim), `fact_box_office_financials.parquet` và `movie_features_snapshot.parquet` (P02).
     - Với từng thương hiệu $f \in \{1, \dots, 20\}$ và các phần phim sắp xếp theo thứ tự thời gian phát hành $k = 1, 2, \dots, K_f$:
       - Tính **Doanh thu thực điều chỉnh lạm phát (`worldwide_gross_real_usd`)** theo CPI-U 2026.
       - Tính **Hệ số Giữ chân Doanh thu so với Phần gốc (`Baseline Retention Ratio`)**: $R_{f,k} = \text{Gross}_{f,k}^{\text{real}} / \text{Gross}_{f,1}^{\text{real}}$ và **Tốc độ Tăng/Giảm Biên từng phần (`Stepwise Growth Rate`)**: $g_{f,k} = (\text{Gross}_{f,k}^{\text{real}} - \text{Gross}_{f,k-1}^{\text{real}}) / \text{Gross}_{f,k-1}^{\text{real}}$.
       - Ước lượng **Hệ số Suy giảm Thương hiệu (`Franchise Fatigue Slope` $\beta_f$)** bằng hồi quy bền vững trên thang logarit $\log_{10}(\text{Gross}_{f,k}^{\text{real}}) = \alpha_f + \beta_f \cdot k + \varepsilon_{f,k}$ cho các thương hiệu có $\ge 5$ phần phim (*MCU*, *James Bond*, *Spider-Man*, *DCEU*, *Batman*, *X-Men*, *Wizarding World*, *Star Wars*, *Fast & Furious*, *Mission: Impossible*, *Transformers*, *Despicable Me*, *Jurassic Park*, *Middle-earth*, *Shrek*, *Pirates of the Caribbean*, *Toy Story*, *The Twilight Saga*).
       - Phân nhóm các thương hiệu thành 3 chế độ động học (Regimes):
         1. **Thương hiệu Tích lũy Đỉnh cao (`Compounding / Event Universe`):** Doanh thu tăng trưởng tới đỉnh ở các phần hội tụ (*MCU*, *Toy Story*, *Mission: Impossible*, *Fast & Furious* giai đoạn phần 5–7).
         2. **Thương hiệu Suy giảm Hậu Đỉnh (`Post-Peak Sequel Decay / Franchise Fatigue`):** Suy giảm doanh thu thực và điểm đánh giá khi kéo dài sang phần $k \ge 5$ (*Transformers*, *DCEU*, *Pirates of the Caribbean*, *The Twilight Saga*, *Shrek* phần 4).
         3. **Thương hiệu Tái khởi động Chu kỳ (`Cyclic Reboot Resilience`):** Duy trì sức sống qua nhiều thập kỷ nhờ thay thế thế hệ diễn viên (*James Bond*, *Batman*, *Spider-Man*).
       - Tính toán hiệu quả kích cầu chéo (**Cross-Promotion Uplift**): Đo lường mức tăng xác suất người dùng xem tiếp phần phim thứ $k+1$ hoặc phim nhánh (spin-off) khi đã yêu thích $\ge 2$ phim trong cùng vũ trụ điện ảnh so với phim độc lập cùng thể loại.
  2. **Phân tích Động học 50 Phim Hoạt hình Doanh thu Kỷ lục & Phân khúc Gia đình (`src/08_association_franchise/animated_trends.py`):**
     - Khai thác `bronze_raw_wikipedia_animated.parquet` & `silver_wikipedia_benchmarks.parquet` (`50` phim hoạt hình ăn khách nhất lịch sử, tổng doanh thu $> 51$ tỷ USD) kết hợp với **`575` phim thuộc thể loại `Animation`** trong tầng Gold (`bridge_movie_genre` + `fact_box_office_financials` + `p03_analysis_table`).
     - Phân tích 4 chiều đặc trưng của điện ảnh Hoạt hình:
       1. **Động học theo Thập kỷ & Kỷ nguyên CGI/3D (1994–2024):** Sự trỗi dậy của phim hoạt hình tỷ đô từ *The Lion King (1994)*, *Toy Story (1995)* đến *Frozen II*, *The Super Mario Bros. Movie*, *Inside Out 2*.
       2. **Tỷ trọng Thương hiệu Nhượng quyền (Franchise Dominance in Top 50 Animated):** Tỷ lệ áp đảo của các phần tiếp theo (Sequels/Franchises như *Despicable Me/Minions*, *Toy Story*, *Shrek*, *Frozen*, *Ice Age*, *Kung Fu Panda*, *Incredibles*) so với phim hoạt hình nguyên bản (Original IP).
       3. **Quy luật Điểm rơi Mùa vụ Kép (Dual-Peak Seasonality):** Kiểm định sự tập trung doanh thu của phim hoạt hình vào **Kỳ nghỉ Hè (Tháng 5–7)** và **Kỳ nghỉ Lễ cuối năm (Tháng 11–12)** so với các tháng thấp điểm.
       4. **Hiệu quả Tài chính & Rủi ro Thua lỗ (ROI & Downside Risk):** So sánh phân phối ROI thực, tỷ lệ bom tấn ($\text{ROI} \ge 2.5$) và tỷ lệ thua lỗ ($\text{ROI} < 0$) giữa dòng phim Hoạt hình (`Animation`) và dòng phim Live-Action kinh phí lớn.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `py -3.12 -m src.08_association_franchise.franchise_dynamics` và `py -3.12 -m src.08_association_franchise.animated_trends` xuất đầy đủ các bảng tổng hợp `p08_franchise_metrics.parquet`, `p08_sequel_trajectories.parquet`, `p08_animated_analysis.parquet` và các kiểm định thống kê hợp lệ ($p$-value, hiệu ứng cỡ mẫu).

---

### 🔹 Commit 4: Xây dựng Đồ thị Mạng lưới Đồng xem Tương tác, Bộ 6 Biểu đồ Học thuật 300 DPI & Pipeline Tự hành `run_all.py` (`visualizations.py`, `run_all.py`)
- **Commit Message:**
  ```text
  feat(p08-viz): xay dung do thi mang luoi cowatching tuong tac, bo 6 bieu do 300 dpi va pipeline run_all.py
  ```
- **Giải quyết Gap:** `G5`, `G6`.
- **Các tệp bổ sung:**
  - [NEW] `src/08_association_franchise/visualizations.py`
  - [NEW] `src/08_association_franchise/run_all.py`
  - [NEW] `docs/08_p08/figures/` (6 biểu đồ tĩnh chuẩn **300 DPI**)
  - [NEW] `src/08_association_franchise/outputs/` (bảng Parquet/CSV/JSON bàn giao & đồ thị HTML tương tác)
- **Nội dung công việc chi tiết:**
  1. **Xây dựng Hệ thống Trực quan hóa Chuẩn Xuất bản 300 DPI & Đồ thị Mạng lưới Tương tác (`src/08_association_franchise/visualizations.py`):**
     - **Hình 1 (`01_fpgrowth_vs_apriori_benchmark.png` — 300 DPI):** Biểu đồ đối sánh thời gian thực thi (Log-scale Runtime) và dung lượng bộ nhớ giữa **FP-Growth** và **Apriori** theo ngưỡng `min_support`, kèm đường tốc độ tăng tốc (Speedup Ratio $\times$).
     - **Hình 2 (`02_association_rules_support_conf_lift.png` — 300 DPI):** Biểu đồ phân tán đa chiều (Support vs. Confidence, mã hóa màu theo $\text{Lift}$ và kích thước điểm theo $\text{Zhang's Metric}$), phân tách vùng luật nội bộ vũ trụ điện ảnh (`intra_franchise`) và luật khám phá liên thương hiệu (`cross_franchise`).
     - **Hình 3 (`03_franchise_cowatch_network.png` — 300 DPI) & Đồ thị HTML tương tác (`franchise_cowatch_network.html`):** Đồ thị mạng lưới có hướng $G = (V, E)$ biểu diễn các cụm vũ trụ điện ảnh (nút $v \in V$ là bộ phim, kích thước theo tần suất xem, màu sắc theo Franchise; cạnh có hướng $e = (u \to v) \in E$ có độ dày tỷ lệ với $\text{Lift}(u \Rightarrow v)$), làm nổi bật các lộ trình xem phim cốt lõi (MCU, Star Wars, Middle-earth, Wizarding World, Pixar/Animated).
     - **Hình 4 (`04_franchise_sequel_decay_trajectories.png` — 300 DPI):** Biểu đồ quỹ đạo doanh thu thực (CPI-adjusted USD) và chỉ số giữ chân khán giả qua các phần phim thứ $k = 1, 2, \dots, K$, đối chiếu trực tiếp giữa nhóm thương hiệu tăng trưởng tích lũy và nhóm thương hiệu rơi vào bẫy "Mệt mỏi Thương hiệu" (*Franchise Fatigue*).
     - **Hình 5 (`05_top20_franchises_efficiency_matrix.png` — 300 DPI):** Ma trận hiệu quả 20 Vũ trụ Điện ảnh lớn nhất thế giới (Tổng doanh thu toàn cầu, Doanh thu trung bình mỗi phim, Hệ số biến thiên ổn định CV và Độ gắn kết đồng xem trung bình $\overline{\text{Lift}}$).
     - **Hình 6 (`06_animated_box_office_dynamics.png` — 300 DPI):** Biểu đồ 2 panel phân tích Top 50 Phim Hoạt hình Kỷ lục & 575 phim Animation: (Panel A) Xu hướng doanh thu theo thập kỷ và tỷ trọng Sequel/Franchise vs. Original IP; (Panel B) Phân phối mùa vụ phát hành (Hè tháng 5–7 & Lễ cuối năm tháng 11–12) và so sánh phân phối ROI giữa Hoạt hình vs. Live-Action.
  2. **Xây dựng Kịch bản Thực thi Tổng thể 1 Lệnh (`src/08_association_franchise/run_all.py`):**
     - Thực thi tuần tự từ đầu đến cuối (Idempotent Overwrite):
       1. Nạp dữ liệu & đối khớp thực thể (`franchise_resolver` + `data_loader`).
       2. Huấn luyện `MovieFranchiseMiner` (FP-Growth) & chạy benchmark đối sánh Apriori.
       3. Chạy phân tích động học `franchise_dynamics` (20 Franchises) & `animated_trends` (50 Animated Benchmarks + 575 Animation).
       4. Xuất toàn bộ bảng dữ liệu bàn giao vào `src/08_association_franchise/outputs/`:
          - `p08_association_rules.parquet` (và `.csv`): Danh sách đầy đủ các luật kết hợp $X \Rightarrow Y$ kèm 6 độ đo.
          - `p08_frequent_itemsets.parquet`: Danh sách các tập phim phổ biến.
          - `p08_franchise_metrics.parquet`: Bảng chỉ số tổng hợp 20 Vũ trụ Điện ảnh (kèm `fatigue_slope`, `mean_cowatch_lift`, `retention_rate`).
          - `p08_sequel_trajectories.parquet`: Dữ liệu từng phần phim $k = 1, \dots, K$ của 217 phim thuộc 20 Franchise.
          - `p08_animated_benchmarks.parquet`: Bảng phân tích 50 phim hoạt hình kỷ lục & 575 phim Animation.
          - `p08_key_findings.json`: Toàn bộ số liệu thống kê, kết quả kiểm định, tốc độ tăng tốc FP-Growth vs. Apriori và các phát hiện cốt lõi.
          - `franchise_cowatch_network.html`: Đồ thị mạng lưới tương tác nhúng trực tiếp vào Streamlit P10.
       5. Vẽ và lưu tự động 6 biểu đồ chuẩn **300 DPI** vào cả `src/08_association_franchise/outputs/figures/` và `docs/08_p08/figures/`.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `py -3.12 -m src.08_association_franchise.run_all` hoàn tất 100% không lỗi, sinh đầy đủ các tệp Parquet, `p08_key_findings.json`, `franchise_cowatch_network.html` và 6 biểu đồ PNG đạt chuẩn `(300, 300)` DPI.

---

### 🔹 Commit 5: Xây dựng Bộ Kiểm thử Tự động `tests/test_08_association_franchise/` (`test_metrics_and_fpgrowth.py`, `test_franchise_and_animated.py`, `test_handoff_p09_p10.py`)
- **Commit Message:**
  ```text
  test(p08): xay dung bo unit test va integration test cho MovieFranchiseMiner, sequel decay va hop dong p09/p10
  ```
- **Giải quyết Gap:** `G7` (phần kiểm thử tự động Pytest).
- **Các tệp bổ sung / thay đổi:**
  - [NEW] `tests/test_08_association_franchise/__init__.py`
  - [NEW] `tests/test_08_association_franchise/test_metrics_and_fpgrowth.py`
  - [NEW] `tests/test_08_association_franchise/test_franchise_and_animated.py`
  - [NEW] `tests/test_08_association_franchise/test_handoff_p09_p10.py`
  - [MODIFY] `.gitignore` (thêm ngoại lệ cho các tệp bàn giao gọn nhẹ trong `src/08_association_franchise/outputs/` để P09 và P10 tiêu thụ trực tiếp ngay khi clone repo)
- **Nội dung công việc chi tiết:**
  1. **`test_metrics_and_fpgrowth.py` (Kiểm thử đơn vị thuật toán & toán học):**
     - Kiểm증 công thức 6 độ đo (`Support`, `Confidence`, `Lift`, `Leverage`, `Conviction`, `Zhang's Metric`) trên ma trận giỏ hàng giải tích đã biết trước kết quả (bao gồm cả trường hợp biên $\text{Confidence} = 1.0 \implies \text{Conviction} = \infty$ được chặn an toàn).
     - Kiểm chứng thuật toán `MovieFranchiseMiner` (FP-Growth) cho ra tập phổ biến (`frequent_itemsets`) và tập luật kết hợp (`association_rules`) **trùng khớp 100%** với thuật toán `Apriori` trên cùng bộ dữ liệu thử nghiệm.
     - Kiểm chứng hiệu năng: thời gian thực thi của FP-Growth nhanh hơn Apriori và mọi luật xuất ra trong bảng chính thức đều thỏa mãn $\text{Lift} > 2.0$.
  2. **`test_franchise_and_animated.py` (Kiểm thử toàn vẹn dữ liệu & chống cạm bẫy thứ tự phần phim):**
     - Kiểm chứng `franchise_resolver.py` giữ nguyên 100% `74` cặp `p02_trusted_exact` từ `trusted_franchise_membership.parquet` và mở rộng độ phủ khớp nối `movie_key` lên $\ge 190/217$ phim Franchise Wikipedia.
     - **Kiểm thử chống hồi quy cạm bẫy thứ tự phần phim (`test_chronological_installment_order_not_revenue_rank`):** Xác nhận trong mọi thương hiệu (ví dụ *Marvel Cinematic Universe*, *Star Wars*, *James Bond*), phần phim có `installment_number == 1` luôn là bộ phim phát hành sớm nhất theo lịch sử (`Iron Man (2008)`, `Star Wars (1977)`, `Dr. No (1962)`), tuyệt đối không bị gán nhầm theo thứ hạng doanh thu (`Avengers: Endgame` hay `Skyfall`).
     - Kiểm chứng bảng phân tích 50 phim hoạt hình kỷ lục (`p08_animated_benchmarks.parquet`) có đúng 50 bản ghi gốc từ Wikipedia, không có giá trị âm hoặc `NaN` ở cột doanh thu thực `worldwide_gross_real_usd`.
  3. **`test_handoff_p09_p10.py` (Kiểm thử hợp đồng bàn giao cho P09 & P10):**
     - Kiểm chứng `CowatchFranchiseEngine.load()` hoạt động out-of-the-box không cần cấu hình thủ công.
     - Kiểm chứng `recommend_cowatched()` và `score_candidate_pairs_for_p09()` trả về đúng cấu trúc cột (`movie_key`, `title`, `cowatch_score`, `max_lift`, `mean_confidence`, `zhang_metric`, `is_same_franchise`), khóa chính `movie_key` khớp hợp lệ với `dim_movie.parquet`.
     - Thực thi nguyên văn đoạn code mẫu Quick Consumption trong `docs/08_p08/README.md` để đảm bảo không bao giờ xảy ra lỗi `KeyError` hay `FileNotFoundError`.
     - Kiểm tra toàn bộ 6 tệp biểu đồ `.png` trong `docs/08_p08/figures/` tồn tại và có metadata độ phân giải đạt chuẩn `(300, 300)` DPI.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `py -3.12 -m pytest tests/test_08_association_franchise -v` đạt **100% PASSED** ($\ge 25$ test cases, 0 warnings).

---

### 🔹 Commit 6: Hoàn thiện Tài liệu Bàn giao `docs/08_p08/README.md`, Chương Báo cáo Học thuật `docs/08_p08/chapter_p08.tex` & Đồng bộ `BaoCao_TongKet_IT4930.tex`
- **Commit Message:**
  ```text
  docs(p08): hoan thien docs/08_p08/README.md, bien soan chapter_p08.tex va dong bo BaoCao_TongKet_IT4930.tex
  ```
- **Giải quyết Gap:** `G7` (phần tài liệu bàn giao & báo cáo học thuật LaTeX).
- **Các tệp bổ sung / thay đổi:**
  - [NEW] `docs/08_p08/README.md`
  - [NEW] `docs/08_p08/chapter_p08.tex`
  - [MODIFY] `README.md` (cập nhật dòng P08 trong Bảng điều hướng Mục 4 và thêm mục tóm tắt P08)
  - [MODIFY] `BaoCao_TongKet_IT4930.tex` (bổ sung tiểu mục Hồ sơ chuyên đề P08 tại Chương 1 và nhúng `\input{docs/08_p08/chapter_p08.tex}` đúng vị trí chương P08)
  - [MODIFY] `BaoCao_TongKet_IT4930.pdf` (biên dịch cập nhật bản PDF hoàn chỉnh)
- **Nội dung công việc chi tiết:**
  1. **Viết tài liệu bàn giao [`docs/08_p08/README.md`](IT4930-Project-Film/docs/08_p08/README.md) tuân thủ nghiêm ngặt 4 mục chuẩn của `huong_dan.txt` Mục 8:**
     - **Mục 1 — Danh Mục Sản Phẩm Bàn Giao (Deliverables):** Liệt kê đầy đủ đường dẫn, số dòng và kích thước của `p08_association_rules.parquet`, `p08_frequent_itemsets.parquet`, `p08_franchise_metrics.parquet`, `p08_sequel_trajectories.parquet`, `p08_animated_benchmarks.parquet`, `p08_key_findings.json`, đồ thị mạng lưới tương tác `franchise_cowatch_network.html` và bộ 6 biểu đồ 300 DPI tại `docs/08_p08/figures/`.
     - **Mục 2 — Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code):** Cung cấp code mẫu Python copy-paste chạy ngay cho **P09** (`CowatchFranchiseEngine.load().score_candidate_pairs_for_p09(...)`) và **P10** (nạp bảng chỉ số 20 Franchise, quỹ đạo Sequel Decay, Top 50 Animated và đồ thị mạng lưới HTML).
     - **Mục 3 — Quy Cách Lược Đồ & Ràng Buộc Dữ Liệu (Data Contract & Notes):** Đặc tả chi tiết schema từng bảng, khóa chính `movie_key`, sự khác biệt giữa `installment_number` (thứ tự thời gian phát hành) và `gross_rank_in_franchise` (thứ hạng doanh thu), cùng nhãn nguồn đối khớp thực thể (`p02_trusted_exact`, `p08_normalized_title_year`, `tmdb_collection`).
     - **Mục 4 — Tài Liệu Nghiên Cứu Chi Tiết (Deep-Dive References):** Dẫn link tới `docs/08_p08/chapter_p08.tex` và các kịch bản phân tích chuyên sâu.
  2. **Biên soạn chương báo cáo học thuật [`docs/08_p08/chapter_p08.tex`](IT4930-Project-Film/docs/08_p08/chapter_p08.tex) và tích hợp vào [`BaoCao_TongKet_IT4930.tex`](IT4930-Project-Film/BaoCao_TongKet_IT4930.tex):**
     - Đặt **Bảng Hồ sơ Đóng góp Chuyên đề P08** chuẩn định dạng hộp tiêu đề đỏ SOICT ở ngay đầu chương.
     - Trình bày chặt chẽ cơ sở lý thuyết toán học: Bài toán khai phá tập phổ biến trên giỏ hàng thưa, nguyên lý nén cấu trúc cây tiền tố **FP-Tree** và thuật toán đệ quy **FP-Growth** (Han, Pei & Yin, 2000 — ACM SIGMOD), phân tích độ phức tạp tính toán so với **Apriori**, hệ thống 6 độ đo kết hợp (`Support`, `Confidence`, `Lift`, `Leverage`, `Conviction`, `Zhang's Metric`), và mô hình định lượng suy giảm doanh thu phần tiếp theo (*Sequel Decay*).
     - Trình bày bảng kết quả thực nghiệm định lượng và nhúng toàn bộ 6 biểu đồ 300 DPI (`docs/08_p08/figures/01_*.png` đến `06_*.png`), kiểm tra log biên dịch `xelatex` để xử lý triệt để mọi cảnh báo `Overfull \hbox`.
- **Tiêu chí nghiệm thu (Verification):**
  - Biên dịch `xelatex -interaction=nonstopmode BaoCao_TongKet_IT4930.tex` hai lần liên tiếp đạt `Exit code 0`, **0 lỗi cú pháp**, **0 cảnh báo `Overfull \hbox` tại chương P08**, và chạy lại `py -3.12 -m pytest` toàn bộ kho mã nguồn đạt 100% PASSED.

---

## 4. BẢNG TỔNG HỢP LỘ TRÌNH THỰC THI NHANH

| Thứ tự | Mã Commit (Chuẩn Conventional Commits) | Tệp tác động chính | Lệnh kiểm tra nhanh (Verification Command) |
| :---: | :--- | :--- | :--- |
| **1** | `feat(p08-data): khoi tao cau truc p08, bo nap du lieu zero-config va cau noi thuc the franchise-animated` | `src/08_association_franchise/config.py`, `franchise_resolver.py`, `data_loader.py` | `py -3.12 -m src.08_association_franchise.data_loader` |
| **2** | `feat(p08-fpgrowth): xay dung lop OOP MovieFranchiseMiner, khai pha luat ket hop fp-growth va benchmark apriori` | `src/08_association_franchise/association_metrics.py`, `miner.py`, `engine.py` | `py -3.12 -m src.08_association_franchise.miner` |
| **3** | `feat(p08-dynamics): phan tich dong hoc sequel decay 20 vu tru dien anh va xu huong 50 phim hoat hinh ky luc` | `src/08_association_franchise/franchise_dynamics.py`, `animated_trends.py` | `py -3.12 -m src.08_association_franchise.franchise_dynamics` |
| **4** | `feat(p08-viz): xay dung do thi mang luoi cowatching tuong tac, bo 6 bieu do 300 dpi va pipeline run_all.py` | `src/08_association_franchise/visualizations.py`, `run_all.py`, `docs/08_p08/figures/*.png` | `py -3.12 -m src.08_association_franchise.run_all` |
| **5** | `test(p08): xay dung bo unit test va integration test cho MovieFranchiseMiner, sequel decay va hop dong p09/p10` | `tests/test_08_association_franchise/test_*.py`, `.gitignore` | `py -3.12 -m pytest tests/test_08_association_franchise -v` |
| **6** | `docs(p08): hoan thien docs/08_p08/README.md, bien soan chapter_p08.tex va dong bo BaoCao_TongKet_IT4930.tex` | `docs/08_p08/README.md`, `docs/08_p08/chapter_p08.tex`, `BaoCao_TongKet_IT4930.tex`, `README.md` | `xelatex -interaction=nonstopmode BaoCao_TongKet_IT4930.tex` |
