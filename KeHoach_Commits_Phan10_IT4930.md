# KẾ HOẠCH CHỈNH SỬA & LỘ TRÌNH COMMIT — PHẦN 10 (P10: STREAMLIT MOVIE PLATFORM, STORYTELLING & INTEGRATION)

- **Học phần:** IT4930 — Nhập môn Khoa học Dữ liệu
- **Phân hệ:** Phần 10 (`src/10_web_dashboard/`, `tests/test_10_web_dashboard/`, `docs/10_p10/`)
- **Chuyên đề kỹ thuật:** Xây Dựng Nền Tảng Web Dashboard Điều Hành Tập Trung Bằng Streamlit, Trực Quan Hóa Tương Tác Plotly & Kịch Bản Storytelling 3 Hồi (*Streamlit Movie Intelligence Platform, Real-Time Interactive Dashboard, Multi-Source Integration & 3-Act Data Storytelling*)
- **Người phụ trách:** Thành viên 10 (Full-stack & Storyteller)
- **Nhánh kiểm tra hiện tại:** `main` (chưa có mã nguồn `src/10_web_dashboard/`, cần khởi tạo từ đầu theo đúng chuẩn kiến trúc P01–P09)
- **Nhánh phát triển đề xuất:** `feature/p10-streamlit-web-platform`

---

## 1. ĐÁNH GIÁ HIỆN TRẠNG & KHOẢNG TRỐNG KỸ THUẬT (GAP ANALYSIS)

Đối chiếu yêu cầu của **Mảng chuyên môn 10 (Module 10)** cùng **Công việc 5 (Trực Quan Hóa & Storytelling)** và **Công việc 7 (Xây Dựng Ứng Dụng End-User)** trong [`KeHoach_BTL_IT4930_Nhom.tex`](file:///D:/Hust/Junior_year/First_semester/IT4930/KeHoach_BTL_IT4930_Nhom.tex) (dòng 158, 174, 211, 241, 342–359, 396–423, 468, 711–729, 757–759) với hiện trạng kho mã nguồn và các gói bàn giao thượng nguồn (P01–P09) cho thấy:

### 1.1. Hiện trạng các gói bàn giao thượng nguồn sẵn sàng cho P10 (Upstream Deliverables)
1. **Hồ dữ liệu Medallion Lakehouse (P01 — `data/02_silver/` & `data/03_gold/`):**
   - Tầng Gold gồm 10 bảng Parquet chuẩn Star Schema (`dim_movie.parquet` $96.187$ phim kèm trường `poster_path`, `fact_box_office_financials.parquet`, `fact_movie_ratings.parquet`, `dim_genre.parquet`, `dim_franchise.parquet`, `dim_person.parquet`, `bridge_movie_genre.parquet`, `bridge_movie_person.parquet`).
   - Tầng Silver chứa `silver_wikipedia_benchmarks.parquet` (gồm Top doanh thu, Kinh phí kỷ lục, AFI Top 100, 1.408 phim Oscar, 50 phim hoạt hình doanh thu cao nhất) và `silver_franchise_movie.parquet` ($20$ vũ trụ điện ảnh lớn, $217$ phim).
2. **Kho đặc trưng & Báo cáo Chất lượng Dữ liệu (P02 — `deliveries/p02/p02-release-02/p02-release-02-team.zip`):**
   - Bảng `movie_features_snapshot.parquet` ($96.187$ phim $\times$ $29$ đặc trưng chuyên sâu: Star Power, Director Power, Franchise Momentum, CPI/Oscar Prestige) và `p04_candidate_features.parquet`.
3. **Khai phá Thống kê EDA & Động học Lũy thừa (P03 — `src/03_eda_analytics/`):**
   - Bảng phân tích `src/03_eda_analytics/outputs/p03_analysis_table.parquet`, `key_findings.json` và 04 Insight nghiệp vụ cốt lõi (Nghịch lý kinh phí – ROI, Mệt mỏi thương hiệu, Nghịch lý phê bình Metascore vs. IMDb vs. Oscar, Mùa vụ phát hành).
4. **Dự báo Doanh thu Phòng vé & Mô phỏng Bom tấn (P04 & P09 — `deliveries/p04/` & `src/09_hybrid_recommender/`):**
   - Gói bàn giao `deliveries/p04/p04-release-01/p04-release-01-team.zip`, module `src/04_box_office_prediction/` (nhánh `feature/p04-box-office-prediction`) và nhánh giải thích doanh thu `explain_box_office` trong `DualTreeSHAPExplainer` của P09.
5. **Ngữ nghĩa Tag, Cảm xúc Khán giả & Uy tín Giải thưởng CPI (P05 — `deliveries/p05/p05-release-01-team.zip`):**
   - Chứa `tags/canonical_tags.parquet` ($129.041$ canonical tags), `tags/movie_tag_counts.parquet` ($100.281$ cặp phim–tag), `semantic/bertopic_topics.csv` ($34$ chủ đề BERTopic), `sentiment/reviewed_tag_labels.csv` + `sentiment/test_predictions.csv`, và `prestige/movie_prestige.parquet` ($2.594$ bản ghi đối soát IMDb vs. Metascore vs. Oscar & chỉ số `prestige_index`).
6. **Truy hồi Ngữ nghĩa, Lọc Cộng tác, Luật Kết hợp & Gợi ý Lai ghép Hai Tầng kèm TreeSHAP (P06–P09):**
   - `SemanticMovieRetriever` (P06), `SVDMovieRecommender` (P07), `CowatchFranchiseEngine` (P08 — nhánh `feature/p08-association-franchise`), và đặc biệt là cổng dịch vụ hợp nhất `HybridMovieRecommenderAPI` (P09 — nhánh `feature/p09-hybrid-recommender`) phản hồi gợi ý + giải thích TreeSHAP trong $<45\text{ ms}$.

### 1.2. Bảng 07 khoảng trống kỹ thuật & cạm bẫy tích hợp cần giải quyết trong P10 (G1–G7)

| Mã lỗi | Hạng mục trong Kế hoạch (`.tex`) | Hiện trạng & Cạm bẫy tích hợp thực tế | Giải pháp kỹ thuật bắt buộc trong P10 |
| :--- | :--- | :--- | :--- |
| **G1** | **Cạm bẫy đường dẫn tuyệt đối trong `movie_lakehouse.duckdb` & Yêu cầu chạy 100% Offline** | Như đã ghi nhận tại `README.md` (dòng 229–231), tệp `data/movie_lakehouse.duckdb` chứa 28 `VIEW` trỏ cứng đường dẫn tuyệt đối của máy khởi tạo ban đầu. Nếu P10 gọi thẳng các view này trên máy khác hoặc khi ngắt mạng tại phòng bảo vệ, ứng dụng sẽ báo lỗi `IO Error` hoặc treo khi tải ảnh/model. | Xây dựng **`data_gateway.py`** tạo kết nối DuckDB In-Memory bảo toàn (`duckdb.connect(":memory:")`) và **tự động đăng ký lại toàn bộ View tương đối** trỏ trực tiếp tới `data/03_gold/*.parquet` và `data/02_silver/*.parquet` ngay khi khởi động.<br>- Mọi mô hình, dữ liệu giải nén từ `deliveries/p02`, `deliveries/p04`, `deliveries/p05` được nạp qua `@st.cache_resource` / `@st.cache_data` đảm bảo vận hành **100% Offline** với thời gian phản hồi $<1\text{ giây}$. |
| **G2** | **Hiển thị Poster TMDB khi Offline vs. Online (Fallback SVG Poster)** | Kế hoạch (dòng 405, 722) yêu cầu hiển thị poster phim từ trường `poster_path`, nhưng câu hỏi vấn đáp của TS. Nguyễn Văn Sơn (dòng 726) nhấn mạnh kịch bản **không có kết nối Internet trong phòng thi**. Nếu chỉ nhúng URL `https://image.tmdb.org/t/p/w500/...`, giao diện sẽ bị vỡ ảnh (`broken image icon`) khi mất wifi. | Xây dựng bộ kết xuất **`poster_renderer.py`** thông minh 2 chế độ:<br>1. Khi có mạng hoặc bộ đệm ảnh cục bộ: hiển thị ảnh TMDB từ `poster_path`.<br>2. Khi **Offline 100%** hoặc phim thiếu `poster_path`: tự động sinh **Poster Đồ họa SVG Điện ảnh động (Dynamic SVG Movie Poster Card)** nhúng trực tiếp bằng Base64 URI với bảng màu SOICT Navy & Gold (`#102C57`, `#D4AF37`), in rõ tựa phim, năm phát hành, đạo diễn, thể loại và huy hiệu điểm số — tuyệt đối không bao giờ vỡ giao diện! |
| **G3** | **Quy chuẩn Thiết kế Đồ họa Khoa học (Wilke & Knaflic) & Bảng màu Điện ảnh** | Kế hoạch (dòng 344–350) yêu cầu áp dụng nguyên lý *Data-Ink Ratio* của Claus O. Wilke và *Storytelling with Data* của Cole Knaflic với 3 mã màu chuẩn: **SOICT Navy (`#102C57`)**, **Oscar Gold (`#D4AF37`)**, và **Box Office Ruby Red (`#B42828`)**, cùng đồ thị tương tác Plotly. | Xây dựng **`theme_config.py`** định nghĩa CSS tùy chỉnh và Plotly Template thống nhất (`SOICT_CINEMA_TEMPLATE`):<br>- Loại bỏ hoàn toàn đường lưới thừa, viền rườm rà và hiệu ứng 3D giả lập.<br>- Áp dụng nhất quán bảng màu `#102C57` (chính/học thuật), `#D4AF37` (điểm nhấn/bom tấn/Oscar), `#B42828` (cảnh báo rủi ro lỗ vốn/tiêu cực) trên toàn bộ 4 phân hệ. |
| **G4** | **Phân hệ 1: Smart Movie Discovery & Explainable Recommender (Kịch bản Live Demo 1)** | Cần tích hợp mượt mà P06 + P07 + P08 + P09 để người dùng chọn phim (như *"Inception (2010)"*, *"Interstellar (2014)"*, *"The Godfather (1972)"*) hoặc nhập mô tả tự do $\to$ hiển thị Top-5/Top-10 phim kèm poster, chế độ Cold-Start và nút **"Giải thích AI (TreeSHAP)"** vẽ biểu đồ Waterfall & tỷ trọng `%`. | Xây dựng **`subsystem1_recommender.py`** kết nối trực tiếp `HybridMovieRecommenderAPI` (cùng adapter tự chủ nếu chạy độc lập trên nhánh chưa merge P09):<br>- Cho phép lọc theo thể loại, khoảng năm phát hành, lựa chọn hồ sơ người dùng (Warm vs. Cold-Start).<br>- Khi bấm *"Giải thích AI"*, vẽ biểu đồ **Plotly TreeSHAP Waterfall** và **6-Group Attribution Bar** chỉ rõ `%` đóng góp của Cốt truyện, Đạo diễn, Đồng thưởng thức, SVD và Giải thưởng. |
| **G5** | **Phân hệ 2: Tag Semantics, Aspect Sentiment Radar & Prestige Paradox (Kịch bản Live Demo 2)** | Kế hoạch (dòng 404–407, 420) yêu cầu: (1) Đám mây/biểu đồ từ khóa ngữ nghĩa từ MovieLens tags & cụm chủ đề BERTopic, (2) Biểu đồ **Radar đa chiều** so sánh sắc thái cảm xúc theo khía cạnh (*Kịch bản/Cốt truyện* vs. *Kỹ xảo/Hình ảnh* vs. *Diễn xuất* vs. *Âm nhạc* vs. *Giải trí*), (3) Đối soát tam giác **IMDb (Đại chúng) vs. Metascore (Hàn lâm) vs. Tượng vàng Oscar & CPI**. | Xây dựng **`subsystem2_tag_prestige.py`** tiêu thụ dữ liệu P05 (`p05-release-01-team.zip`) + P03:<br>- Phân rã các canonical tags và điểm cảm xúc của từng phim thành **5 trục Radar Điện ảnh** (*Cốt truyện & Chiều sâu*, *Kỹ xảo & Hình ảnh*, *Diễn xuất & Đạo diễn*, *Không khí & Âm thanh*, *Tính Giải trí*).<br>- Trực quan hóa "Nghịch lý Phê bình" (Insight 3): đối sánh trực quan điểm IMDb quy đổi thang 100, Metascore, chỉ số CPI và số giải Oscar/Đề cử (tuân thủ nghiêm ngặt ràng buộc `has_award_evidence` của P05). |
| **G6** | **Phân hệ 3: Box Office Predictor & Studio Simulator (Kịch bản Live Demo 3)** | Kế hoạch (dòng 409–412, 421) yêu cầu giao diện mô phỏng cho nhà sản xuất: thanh trượt ngân sách (USD), chọn thể loại, sức hút đạo diễn/ngôi sao, tháng phát hành (mùa vụ), thuộc chuỗi thương hiệu hay không $\to$ dự báo **Doanh thu toàn cầu (USD)**, **Tỷ suất ROI (%)**, **Xác suất Hòa vốn / Bom tấn (%)** và đường cong đáp ứng ngân sách + giải thích SHAP. | Xây dựng **`subsystem3_box_office_simulator.py`** kết nối mô hình P04 (`p04-release-01` / `BoxOfficePredictor`) và nhánh Box Office XAI của P09:<br>- Cung cấp bộ điều khiển tham số tiền phát hành trực quan kèm các kịch bản mẫu 1-Click (*Sci-Fi Tentpole $150M tháng 7*, *Horror Indie $15M tháng 10*, *Animation Family $120M tháng 11*).<br>- Hiển thị đồng hồ đo (*Plotly Gauge*) xác suất bom tấn, phân rã đóng góp TreeSHAP và đường cong độ nhạy kinh phí – ROI (Insight 1 & 4). |
| **G7** | **Phân hệ 4: Cinematic Benchmarks, Franchise Explorer & Kịch bản Storytelling 3 Hồi** | Kế hoạch (dòng 352–358, 409–413, 717, 723) yêu cầu: (1) Khám phá 50 phim doanh thu cao nhất, 50 phim hoạt hình ăn khách nhất, 100 kiệt tác AFI, 1.408 phim Oscar, (2) Đồ thị mạng lưới tương tác 20 vũ trụ điện ảnh lớn & hiện tượng "Mệt mỏi thương hiệu" (Insight 2), và (3) Dẫn dắt câu chuyện dữ liệu **Storytelling 3 Hồi** cho 15 phút bảo vệ. | Xây dựng **`subsystem4_benchmarks_franchise.py`** và chế độ trình chiếu **`storytelling_mode.py`**:<br>- Hiển thị bảng xếp hạng tương tác từ `silver_wikipedia_benchmarks.parquet`, đồ thị mạng lưới **Interactive Franchise & Co-Watching Network (Plotly)** và biểu đồ suy giảm doanh thu qua các phần phim (*Franchise Fatigue*).<br>- Tích hợp thanh điều hướng **"Chế độ Trình chiếu Bảo vệ 3 Hồi (3-Act Presentation Walkthrough)"** dẫn dắt mạch lạc từ Hồi 1 (Bài toán & Nỗi niềm điện ảnh) $\to$ Hồi 2 (Kiến trúc Lakehouse & Đột phá ML/XAI) $\to$ Hồi 3 (Trải nghiệm Quyết định Tương tác). |

---

## 2. LỘ TRÌNH 6 COMMIT NGUYÊN TỬ (ATOMIC COMMITS PLAN)

Để quá trình phát triển phân hệ P10 mạch lạc, tuân thủ chuẩn thiết kế đồ họa khoa học (Wilke & Knaflic), vận hành **100% Offline** với độ trễ tương tác $<1\text{ giây}$ và vượt qua toàn bộ kiểm thử tự động, công việc được chia thành **06 commit nguyên tử**:

1. **Commit 1 (`feat(p10): build offline-first data gateway, dynamic SVG poster renderer and SOICT cinema theme`):** Xây dựng cấu hình bảng màu/chủ đề chuẩn Wilke & Knaflic (`theme_config.py`), bộ kết xuất poster SVG offline không bao giờ lỗi ảnh (`poster_renderer.py`) và tầng truy cập dữ liệu hợp nhất 100% Offline (`data_gateway.py`) kết nối P01–P09.
2. **Commit 2 (`feat(p10): implement subsystem 1 smart movie discovery and TreeSHAP explainable recommender`):** Xây dựng Phân hệ 1 (`subsystem1_recommender.py`) thực hiện Kịch bản Live Demo 1: tìm kiếm phim theo tựa đề/ngôn ngữ tự nhiên, gợi ý Top-K lai ghép hai tầng, hiển thị thẻ phim kèm poster và biểu đồ thác nước TreeSHAP giải thích lý do gợi ý.
3. **Commit 3 (`feat(p10): implement subsystem 2 tag semantics, 5-axis sentiment radar and prestige paradox explorer`):** Xây dựng Phân hệ 2 (`subsystem2_tag_prestige.py`) thực hiện Kịch bản Live Demo 2: khai phá nhãn cộng đồng MovieLens & chủ đề BERTopic, biểu đồ Radar 5 trục cảm xúc (Kịch bản vs. Kỹ xảo...) và đối soát tam giác IMDb – Metascore – Oscar/CPI.
4. **Commit 4 (`feat(p10): implement subsystem 3 box office studio simulator and subsystem 4 franchise & benchmarks explorer`):** Xây dựng Phân hệ 3 (`subsystem3_box_office_simulator.py` — Kịch bản Live Demo 3 dự báo doanh thu, ROI, xác suất bom tấn cho nhà sản xuất) và Phân hệ 4 (`subsystem4_benchmarks_franchise.py` — khám phá AFI 100, Top 50 doanh thu/hoạt hình, 1.408 phim Oscar và đồ thị mạng lưới 20 vũ trụ điện ảnh).
5. **Commit 5 (`feat(p10): assemble main Streamlit platform, 3-act storytelling walkthrough, figures and test suite`):** Hợp nhất ứng dụng chính `src/10_web_dashboard/app.py`, tích hợp chế độ dẫn chuyện 3 hồi (`storytelling_mode.py`), xuất 05 biểu đồ học thuật 300 DPI (`visualizations.py`) vào `docs/10_p10/figures/` và viết bộ kiểm thử tự động `tests/test_10_web_dashboard/` (Unit Test + Headless App Smoke Test).
6. **Commit 6 (`docs(p10): write academic report section, 3-act presentation script and handoff documentation`):** Viết chương báo cáo học thuật LaTeX `docs/10_p10/p10_report_section.tex`, kịch bản thuyết trình 3 hồi 15 phút (1.5 phút/thành viên) tại `docs/10_p10/README.md` và cập nhật `README.md` gốc.

---

## 3. ĐẶC TẢ CHI TIẾT TỪNG COMMIT

### 🔹 COMMIT 1: Hạ tầng Dữ liệu 100% Offline, Bộ Kết xuất Poster SVG & Chủ đề Đồ họa SOICT Cinema
- **Commit Message:**
  ```text
  feat(p10): build offline-first data gateway, dynamic SVG poster renderer and SOICT cinema theme
  ```
- **Tệp tạo mới:**
  - `src/10_web_dashboard/__init__.py`
  - `src/10_web_dashboard/theme_config.py`
  - `src/10_web_dashboard/poster_renderer.py`
  - `src/10_web_dashboard/data_gateway.py`
- **Nội dung công việc chi tiết:**
  1. **Quy chuẩn Đồ họa Khoa học & Bảng màu Điện ảnh (`theme_config.py`):**
     - Định nghĩa hằng số bảng màu chuẩn theo đúng [`KeHoach_BTL_IT4930_Nhom.tex`](file:///D:/Hust/Junior_year/First_semester/IT4930/KeHoach_BTL_IT4930_Nhom.tex#L348):
       - `COLOR_SOICT_NAVY = "#102C57"` (Chuẩn mực học thuật, thanh điều hướng, đường cơ sở)
       - `COLOR_OSCAR_GOLD = "#D4AF37"` (Doanh thu bom tấn, giải thưởng Oscar/CPI, tín hiệu đóng góp dương)
       - `COLOR_RUBY_RED = "#B42828"` (Cảnh báo rủi ro thất bại phòng vé, độ suy giảm thương hiệu, tín hiệu âm)
       - `COLOR_EMERALD_POSITIVE = "#1E8449"`, `COLOR_SLATE_NEUTRAL = "#5D6D7E"`, `COLOR_CREAM_BG = "#F8F9FA"`
     - Xây dựng hàm `apply_soict_cinema_theme()` tiêm CSS tinh gọn cho Streamlit (thẻ KPI bo góc viền vàng kim, tiêu đề phân cấp rõ ràng, ẩn các chi tiết thừa) và `get_plotly_template()` tối ưu hóa tỷ lệ mực dữ liệu (*Data-Ink Ratio* của Wilke & Knaflic: bỏ lưới dọc rườm rà, làm nổi bật nhãn trực tiếp trên dữ liệu).
  2. **Bộ kết xuất Poster Điện ảnh Offline-Safe (`poster_renderer.py`):**
     - Xây dựng hàm `get_movie_poster_uri(title, release_year, genres, rating, poster_path=None, offline_mode=True) -> str`:
       - Tự động sinh mã hình ảnh **SVG Poster nghệ thuật chất lượng cao** được mã hóa dạng `data:image/svg+xml;base64,...` với dải màu chuyển sắc theo thể loại chính, khung viền vàng Oscar, tên phim tự động ngắt dòng, năm phát hành và huy hiệu điểm đánh giá.
       - Hỗ trợ tuỳ chọn nạp ảnh thật từ `https://image.tmdb.org/t/p/w500{poster_path}` khi người dùng bật công tắc *"Trực tuyến (TMDB CDN)"* kèm cơ chế `onerror` tự động lùi về SVG Poster nếu mất kết nối mạng trong phòng bảo vệ.
  3. **Cổng Dữ liệu & Mô hình Hợp nhất 100% Offline (`PlatformDataGateway` trong `data_gateway.py`):**
     - Khắc phục triệt để lỗi đường dẫn tuyệt đối trong `movie_lakehouse.duckdb` bằng cách khởi tạo DuckDB in-memory và đăng ký tự động toàn bộ các bảng Parquet trong `data/03_gold/` và `data/02_silver/` thành các View chuẩn (`dim_movie`, `fact_box_office_financials`, `fact_movie_ratings`, `dim_genre`, `dim_franchise`, `silver_wikipedia_benchmarks`, `silver_franchise_movie`).
     - Tự động giải nén an toàn (nếu chưa giải nén) và nạp các gói bàn giao thượng nguồn từ `deliveries/p02/p02-release-02/p02-release-02-team.zip`, `deliveries/p04/p04-release-01/p04-release-01-team.zip` (nếu có) và `deliveries/p05/p05-release-01-team.zip`.
     - Kết nối trực tiếp tới động cơ gợi ý & giải thích của P09 (`src.09_hybrid_recommender.api.HybridMovieRecommenderAPI`) thông qua `importlib.import_module`, kèm **Self-Contained Engine Fallback** ngay bên trong `data_gateway.py` (sử dụng P06 `SemanticMovieRetriever` + P05 Embeddings/CPI + Silver Franchise/Ratings + GBDT/TreeSHAP) để nhánh `feature/p10-streamlit-web-platform` chạy độc lập 100% trên `main` ngay cả trước khi các nhánh `p04`, `p08`, `p09` được merge!
- **Tiêu chí nghiệm thu Commit 1:**
  - `PlatformDataGateway` khởi tạo toàn bộ kho dữ liệu và mô hình trong $<3\text{ giây}$ (lần đầu) và $<50\text{ ms}$ (từ bộ đệm), hoạt động hoàn toàn không cần kết nối Internet; SVG Poster trả về chuỗi URI hợp lệ cho mọi bộ phim.

---

### 🔹 COMMIT 2: Phân hệ 1 — Khám phá Phim Thông minh & Gợi ý Lai ghép Giải thích bằng TreeSHAP
- **Commit Message:**
  ```text
  feat(p10): implement subsystem 1 smart movie discovery and TreeSHAP explainable recommender
  ```
- **Tệp tạo mới:**
  - `src/10_web_dashboard/subsystem1_recommender.py`
- **Nội dung công việc chi tiết:**
  1. **Thanh công cụ Tìm kiếm & Kịch bản Mẫu 1-Click (Live Demo 1):**
     - Cung cấp nút chọn nhanh các tác phẩm kinh điển phục vụ bảo vệ trực tiếp: *"Inception (2010)"*, *"Interstellar (2014)"*, *"The Godfather (1972)"*, *"Toy Story (1995)"*, *"Spirited Away (2001)"* hoặc ô tìm kiếm hơn $10.795$ tựa phim / truy vấn cốt truyện tự nhiên tiếng Anh & tiếng Việt.
     - Cho phép tùy chỉnh bộ lọc: Thể loại (`Genre`), Khoảng năm phát hành (`Release Year`), Số lượng gợi ý (`Top-K`), và Hồ sơ người xem (`Cold-Start Guest` vs. `Warm User ID`).
  2. **Hiển thị Thẻ Phim Gốc & Danh sách Top-K Gợi ý kèm Poster:**
     - Hiển thị thẻ thông tin phim mồi (*Seed Movie Card*) gồm Poster, Đạo diễn, Dàn diễn viên, Thể loại, Điểm Bayesian, Chỉ số uy tín CPI/Oscar và **Huy hiệu Chế độ Định tuyến (Cold-Start Mode Badge)**.
     - Trình bày lưới thẻ phim đề xuất (*Recommendation Gallery*) với Poster trực quan, điểm tương thích tổng hợp (`Predicted Hybrid Score`), năm phát hành, đạo diễn và lý do tóm tắt.
  3. **Bảng Giải thích Nhân quả AI bằng TreeSHAP (Interactive XAI Panel):**
     - Khi người dùng chọn một phim trong danh sách đề xuất (mặc định mở sẵn phim Top-1 như *The Dark Knight* hoặc *Shutter Island* / *Interstellar* khi tra cứu *Inception*), hiển thị đồng thời:
       - **Biểu đồ Thác nước Cục bộ (Plotly Local TreeSHAP Waterfall Chart):** Minh họa trực quan cách điểm dự báo đi từ giá trị nền $E[f(X)] = \phi_0$ cộng dồn từng đóng góp $\phi_j$ của 14 đặc trưng để đạt điểm cuối cùng $\hat{f}(\mathbf{x})$.
       - **Biểu đồ Phân rã 6 Nhóm Lý do (%) & Lời giải thích Tự nhiên:** Chỉ rõ tỷ trọng phần trăm đóng góp của *Tương đồng cốt truyện Sentence-BERT*, *Cùng đạo diễn & Thể loại*, *Thói quen xem cùng (Lift)*, *Sở thích cộng tác SVD* và *Uy tín giải thưởng*.
- **Tiêu chí nghiệm thu Commit 2:**
  - Thực hiện trọn vẹn **Kịch bản Live Demo 1** trong `<100 ms` sau khi nạp cache; các hàm dựng biểu đồ Plotly (`build_recsys_waterfall_figure`, `build_group_contribution_figure`) trả về đối tượng `go.Figure` chuẩn mực, kiểm thử độc lập dễ dàng.

---

### 🔹 COMMIT 3: Phân hệ 2 — Ngữ nghĩa Nhãn Cộng đồng, Radar Cảm xúc 5 Trục & Nghịch lý Danh tiếng
- **Commit Message:**
  ```text
  feat(p10): implement subsystem 2 tag semantics, 5-axis sentiment radar and prestige paradox explorer
  ```
- **Tệp tạo mới:**
  - `src/10_web_dashboard/subsystem2_tag_prestige.py`
- **Nội dung công việc chi tiết:**
  1. **Khai phá Đám mây Từ khóa Ngữ nghĩa & Cụm Chủ đề BERTopic (P05 Integration):**
     - Cho phép tra cứu bất kỳ bộ phim nào trong tập corpus P05/Gold hoặc chọn nhanh kịch bản đối chứng (*"Inception (2010)"*, *"Avatar (2009)"*, *"The Godfather (1972)"*, *"Transformers (2007)"*, *"Parasite (2019)"*).
     - Hiển thị **Biểu đồ Treemap / Bubble Đám mây Nhãn Chuẩn hóa (Canonical Tag Cloud)** từ `movie_tag_counts.parquet` & `user_tags`, phân màu theo sắc thái cảm xúc (`Positive` — Vàng/Xanh, `Neutral` — Xám, `Negative` — Đỏ Rượu) cùng chủ đề BERTopic được gán.
  2. **Biểu đồ Radar 5 Khía cạnh Cảm xúc Điện ảnh (5-Axis Aspect Sentiment Radar — Kịch bản Live Demo 2):**
     - Phân tích và tổng hợp điểm sắc thái nhãn khán giả của bộ phim trên **05 trục đánh giá cốt lõi**:
       1. *Kịch bản & Chiều sâu Tâm lý (Storyline & Mind-Bending Depth)*
       2. *Kỹ xảo Hình ảnh & Thiết kế (Visual Effects & Cinematography)*
       3. *Diễn xuất & Chỉ đạo Đạo diễn (Acting & Direction)*
       4. *Âm nhạc & Không khí Điện ảnh (Soundtrack & Atmosphere)*
       5. *Tính Giải trí & Nhịp điệu (Pacing & Entertainment Value)*
     - Vẽ biểu đồ **Plotly Polar Radar (`go.Scatterpolar`)** so sánh trực diện cấu hình cảm xúc của phim đang chọn với mức trung bình toàn ngành hoặc với một bộ phim đối chiếu (minh họa sắc nét Kịch bản 2: phim có kỹ xảo đạt $>90\%$ tích cực nhưng cốt truyện gây tranh cãi).
  3. **Đối soát Tam giác Danh tiếng: Đại chúng (IMDb) vs. Hàn lâm (Metascore) vs. Tượng vàng Oscar & CPI:**
     - Xây dựng biểu đồ **Quadrant Scatter & Multi-Gauge Comparison** từ `movie_prestige.parquet` (P05) và `p03_analysis_table.parquet` (P03):
       - Hiển thị rõ điểm đại chúng IMDb (quy chuẩn thang 100), điểm phê bình hàn lâm Metascore, chỉ số uy tín tổng hợp `prestige_index` (CPI), số giải Oscar chiến thắng / đề cử và trạng thái bằng chứng `has_award_evidence` / `oscar_source_conflict`.
       - Làm nổi bật 4 vùng phân hóa thị hiếu: *(1) Kiệt tác Đồng thuận (High IMDb – High Metascore)*, *(2) Bom tấn Đại chúng / Phê bình Khắt khe (High IMDb/Box Office – Low Metascore)*, *(3) Phim Nghệ thuật Kén khách (High Metascore – Lower Mainstream)*, và *(4) Tác phẩm Kém hấp dẫn*.
- **Tiêu chí nghiệm thu Commit 3:**
  - Thực hiện trọn vẹn **Kịch bản Live Demo 2**; tuân thủ tuyệt đối Data Contract của P05 (hiển thị minh bạch trạng thái `has_award_evidence`, không gán điểm 0 giả tạo cho các phim thiếu bằng chứng giải thưởng).

---

### 🔹 COMMIT 4: Phân hệ 3 (Mô phỏng Phòng vé cho Nhà sản xuất) & Phân hệ 4 (Khám phá Lịch sử & Vũ trụ Điện ảnh)
- **Commit Message:**
  ```text
  feat(p10): implement subsystem 3 box office studio simulator and subsystem 4 franchise & benchmarks explorer
  ```
- **Tệp tạo mới:**
  - `src/10_web_dashboard/subsystem3_box_office_simulator.py`
  - `src/10_web_dashboard/subsystem4_benchmarks_franchise.py`
- **Nội dung công việc chi tiết:**
  1. **Phân hệ 3 — Box Office Predictor & Studio Decision Simulator (`subsystem3_box_office_simulator.py` — Kịch bản Live Demo 3):**
     - **Bảng điều khiển Dự án Phim Mới (Studio Greenlight Controls):**
       - Thanh trượt **Kinh phí sản xuất (`Production Budget USD`):** từ $\$1\text{M}$ đến $\$350\text{M}$ (kèm nút chọn nhanh Kịch bản 3: *Khoa học viễn tưởng, Kinh phí $\$150\text{M}$, Đạo diễn hạng A, Phát hành Tháng 7*).
       - Tùy chọn **Thể loại chính (`Primary Genre`)**, **Chỉ số Quyền lực Đạo diễn (`Director Power`)**, **Sức hút Ngôi sao (`Star Power`)**, **Tháng phát hành (`Release Month 1–12`)**, **Thuộc Chuỗi thương hiệu (`Is Franchise / Sequel`)**, và **Thời lượng dự kiến (`Runtime`)**.
     - **Đầu ra Dự báo Học máy & Phân tích Rủi ro Đầu tư:**
       - Tính toán tức thời bằng mô hình GBDT: **Doanh thu phòng vé toàn cầu ước tính (USD)**, **Tỷ suất sinh lời $\text{ROI} = \frac{\text{Revenue} - \text{Budget}}{\text{Budget}} \times 100\%$**, **Xác suất Hòa vốn ($\text{Revenue} \ge 2.0 \times \text{Budget}$)** và **Xác suất Bom tấn ($\text{Blockbuster Probability}$)**.
       - Vẽ **Biểu đồ Đồng hồ Đo Xác suất Bom tấn (`Plotly Indicator Gauge`)**, **Biểu đồ Giải thích Đóng góp Doanh thu TreeSHAP** (chỉ rõ ngân sách, mùa phát hành, thương hiệu và ngôi sao đóng góp bao nhiêu triệu USD) và **Đường cong Độ nhạy Ngân sách – Doanh thu – ROI (Budget Response & Seasonal Heatmap)** minh chứng Insight 1 và Insight 4.
  2. **Phân hệ 4 — Cinematic Benchmarks & Franchise Explorer (`subsystem4_benchmarks_franchise.py`):**
     - **Khám phá 4 Bảng Vàng Lịch sử Điện ảnh (Wikipedia Curated Benchmarks):**
       - Tab 4.1: *Top 50 Phim Doanh thu Cao nhất Mọi thời đại* & *Top 50 Phim Hoạt hình Ăn khách nhất*.
       - Tab 4.2: *Bảng xếp hạng 100 Tác phẩm Vĩ đại nhất Viện Phim Mỹ (AFI Top 100)* & *Hồ sơ 1.408 Tác phẩm Đoạt giải / Đề cử Oscar*.
     - **Đồ thị Mạng lưới 20 Vũ trụ Điện ảnh & Động học Mệt mỏi Thương hiệu (Franchise Fatigue — P08 & Insight 2):**
       - Vẽ **Đồ thị Mạng lưới Tương tác (`Interactive Franchise & Co-Watching Network Graph`)** của 20 vũ trụ điện ảnh lớn (MCU, Star Wars, Harry Potter, Spider-Man, James Bond, Fast & Furious, Toy Story...) với kích thước nút tỷ lệ theo doanh thu toàn cầu và cạnh biểu diễn lộ trình xem kèm có Lift cao.
       - Vẽ **Biểu đồ Quỹ đạo Doanh thu & Suy giảm Thương hiệu qua các Phần phim (`Sequel Decay Trajectory`)** minh họa trực quan hiện tượng *Franchise Fatigue* (Insight 2).
- **Tiêu chí nghiệm thu Commit 4:**
  - Kịch bản Live Demo 3 hoạt động mượt mà với phản hồi thời gian thực $<50\text{ ms}$ khi kéo thanh trượt; toàn bộ 4 danh mục chuẩn lịch sử điện ảnh và 20 vũ trụ điện ảnh hiển thị đầy đủ, chính xác từ kho Parquet Silver/Gold.

---

### 🔹 COMMIT 5: Hợp nhất Ứng dụng Chính `app.py`, Chế độ Storytelling 3 Hồi, Bộ 05 Biểu đồ 300 DPI & Kiểm thử Tự động
- **Commit Message:**
  ```text
  feat(p10): assemble main Streamlit platform, 3-act storytelling walkthrough, figures and test suite
  ```
- **Tệp tạo mới:**
  - `src/10_web_dashboard/storytelling_mode.py`
  - `src/10_web_dashboard/app.py`
  - `src/10_web_dashboard/visualizations.py`
  - `src/10_web_dashboard/run_pipeline.py`
  - `tests/test_10_web_dashboard/__init__.py`
  - `tests/test_10_web_dashboard/test_p10_web_dashboard.py`
- **Nội dung công việc chi tiết:**
  1. **Chế độ Trình chiếu Storytelling 3 Hồi (`storytelling_mode.py`):**
     - Thiết kế bảng điều hướng thuyết trình tương tác bám sát cấu trúc kịch tính 3 hồi (15 phút — mỗi thành viên 1.5 phút) theo [`KeHoach_BTL_IT4930_Nhom.tex`](file:///D:/Hust/Junior_year/First_semester/IT4930/KeHoach_BTL_IT4930_Nhom.tex#L352-L358):
       - **Hồi 1 — Khởi Nguồn & Nỗi Niềm Điện Ảnh (3 phút | P01, P02, P03):** Trực quan hóa quy mô hồ dữ liệu 49.5M bản ghi, hợp đồng chất lượng Pandera 239 checks, quy luật lũy thừa Pareto 80/20 (Top 5% phim chiếm >62% doanh thu) và 4 Insight nghiệp vụ cốt lõi.
       - **Hồi 2 — Hành Trình Đột Phá Khoa Học Dữ Liệu (8 phút | P04, P05, P06, P07, P08, P09):** Sơ đồ kiến trúc DAG khép kín và bảng tổng hợp thành tựu thực nghiệm của các mô hình: Hồi quy phòng vé GBDT (P04), BERTopic & CPI Giải thưởng (P05), Sentence-BERT 384-d (P06), Funk-SVD 32M ratings (P07), FP-Growth Franchise (P08) và Two-Stage Hybrid RecSys + TreeSHAP (P09 đạt $\text{HR@10}=87.5\%$).
       - **Hồi 3 — Tri Thức Khai Phóng & Quyết Định Tương Tác (4 phút | P10):** Điểm nhấn tổng kết và nút chuyển nhanh sang 3 kịch bản Live Demo trực tiếp.
  2. **Ứng dụng Điều hành Trung tâm (`src/10_web_dashboard/app.py`):**
     - Thiết kế giao diện chuẩn `st.set_page_config(layout="wide")` với Sidebar điều khiển trung tâm (Hiển thị trạng thái **100% Offline Ready**, số lượng bản ghi Lakehouse, bộ chọn nhanh 3 Kịch bản Bảo vệ của Giảng viên, và chuyển đổi giữa **4 Phân hệ Điều hành** + **Chế độ Storytelling 3 Hồi**).
  3. **Xuất Bộ 05 Biểu đồ Học thuật 300 DPI (`visualizations.py` & `run_pipeline.py`):**
     Xuất tự động 05 cặp biểu đồ tĩnh sắc nét **PNG (300 DPI) + PDF vector** vào `docs/10_p10/figures/` và lưu báo cáo kiểm định hệ thống tại `src/10_web_dashboard/artifacts/p10_platform_audit.json`:
     - `fig01_platform_4_subsystems_architecture.{png,pdf}`: Sơ đồ kiến trúc tích hợp toàn diện 10 phân hệ (P01–P10) và độ trễ phản hồi thực tế của 4 phân hệ điều hành trên Streamlit.
     - `fig02_storytelling_3_act_insights_synthesis.{png,pdf}`: Bảng tổng hợp trực quan 4 Insight cốt lõi theo quy chuẩn Wilke & Knaflic (Power-Law Pareto, Kinh phí vs. ROI, Mệt mỏi thương hiệu, Mùa vụ phát hành).
     - `fig03_tag_sentiment_radar_prestige_paradox.{png,pdf}`: Biểu đồ Radar 5 trục cảm xúc kết hợp đối soát tam giác IMDb – Metascore – Oscar/CPI (minh họa Kịch bản 2).
     - `fig04_studio_simulator_response_surface.{png,pdf}`: Mặt phẳng đáp ứng doanh thu & xác suất bom tấn theo Kinh phí, Mùa phát hành và Quyền lực Ngôi sao (minh họa Kịch bản 3).
     - `fig05_franchise_network_and_benchmarks.{png,pdf}`: Toàn cảnh 20 vũ trụ điện ảnh lớn, quỹ đạo suy giảm phần tiếp theo và đối sánh AFI Top 100 / Oscar.
  4. **Bộ Kiểm thử Tự động Toàn diện (`test_p10_web_dashboard.py`):**
     - Viết $\ge 25$ ca kiểm thử tự động bao phủ:
       - Kiểm thử `PlatformDataGateway` hoạt động 100% độc lập không phụ thuộc đường dẫn cứng của file `.duckdb`.
       - Kiểm thử `poster_renderer` sinh SVG Base64 URI hợp lệ khi offline.
       - Kiểm thử đầy đủ logic tính toán và hàm sinh biểu đồ Plotly của cả 4 phân hệ (Phân hệ 1 RecSys & SHAP, Phân hệ 2 Tag Radar & CPI, Phân hệ 3 Studio Simulator, Phân hệ 4 Benchmarks & Franchise) và Chế độ Storytelling 3 Hồi.
       - Kiểm thử **Smoke Test giao diện Streamlit** (nạp và thực thi luồng điều phối chính không phát sinh ngoại lệ, đảm bảo thời gian phản hồi mỗi tác vụ $<1\text{ giây}$).
- **Tiêu chí nghiệm thu Commit 5:**
  - `pytest tests/test_10_web_dashboard -v` đạt **100% PASSED**; lệnh `python -m src.10_web_dashboard.run_pipeline` xuất đủ 5 cặp hình PNG/PDF 300 DPI và `p10_platform_audit.json`; lệnh `streamlit run src/10_web_dashboard/app.py` khởi chạy trơn tru 100% Offline.

---

### 🔹 COMMIT 6: Tài liệu Bàn giao, Kịch bản Thuyết trình 3 Hồi 15 Phút & Chương Báo cáo Học thuật LaTeX
- **Commit Message:**
  ```text
  docs(p10): write academic report section, 3-act presentation script and handoff documentation
  ```
- **Tệp tạo mới / cập nhật:**
  - `docs/10_p10/README.md` (Hướng dẫn vận hành Web Platform Offline, kịch bản Live Demo 3 tình huống và kịch bản thuyết trình 15 phút chia đều 1.5 phút/người)
  - `docs/10_p10/p10_report_section.tex` (Chương báo cáo học thuật LaTeX cho P10)
  - `README.md` (Hoàn thiện bảng điều phối trung tâm cho toàn bộ 10 mảng P01–P10)
- **Nội dung công việc chi tiết:**
  - Biên soạn `docs/10_p10/README.md` trình bày chi tiết cách khởi chạy ứng dụng 1-Click, danh mục kiểm tra trước giờ bảo vệ (*Pre-Defense Offline Checklist*), kịch bản lời thoại 3 hồi 15 phút (1.5 phút $\times$ 10 thành viên) và bộ câu trả lời mẫu cho các câu hỏi vấn đáp của TS. Nguyễn Văn Sơn.
  - Biên soạn `docs/10_p10/p10_report_section.tex` trình bày cơ sở lý thuyết thiết kế Hệ hỗ trợ ra quyết định (DSS), nguyên lý trực quan hóa khoa học của Wilke & Knaflic (*Data-Ink Ratio*, bảng màu ngữ nghĩa), kiến trúc tích hợp 4 phân hệ điều hành trên Streamlit và phân tích 5 biểu đồ tổng kết.
- **Tiêu chí nghiệm thu Commit 6:**
  - Tài liệu và mã LaTeX đồng bộ tuyệt đối với số liệu thực nghiệm trong `p10_platform_audit.json`, sẵn sàng 100% cho buổi bảo vệ đồ án.

---

## 4. BẢNG TỔNG HỢP LỘ TRÌNH THỰC THI NHANH

| Thứ tự | Commit Message | Nhóm tệp chính | Mục tiêu cốt lõi |
| :---: | :--- | :--- | :--- |
| **1** | `feat(p10): build offline-first data gateway, dynamic SVG poster renderer and SOICT cinema theme` | `theme_config.py`, `poster_renderer.py`, `data_gateway.py` | Cổng dữ liệu DuckDB Parquet 100% Offline, sinh SVG Poster không vỡ ảnh và bảng màu chuẩn Wilke & Knaflic (`#102C57`, `#D4AF37`, `#B42828`). |
| **2** | `feat(p10): implement subsystem 1 smart movie discovery and TreeSHAP explainable recommender` | `subsystem1_recommender.py` | Phân hệ 1 (Live Demo 1): Tìm kiếm phim, gợi ý Top-K kèm poster và biểu đồ thác nước TreeSHAP giải thích nguyên nhân gợi ý. |
| **3** | `feat(p10): implement subsystem 2 tag semantics, 5-axis sentiment radar and prestige paradox explorer` | `subsystem2_tag_prestige.py` | Phân hệ 2 (Live Demo 2): Đám mây từ khóa P05, biểu đồ Radar 5 trục cảm xúc (Kịch bản vs. Kỹ xảo) và đối soát IMDb – Metascore – Oscar/CPI. |
| **4** | `feat(p10): implement subsystem 3 box office studio simulator and subsystem 4 franchise & benchmarks explorer` | `subsystem3_box_office_simulator.py`, `subsystem4_benchmarks_franchise.py` | Phân hệ 3 (Live Demo 3: Mô phỏng doanh thu, ROI, xác suất bom tấn) & Phân hệ 4 (AFI 100, Top 50 doanh thu/hoạt hình, 1.408 phim Oscar, mạng lưới 20 Franchise). |
| **5** | `feat(p10): assemble main Streamlit platform, 3-act storytelling walkthrough, figures and test suite` | `app.py`, `storytelling_mode.py`, `visualizations.py`, `run_pipeline.py`, `tests/` | Hợp nhất ứng dụng Streamlit đa phân hệ, chế độ thuyết trình 3 hồi, xuất 05 biểu đồ 300 DPI và vượt qua $\ge 25$ ca kiểm thử tự động. |
| **6** | `docs(p10): write academic report section, 3-act presentation script and handoff documentation` | `docs/10_p10/README.md`, `p10_report_section.tex`, `README.md` | Hoàn thiện cẩm nang vận hành Offline, kịch bản bảo vệ 15 phút và chương báo cáo LaTeX. |
