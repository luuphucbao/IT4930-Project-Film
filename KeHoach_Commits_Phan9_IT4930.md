# KẾ HOẠCH CHỈNH SỬA & LỘ TRÌNH COMMIT — PHẦN 9 (P09: TWO-STAGE HYBRID RECSYS & EXPLAINABLE AI)

- **Học phần:** IT4930 — Nhập môn Khoa học Dữ liệu
- **Phân hệ:** Phần 9 (`src/09_hybrid_recommender/`, `tests/test_09_hybrid_recommender/`, `docs/09_p09/`)
- **Chuyên đề kỹ thuật:** Hệ Thống Gợi Ý Phim Lai Ghép Hai Tầng Hoàn Chỉnh, Chiến Lược Dự Phòng Khởi Động Lạnh & Trí Tuệ Nhân Tạo Giải Thích Được Bằng TreeSHAP (*Two-Stage Hybrid Movie Recommender Pipeline, Multi-Tier Cold-Start Fallback Strategy & Dual Explainable AI via TreeSHAP Feature Attribution*)
- **Người phụ trách:** Thành viên 9 (Triệu Thanh Tùng)
- **Nhánh kiểm tra hiện tại:** `main` (chưa có mã nguồn `src/09_hybrid_recommender/`, cần khởi tạo từ đầu theo đúng chuẩn kiến trúc P03–P08)
- **Nhánh phát triển đề xuất:** `feature/p09-hybrid-recommender`

---

## 1. ĐÁNH GIÁ HIỆN TRẠNG & KHOẢNG TRỐNG KỸ THUẬT (GAP ANALYSIS)

Đối chiếu yêu cầu của **Mảng chuyên môn 9 (Module 9)** trong [`KeHoach_BTL_IT4930_Nhom.tex`](file:///D:/Hust/Junior_year/First_semester/IT4930/KeHoach_BTL_IT4930_Nhom.tex) (dòng 153–157, 174, 210, 240, 389, 404–407, 419, 466, 687–706) với hiện trạng kho mã nguồn và các gói bàn giao thượng nguồn (P01–P08) cho thấy:

### 1.1. Hiện trạng các gói bàn giao thượng nguồn (Upstream Deliverables Ready for P09)
1. **Hạ tầng dữ liệu Gold & Silver (P01–P03):**
   - `data/03_gold/dim_movie.parquet` ($95.181$ phim canonical `movie_key`), `data/03_gold/fact_movie_ratings.parquet` ($84.432$ phim có `weighted_rating` Bayesian $m=116$), `data/03_gold/bridge_movie_genre.parquet` + `dim_genre.parquet`.
   - `data/02_silver/silver_tmdb_clean.parquet` (đạo diễn, dàn diễn viên, `belongs_to_collection`), `silver_oscar_clean.parquet`, `silver_afi_top100.parquet`, `silver_wikipedia_animated.parquet`.
2. **Mô hình cây dự báo doanh thu & quyền lực ngôi sao (P04 — nhánh `feature/p04-box-office-prediction`):**
   - Lớp `BoxOfficePredictor` trong `src/04_box_office_prediction/predict.py` đã xuất phương thức `get_tree_explainer_bundle(task="regression" | "classification")` trả về mô hình GBDT (`LightGBM`/`XGBoost`/`CatBoost`) kèm ma trận nền `X_background` và bảng đặc trưng `movie_features_snapshot.parquet` phục vụ trực tiếp cho nhánh giải thích doanh thu phòng vé của P09.
3. **Ngữ nghĩa Tag, Cảm xúc & Chỉ số Uy tín Giải thưởng CPI (P05 — `deliveries/p05/p05-release-01-team.zip`):**
   - `semantic/movie_embeddings.npy` ($5.000 \times 384$, chuẩn hóa L2) và `semantic/embedding_order.parquet` (khóa theo `document_id` là **MovieLens ID**, không phải `movie_key` hay `tmdb_id`).
   - `semantic/bertopic_assignments.parquet` ($34$ chủ đề BERTopic) và `prestige/movie_prestige.parquet` ($2.594$ bản ghi OMDb gồm `prestige_index`, `has_award_evidence`, `score_status`, `oscar_source_conflict`; trong đó $444$ phim có điểm và $2.150$ phim `NULL` evidence).
4. **Truy hồi Ngữ nghĩa Cốt truyện Sentence-BERT (P06 — `src/06_semantic_search/`):**
   - Lớp `SemanticMovieRetriever` (bí danh `SemanticSearchEngine`) quản lý `movie_corpus.parquet` và `movie_embeddings.npy` ($10.795 \times 384$, chuẩn hóa L2, khóa theo `movie_key` canonical, phạm vi 1920–2026).
   - Cung cấp API `search_text(query, top_k)`, `search_similar_to_movie(title, release_year, top_k)` và `index.score_candidates(query_vec, candidate_keys)` với độ trễ nhân ma trận $<0,5\text{ ms}$.
5. **Lọc Cộng tác Ma trận Nhân tử Hóa Funk-SVD (P07 — `src/07_collaborative_svd/`):**
   - Lớp `SVDMovieRecommender` trong `src/07_collaborative_svd/model.py` huấn luyện Bias-aware Funk-SVD ($\mu + b_u + b_i + \mathbf{p}_u^\top \mathbf{q}_i$, $k=64$ nhân tử ẩn) trên $31.995.478$ lượt chấm điểm ánh xạ qua `movie_key`, cung cấp `predict(user_id, movie_id)` và `recommend_for_user(...)`.
6. **Luật Kết hợp Đồng Thưởng Thức & Chuỗi Thương Hiệu (P08 — nhánh `feature/p08-association-franchise`):**
   - Lớp `CowatchFranchiseEngine` trong `src/08_association_franchise/recommender_bridge.py` cung cấp `recommend_cowatched(seed_movie_key, top_k)` và `score_candidate_pairs_for_p09(seed_movie_key, candidate_movie_keys)` trả về `DataFrame` gồm `[movie_key, cowatch_lift_max, cowatch_conf_max, cowatch_kulc_max, same_franchise_bonus, p08_cowatch_score]`.

### 1.2. Bảng 07 khoảng trống kỹ thuật & cạm bẫy tích hợp cần giải quyết (G1–G7)

| Mã lỗi | Hạng mục trong Kế hoạch (`.tex`) | Hiện trạng & Cạm bẫy tích hợp thực tế | Giải pháp kỹ thuật bắt buộc trong P09 |
| :--- | :--- | :--- | :--- |
| **G1** | **Bất đối xứng định danh & độ phủ giữa P05, P06, P07, P08** | - P06 phủ **$10.795$ phim** theo `movie_key`.<br>- P05 `movie_embeddings.npy` phủ **$5.000$ phim** nhưng định danh bằng `document_id` (**MovieLens ID**), trong khi `movie_prestige.parquet` nối theo `tmdb_id`/`movie_key` và có tới $2.150/2.594$ dòng `prestige_index = NULL`.<br>- P07/P08 phủ tập phim lịch sử MovieLens ($\le 2023$), còn các phim TMDB 2024–2026 chỉ có mặt ở P06. | Xây dựng module **`corpus_bridge.py`** thống nhất toàn bộ về khóa chính `movie_key`:<br>1. Ánh xạ chuẩn xác `document_id` (MovieLens ID) của P05 sang `movie_key` qua cầu nối Gold mà không nối nhầm sang `tmdb_id`.<br>2. Giữ nguyên `prestige_index` bị khuyết kèm cờ nhị phân `has_award_evidence` và đặc trưng `cpi_imputed_flag` (tuyệt đối tuân thủ Data Contract P05: không `fillna(0)` hay `fillna(10)` làm méo phân phối).<br>3. Hợp nhất kho siêu dữ liệu đa nguồn cho mọi `movie_key` (đạo diễn, diễn viên, thể loại, năm, Bayesian rating, P05 topic/tag, P06 vector, P08 franchise). |
| **G2** | **Stage 1 — Multi-Source Candidate Retrieval (Truy hồi ứng viên đa nguồn)** | Nếu Stage 1 chỉ gọi P06 (`SemanticMovieRetriever`), các phim không nằm trong $10.795$ phim của P06 sẽ không thể làm phim mồi (*seed movie*) hoặc ứng viên; ngược lại nếu chỉ gọi P07/P08 sẽ bỏ sót phim mới 2024–2026 và truy vấn ngôn ngữ tự nhiên. | Thiết kế bộ truy hồi đa luồng **`candidate_retrieval.py`** thu thập ứng viên $\mathcal{C}(u, s)$ quy mô $M \in [50, 100]$ phim từ 4 kênh song song:<br>1. **Kênh Ngữ nghĩa Cốt truyện (P06):** Top-$K_1$ từ `SemanticMovieRetriever` ($10.795$ phim).<br>2. **Kênh Ngữ nghĩa Tag Cộng đồng (P05):** Top-$K_2$ từ Cosine trên `p05/movie_embeddings.npy` ($5.000$ phim).<br>3. **Kênh Đồng thưởng thức & Franchise (P08):** Top-$K_3$ từ `CowatchFranchiseEngine.recommend_cowatched`.<br>4. **Kênh Cộng tác & Siêu dữ liệu (P07 + Metadata):** Top-$K_4$ từ SVD user preference hoặc phim cùng đạo diễn/thể loại có `weighted_rating` cao. |
| **G3** | **Cơ chế tự chủ khi thiếu file nhị phân lớn hoặc khác nhánh Git** | File `svd_model.npz` của P07 bị `.gitignore` (nằm trên Google Drive hoặc cần chạy lại `run_all.py`), gói `p05-release-01-team.zip` nằm ở dạng nén trong `deliveries/p05/`, và mã P04/P08 có thể đang ở nhánh độc lập trước khi merge. | Thiết kế **Adapter nạp dữ liệu tự phục hồi (Self-Healing Artifact Loader)** trong `corpus_bridge.py`:<br>- Tự động giải nén an toàn `deliveries/p05/p05-release-01-team.zip` vào bộ đệm nếu thư mục giải nén chưa tồn tại.<br>- Nếu `svd_model.npz` chưa có sẵn, tự động huấn luyện nhanh mô hình Funk-SVD/TruncatedSVD gọn nhẹ (`k=32` nhân tử ẩn trên tập tương tác cốt lõi trong $<8$ giây) và lưu cache để P09 & bộ test hoạt động 100% độc lập.<br>- Kèm cơ chế gọi trực tiếp P04/P08 nếu có mặt hoặc tính toán dự phòng chuẩn xác từ Parquet Gold/Silver. |
| **G4** | **Stage 2 — GBDT Meta-Ranker tương thích gốc với `shap.TreeExplainer`** | Nếu Stage 2 chỉ dùng tổ hợp tuyến tính cố định $\alpha \cdot \text{Cosine} + \beta \cdot \text{SVD}$, việc gọi `shap.TreeExplainer` sẽ không khả thi (hoặc suy biến tầm thường), đánh mất khả năng phát hiện tương tác phi tuyến (ví dụ: *cùng đạo diễn Christopher Nolan + đồng thưởng thức Lift cao + điểm cốt truyện cao*). | Xây dựng **`hybrid_ranker.py`** trích xuất vector **14 đặc trưng lai ghép giải thích được** cho mỗi cặp $(u, s, i)$ và huấn luyện mô hình cây **LightGBM / GradientBoosting Meta-Ranker** kết hợp hàm điểm lai ghép có kiểm soát.<br>- Mô hình cây học trọng số phi tuyến và tương tác đặc trưng thực tế từ dữ liệu đánh giá giữ lại (*temporal/user holdout*), cho phép `shap.TreeExplainer` trích xuất giá trị Shapley chính xác tuyệt đối trong $<15\text{ ms}$. |
| **G5** | **Chiến lược Dự phòng Khởi động Lạnh 3 Tầng (3-Tier Cold-Start Fallback)** | Kịch bản Persona 1 trên Web P10: người dùng mới tinh (không có `user_id`) gõ tên phim kinh điển (*Inception*, *Interstellar*, *The Godfather*, *Spirited Away*) hoặc mô tả tự do; hoặc người dùng cũ chọn phim mới phát hành năm 2025–2026 chưa có rating MovieLens. | Xây dựng **`cold_start.py`** vận hành máy trạng thái **3 chế độ (3-Mode Fallback Router)**:<br>- **Chế độ 1 (`WARM_HYBRID`):** Có cả `user_id` trong tập huấn luyện và `seed_movie_key` $\to$ kích hoạt đầy đủ 4 nhóm tín hiệu (P06/P05 Content + P07 SVD + P08 Co-Watch/Franchise + Prestige/Quality).<br>- **Chế độ 2 (`COLD_USER_ITEM_SEED`):** Người dùng mới chọn phim mồi hoặc nhập truy vấn văn bản $\to$ điều phối sang Content (P06 + P05) + Co-Watching/Franchise (P08) + Director/Cast/Genre Affinity + Bayesian/CPI Prestige.<br>- **Chế độ 3 (`COLD_ITEM_NEW_RELEASE`):** Phim ứng viên/phim mồi mới phát hành (chưa có lịch sử P07/P08) $\to$ dựa vào P06 Semantic Embedding + Đạo diễn/Diễn viên/Thể loại + P04 Pre-release Prestige. |
| **G6** | **Hệ thống Giải thích Kép (Dual TreeSHAP XAI: RecSys + Box Office)** | Kế hoạch nhóm (dòng 240, 407, 466, 694, 699–700) yêu cầu P09 vừa giải thích **tại sao bộ phim được gợi ý** (RecSys XAI: đóng góp `%` của cốt truyện, đạo diễn, thể loại, SVD, đồng thưởng thức, giải thưởng), vừa cung cấp **Engine giải thích doanh thu phòng vé** (Box Office XAI kết nối P04). | Xây dựng **`shap_explainer.py`** cung cấp `DualTreeSHAPExplainer`:<br>1. `explain_recommendation(seed_movie_key, candidate_movie_key, user_id)`: Trả về bảng phân rã Shapley $\phi_j$, tỷ trọng đóng góp phần trăm `%`, câu giải thích ngôn ngữ tự nhiên tiếng Việt/tiếng Anh (ví dụ: *"Đề xuất vì 38% tương đồng cốt truyện Sci-Fi, 27% khán giả thường xem cùng (Lift=4.2x), 21% cùng đạo diễn Christopher Nolan..."*) và biểu đồ SHAP Waterfall / Bar.<br>2. `explain_box_office(movie_key_or_features)`: Tiêu thụ bundle mô hình cây từ P04 (hoặc surrogate GBDT chuẩn hóa) để xuất phân rã SHAP doanh thu & xác suất bom tấn. |
| **G7** | **Đánh giá Thực nghiệm Đối sánh Đa tầng & Trực quan hóa 300 DPI** | Cần chứng minh bằng số liệu thực nghiệm (trên tập kiểm thử chia tách hợp lệ) rằng **Two-Stage Hybrid + GBDT Reranker (P09)** vượt trội hơn các mô hình đơn lẻ (Popularity, Pure P06 Content, Pure P07 SVD, Pure P08 Association) trên cả độ chính xác lẫn độ đa dạng. | Xây dựng **`evaluation.py`** và **`visualizations.py`**:<br>- Đo lường bộ 7 chỉ số: `HR@10`, `NDCG@10`, `Precision@10`, `Recall@10`, `MRR@10`, `Catalog Coverage (%)`, và `Intra-List Diversity (ILD)`.<br>- Sinh tự động 05 biểu đồ học thuật chuẩn 300 DPI (PNG + PDF + HTML tương tác) phục vụ chương báo cáo LaTeX và giao diện P10. |

---

## 2. LỘ TRÌNH 6 COMMIT NGUYÊN TỬ (ATOMIC COMMITS PLAN)

Để quá trình phát triển phân hệ P09 mạch lạc, kiểm soát chặt chẽ độ trễ thời gian thực ($<45\text{ ms}$ cho gợi ý và $<15\text{ ms}$ cho giải thích TreeSHAP) và tương thích hoàn hảo với P10, công việc được chia thành **06 commit nguyên tử**:

1. **Commit 1 (`feat(p09): build unified cross-module corpus bridge and self-healing artifact loader`):** Xây dựng cấu hình trung tâm và cầu nối dữ liệu hợp nhất `corpus_bridge.py` kết nối P01–P03 (Gold/Silver), P04 (Prestige/Features), P05 (Tag Embeddings, BERTopic & CPI), P06 (Sentence-BERT Corpus), P07 (Funk-SVD) và P08 (Co-Watching & Franchise).
2. **Commit 2 (`feat(p09): implement stage-1 multi-channel candidate retrieval and 3-tier cold-start router`):** Xây dựng tầng truy hồi ứng viên đa nguồn `candidate_retrieval.py` (kết hợp P06 + P05 + P08 + P07/Metadata) và bộ định tuyến khởi động lạnh 3 chế độ `cold_start.py`.
3. **Commit 3 (`feat(p09): implement stage-2 hybrid feature engineering and GBDT meta-ranker`):** Xây dựng bộ trích xuất 14 đặc trưng lai ghép có ý nghĩa giải thích cao và huấn luyện mô hình xếp hạng **Stage-2 GBDT Meta-Ranker** trong `hybrid_ranker.py`.
4. **Commit 4 (`feat(p09): implement dual TreeSHAP explainability engine and real-time P10 service API`):** Xây dựng động cơ giải thích kép `shap_explainer.py` (`shap.TreeExplainer` cho cả RecSys XAI và Box Office XAI), bộ sinh lời giải thích ngôn ngữ tự nhiên và cổng dịch vụ `api.py` (`HybridMovieRecommenderAPI`) đáp ứng SLA $<45\text{ ms}$.
5. **Commit 5 (`feat(p09): add multi-baseline offline evaluation, 300-DPI publication figures and CLI pipeline`):** Xây dựng module đánh giá đối sánh 5 phương pháp (`evaluation.py`), xuất 05 biểu đồ học thuật 300 DPI (`visualizations.py`), kịch bản chạy tự động 1-click (`run_pipeline.py`) và bộ kiểm thử `tests/test_09_hybrid_recommender/`.
6. **Commit 6 (`docs(p09): write academic report section and P10 handoff documentation`):** Viết chương báo cáo học thuật LaTeX `docs/09_p09/p09_report_section.tex`, tài liệu bàn giao `docs/09_p09/README.md` và cập nhật bảng tiến độ tại `README.md` gốc.

---

## 3. ĐẶC TẢ CHI TIẾT TỪNG COMMIT

### 🔹 COMMIT 1: Cầu nối Dữ liệu Đa phân hệ & Bộ nạp Artifact Tự phục hồi (Unified Corpus Bridge)
- **Commit Message:**
  ```text
  feat(p09): build unified cross-module corpus bridge and self-healing artifact loader
  ```
- **Tệp tạo mới:**
  - `src/09_hybrid_recommender/__init__.py`
  - `src/09_hybrid_recommender/config.py`
  - `src/09_hybrid_recommender/corpus_bridge.py`
- **Nội dung công việc chi tiết:**
  1. **Thiết lập `config.py`:**
     - Định nghĩa hằng số đường dẫn tới toàn bộ kho Parquet Gold/Silver (`dim_movie.parquet`, `fact_movie_ratings.parquet`, `bridge_movie_genre.parquet`, `dim_genre.parquet`, `silver_tmdb_clean.parquet`, `silver_oscar_clean.parquet`, `silver_afi_top100.parquet`), gói bàn giao P05 (`deliveries/p05/p05-release-01-team.zip`), chỉ mục P06 (`src/06_semantic_search/artifacts/`), mô hình P07 (`src/07_collaborative_svd/artifacts/svd_model.npz`), và đồ thị P08 (`src/08_association_franchise/artifacts/`).
     - Định nghĩa cấu hình tham số truy hồi Stage 1 (`STAGE1_TOP_K = 60`), trọng số định tuyến khởi động lạnh, danh sách **14 đặc trưng Stage 2** (`HYBRID_FEATURE_COLUMNS`), và nhãn tiếng Việt thân thiện cho từng đặc trưng phục vụ hiển thị biểu đồ SHAP trên Web P10.
  2. **Chuẩn hóa định danh & hợp nhất siêu dữ liệu (`corpus_bridge.py`):**
     - Xây dựng lớp `UnifiedMovieCatalog` đọc `dim_movie.parquet` kết hợp `fact_movie_ratings.parquet`, `bridge_movie_genre.parquet` và `silver_tmdb_clean.parquet` tạo bảng tra cứu tốc độ cao $O(1)$ theo `movie_key` gồm: `title`, `release_year`, `genres_set`, `director_name`, `top_cast_set`, `collection_name`, `weighted_rating`, `rating_count`, `popularity`, `is_afi_top100`, `oscar_wins`.
     - **Tích hợp chuẩn xác gói P05 (`p05-release-01`):**
       - Tự động kiểm tra và giải nén `deliveries/p05/p05-release-01-team.zip` vào `src/09_hybrid_recommender/artifacts/p05_cache/` nếu chưa giải nén.
       - Ánh xạ `document_id` (MovieLens ID) trong `semantic/embedding_order.parquet` sang `movie_key` canonical thông qua bảng đối chiếu MovieLens–Gold; nạp ma trận `movie_embeddings.npy` ($5.000 \times 384$) và chủ đề `bertopic_assignments.parquet`.
       - Nối bảng `prestige/movie_prestige.parquet` theo `movie_key` / `tmdb_id` (kiểm tra tính duy nhất `one_to_one`), trích xuất `prestige_index`, `has_award_evidence`, `oscar_source_conflict`. Tuân thủ nghiêm ngặt quy ước của P05: tạo đặc trưng `cpi_score_clean` (chỉ lấy giá trị thực khi `has_award_evidence == True`, ngược lại gán giá trị trung vị trung tính của tập train kèm cờ nhị phân `has_cpi_evidence = 0/1` để mô hình cây phân nhánh chính xác).
     - **Adapter kết nối P06, P07, P08 & P04:**
       - Nạp `SemanticMovieRetriever` từ `src.06_semantic_search` bằng `importlib.import_module`.
       - Nạp `SVDMovieRecommender` từ `src.07_collaborative_svd.model`; nếu `svd_model.npz` chưa tồn tại trên máy cục bộ, tự động kích hoạt quy trình huấn luyện dự phòng gọn nhẹ (`build_or_load_svd_bridge`) trên bảng rating đã ánh xạ Gold và lưu tại `src/09_hybrid_recommender/artifacts/svd_fallback_model.npz`.
       - Nạp `CowatchFranchiseEngine` từ `src.08_association_franchise.recommender_bridge` (hoặc đọc trực tiếp từ `src/08_association_franchise/artifacts/` nếu chạy độc lập giữa các nhánh).
- **Tiêu chí nghiệm thu Commit 1:**
  - Nạp thành công bảng siêu dữ liệu hợp nhất cho $95.181$ phim trong $<2,5$ giây; ánh xạ chuẩn xác vector P06 ($10.795$ phim) và vector P05 ($5.000$ phim) về cùng hệ khóa `movie_key`.

---

### 🔹 COMMIT 2: Truy hồi Ứng viên Đa Kênh (Stage 1) & Bộ Định tuyến Khởi động Lạnh 3 Chế độ
- **Commit Message:**
  ```text
  feat(p09): implement stage-1 multi-channel candidate retrieval and 3-tier cold-start router
  ```
- **Tệp tạo mới:**
  - `src/09_hybrid_recommender/candidate_retrieval.py`
  - `src/09_hybrid_recommender/cold_start.py`
- **Nội dung công việc chi tiết:**
  1. **Tầng 1 — Truy hồi ứng viên đa kênh (`Stage1CandidateRetriever` trong `candidate_retrieval.py`):**
     - Với một yêu cầu gợi ý gồm bộ ba tùy chọn `(user_id, seed_movie_key, query_text)` và bộ lọc `(genre_filter, year_range, exclude_movie_keys)`, tầng Stage 1 thu thập tập ứng viên hợp nhất $\mathcal{C}$ quy mô $M = 60$ phim từ 4 nguồn bổ trợ lẫn nhau:
       $$\mathcal{C}(u, s, q) = \mathcal{C}_{\text{P06-SBERT}}(s, q) \;\cup\; \mathcal{C}_{\text{P05-Tag}}(s) \;\cup\; \mathcal{C}_{\text{P08-CoWatch}}(s) \;\cup\; \mathcal{C}_{\text{P07/Meta}}(u, s)$$
     - **Nguồn 1 — Truy hồi Ngữ nghĩa Cốt truyện P06 ($\mathcal{C}_{\text{P06-SBERT}}$, tối đa 35 phim):** Lấy các phim có độ tương đồng Cosine Sentence-BERT cao nhất với phim mồi $s$ hoặc câu truy vấn $q$.
     - **Nguồn 2 — Truy hồi Ngữ nghĩa Tag & Chủ đề P05 ($\mathcal{C}_{\text{P05-Tag}}$, tối đa 20 phim):** Lấy các phim có tích vô hướng vector tag P05 $\mathbf{e}_{s}^{\text{(P05)}} \cdot \mathbf{e}_{i}^{\text{(P05)}}$ cao nhất hoặc cùng cụm chủ đề BERTopic.
     - **Nguồn 3 — Truy hồi Đồng thưởng thức & Thương hiệu P08 ($\mathcal{C}_{\text{P08-CoWatch}}$, tối đa 20 phim):** Lấy các phim có `p08_cowatch_score` / `lift` cao nhất từ đồ thị luật kết hợp P08 và các phim thuộc cùng chuỗi thương hiệu (`same_franchise`).
     - **Nguồn 4 — Truy hồi Cộng tác & Đạo diễn/Thể loại ($\mathcal{C}_{\text{P07/Meta}}$, tối đa 20 phim):** Nếu `user_id` hợp lệ, lấy các phim có điểm dự báo SVD $\hat{r}_{ui}$ cao nhất; đồng thời bổ sung các phim cùng đạo diễn hoặc giao thoa thể loại có `weighted_rating` cao nhất (đảm bảo hoạt động mượt mà ngay cả khi phim mồi nằm ngoài tập $10.795$ phim của P06).
  2. **Bộ định tuyến Khởi động lạnh 3 tầng (`ColdStartRouter` trong `cold_start.py`):**
     - Phân loại tự động mọi yêu cầu đầu vào về 1 trong 3 chế độ vận hành rõ ràng:
       - `Mode 1 — WARM_USER_AND_SEED`: Người dùng đã có lịch sử đánh giá trong mô hình P07 ($\ge 5$ tương tác) và có phim mồi/truy vấn $\to$ Sử dụng toàn bộ vector đặc trưng 14 chiều (kích hoạt đầy đủ cả P07 SVD lẫn P06/P05/P08).
       - `Mode 2 — COLD_USER_WITH_SEED`: Người dùng mới hoàn toàn (`user_id=None` hoặc chưa có trong tập train — kịch bản mặc định trên giao diện tìm kiếm của P10) $\to$ Thay thế điểm cá nhân hóa $\hat{r}_{ui}$ của P07 bằng kỳ vọng tiên nghiệm theo phân vị chất lượng phim ($\mu + b_i$ kết hợp Bayesian `weighted_rating`), đồng thời tăng cường trọng số cho tương đồng nội dung P06/P05, đồng thưởng thức P08 và uy tín đạo diễn/giải thưởng.
       - `Mode 3 — COLD_NEW_RELEASE_ITEM`: Khi phim mồi hoặc ứng viên là phim mới phát hành giai đoạn 2024–2026 (chưa có mặt trong lịch sử rating MovieLens của P07/P08) $\to$ Tự động kích hoạt nhánh suy luận dựa trên nội dung P06 Sentence-BERT, độ tương thích đạo diễn/diễn viên/thể loại và chỉ số kỳ vọng tiền phát hành.
- **Tiêu chí nghiệm thu Commit 2:**
  - Truy hồi tập ứng viên $M=60$ phim hoàn tất trong $<15\text{ ms}$; đảm bảo trả về đủ $K$ ứng viên chất lượng cao cho cả 3 kịch bản: (1) Phim kinh điển (*Inception (2010)*, *Interstellar (2014)*, *The Godfather (1972)*), (2) Phim mới phát hành 2025–2026, và (3) Truy vấn văn bản tự do tiếng Anh/tiếng Việt.

---

### 🔹 COMMIT 3: Kỹ thuật Đặc trưng Lai ghép 14 Chiều & Mô hình Xếp hạng Stage-2 GBDT Meta-Ranker
- **Commit Message:**
  ```text
  feat(p09): implement stage-2 hybrid feature engineering and GBDT meta-ranker
  ```
- **Tệp tạo mới:**
  - `src/09_hybrid_recommender/hybrid_ranker.py`
- **Nội dung công việc chi tiết:**
  1. **Trích xuất Vector 14 Đặc trưng Lai ghép Giải thích được (`extract_candidate_features`):**
     Với mỗi cặp phim mồi / người dùng $(u, s)$ và phim ứng viên $i \in \mathcal{C}$, xây dựng vector đặc trưng $\mathbf{x}_{u,s,i} \in \mathbb{R}^{14}$ hội tụ đầy đủ trí tuệ của 6 phân hệ thượng nguồn:
     1. `p06_semantic_cosine`: Độ tương đồng Cosine cốt truyện & siêu dữ liệu Sentence-BERT từ P06 $\in [-1, 1]$.
     2. `p05_tag_cosine`: Độ tương đồng Cosine vector ngữ nghĩa tag cộng đồng từ P05 $\in [0, 1]$.
     3. `p05_same_bertopic`: Cờ nhị phân (hoặc điểm tương đồng) cùng chủ đề BERTopic trong P05 $\in \{0, 1\}$.
     4. `p07_svd_pred_norm`: Điểm dự báo lọc cộng tác Funk-SVD $\hat{r}_{ui}$ chuẩn hóa về $[0, 1]$ (hoặc item bias $\mu + b_i$ khi khởi động lạnh).
     5. `p07_user_item_affinity`: Tích vô hướng nhân tử ẩn $\mathbf{p}_u^\top \mathbf{q}_i$ (hoặc tương đồng vector nhân tử ẩn $\cos(\mathbf{q}_s, \mathbf{q}_i)$ giữa phim mồi $s$ và ứng viên $i$ trong không gian SVD 64 chiều!). *Lưu ý: Đặc trưng $\cos(\mathbf{q}_s, \mathbf{q}_i)$ cực kỳ giá trị vì khai thác được tri thức cộng tác của P07 ngay cả khi không truyền `user_id`!*
     6. `p08_cowatch_score`: Điểm kết hợp đồng thưởng thức tổng hợp từ P08 $\in [0, 1]$.
     7. `p08_cowatch_lift`: Chỉ số $\text{Lift}(s \Rightarrow i)$ từ luật kết hợp P08 (được cắt ngưỡng an toàn tại $[0, 15]$).
     8. `p08_same_franchise`: Cờ cùng chuỗi thương hiệu (`belongs_to_collection` / sequel prefix) từ P08 $\in [0, 1]$.
     9. `genre_jaccard`: Hệ số tương đồng Jaccard tập thể loại $\frac{|G_s \cap G_i|}{|G_s \cup G_i|} \in [0, 1]$.
     10. `same_director`: Cờ nhị phân cùng đạo diễn (`director_s == director_i`) $\in \{0, 1\}$.
     11. `cast_overlap_score`: Tỷ lệ giao thoa dàn diễn viên chính giữa $s$ và $i$ $\in [0, 1]$.
     12. `release_year_proximity`: Độ gần gũi thập niên phát hành $\exp\left(-\frac{|y_s - y_i|}{15}\right) \in (0, 1]$.
     13. `bayesian_rating_norm`: Điểm đánh giá trọng số Bayesian (`weighted_rating` từ Gold) chuẩn hóa về $[0, 1]$.
     14. `p05_cpi_prestige_norm`: Điểm uy tín giải thưởng tổng hợp từ `prestige_index` (P05 CPI) + giải Oscar + danh sách AFI Top 100 chuẩn hóa về $[0, 1]$.
  2. **Huấn luyện Mô hình Cây Xếp hạng Stage-2 (`Stage2GBDTRanker`):**
     - Xây dựng bộ tạo mẫu huấn luyện có giám sát từ dữ liệu tương tác giữ lại (*holdout positive co-ratings & negative sampling*): với người dùng $u$ đã yêu thích phim mồi $s$ ($r_{us} \ge 4.0$), nhãn mục tiêu $y_{u,s,i} \in [0, 1]$ phản ánh mức độ phù hợp thực nghiệm của ứng viên $i$ (kết hợp tương tác dương thực tế của người dùng, điểm đánh giá chuẩn hóa và mức độ đồng thuận cộng đồng).
     - Huấn luyện mô hình **Gradient Boosted Decision Trees (`lightgbm.LGBMRegressor` hoặc `sklearn.ensemble.GradientBoostingRegressor` tương thích 100% với `shap.TreeExplainer`)** với cấu hình kiểm soát độ sâu (`n_estimators=120, max_depth=5, learning_rate=0.05, subsample=0.85, random_state=42`).
     - Bổ sung cơ chế **Diversity-Aware Reranking (MMR — Maximal Marginal Relevance)** tùy chọn ở bước hậu xử lý để tránh việc Top-10 bị độc chiếm bởi 10 tập phim trong cùng một thương hiệu duy nhất:
       $$\text{MMR}(i) = \lambda \cdot \hat{S}_{\text{GBDT}}(u, s, i) - (1 - \lambda) \max_{j \in \mathcal{R}} \text{Sim}(i, j), \quad \lambda = 0.85$$
- **Tiêu chí nghiệm thu Commit 3:**
  - Ma trận đặc trưng 14 chiều không phát sinh bất kỳ giá trị `NaN` hay `Inf` nào; thời gian chấm điểm và xếp hạng lại 60 ứng viên bằng GBDT đạt $<5\text{ ms}$.

---

### 🔹 COMMIT 4: Động cơ Giải thích Kép TreeSHAP (RecSys + Box Office) & Dịch vụ Thời gian thực cho P10
- **Commit Message:**
  ```text
  feat(p09): implement dual TreeSHAP explainability engine and real-time P10 service API
  ```
- **Tệp tạo mới:**
  - `src/09_hybrid_recommender/shap_explainer.py`
  - `src/09_hybrid_recommender/api.py`
- **Nội dung công việc chi tiết:**
  1. **Động cơ Giải thích Kép bằng Lý thuyết Trò chơi Hợp tác (`DualTreeSHAPExplainer` trong `shap_explainer.py`):**
     - **Nhánh 1 — Giải thích Gợi ý Phim (`explain_recommendation`):**
       - Khởi tạo `shap.TreeExplainer(ranker.model, data=X_background)` trên mô hình cây Stage-2 GBDT.
       - Với mỗi bộ phim được gợi ý $i$, tính toán chính xác vector giá trị Shapley $\boldsymbol{\phi}(u, s, i) \in \mathbb{R}^{14}$ thỏa mãn tính chất cộng tính địa phương (*Local Accuracy*):
         $$\hat{f}(\mathbf{x}) = \phi_0 + \sum_{j=1}^{14} \phi_j$$
       - Gom nhóm 14 đặc trưng chi tiết thành **06 nhóm lý do trực quan** dễ hiểu cho người dùng cuối trên P10:
         1. *Tương đồng Cốt truyện & Ngữ nghĩa (Plot & Semantic Similarity — P06)*
         2. *Ngữ nghĩa Tag & Chủ đề Cộng đồng (Community Tags & Themes — P05)*
         3. *Sở thích Cộng tác & Khán giả Tương đồng (Collaborative SVD Affinity — P07)*
         4. *Thói quen Xem cùng & Chuỗi Thương hiệu (Co-Watching & Franchise — P08)*
         5. *Đạo diễn, Diễn viên & Thể loại (Director, Cast & Genre Match)*
         6. *Chất lượng Nghệ thuật & Giải thưởng (Bayesian Rating, Oscar & CPI Prestige — P05)*
       - Tính tỷ trọng đóng góp phần trăm:
         $$w_g = \frac{\max(0, \sum_{j \in g} \phi_j)}{\sum_{g'} \max(0, \sum_{j \in g'} \phi_j)} \times 100\%$$
       - Tự động sinh câu giải thích ngôn ngữ tự nhiên tiếng Việt mạch lạc, định lượng rõ ràng (ví dụ: *"Được đề xuất cho 'Inception (2010)' vì: 36.4% tương đồng cốt truyện & chủ đề tâm lý/viễn tưởng, 28.1% khán giả thường thưởng thức cùng nhau (Lift = 5.12x), 19.5% cùng đạo diễn Christopher Nolan & dàn diễn viên, và 16.0% uy tín giải thưởng Oscar/CPI cao"*).
     - **Nhánh 2 — Giải thích Dự báo Doanh thu Phòng vé (`explain_box_office`):**
       - Kết nối trực tiếp với `BoxOfficePredictor.get_tree_explainer_bundle()` của P04 (hoặc mô hình cây GBDT dự báo $\log_{10}(\text{Revenue})$ trên tập đặc trưng tiền phát hành từ `dim_movie` + `silver_tmdb_clean` khi chạy độc lập) để tính toán giá trị SHAP giải thích tại sao một dự án phim được dự báo đạt doanh thu cao hay có nguy cơ thất bại phòng vé (đóng góp của Kinh phí `log_budget`, Quyền lực Đạo diễn/Ngôi sao, Mùa phát hành, Chuỗi thương hiệu, Thể loại).
  2. **Cổng dịch vụ tích hợp thời gian thực cho P10 (`HybridMovieRecommenderAPI` trong `api.py`):**
     - Cung cấp lớp facade thống nhất với cơ chế nạp sẵn vào RAM (*Warm Singleton Caching*):
       - `recommend(seed_title_or_key=None, query_text=None, user_id=None, top_k=10, genre_filter=None, year_range=None, include_shap=True) -> dict`
       - `explain_single_recommendation(seed_movie_key, candidate_movie_key, user_id=None) -> dict`
       - `explain_box_office_prediction(movie_key_or_payload) -> dict`
     - Đảm bảo tổng thời gian phản hồi gợi ý Top-10 đạt **$<45\text{ ms}$** và thời gian trích xuất giải thích TreeSHAP cho 1 phim đạt **$<15\text{ ms}$**.
- **Tiêu chí nghiệm thu Commit 4:**
  - Sai số cộng tính địa phương $|\hat{f}(\mathbf{x}) - (\phi_0 + \sum_{j=1}^{14} \phi_j)| < 10^{-5}$; đầu ra JSON/DataFrame chứa đầy đủ điểm số, chế độ fallback, phân rã `%` lý do gợi ý và câu giải thích tự nhiên.

---

### 🔹 COMMIT 5: Đánh giá Thực nghiệm Đối sánh Đa tầng, Bộ 05 Biểu đồ 300 DPI & Kiểm thử Tự động
- **Commit Message:**
  ```text
  feat(p09): add multi-baseline offline evaluation, 300-DPI publication figures and CLI pipeline
  ```
- **Tệp tạo mới:**
  - `src/09_hybrid_recommender/evaluation.py`
  - `src/09_hybrid_recommender/visualizations.py`
  - `src/09_hybrid_recommender/run_pipeline.py`
  - `tests/test_09_hybrid_recommender/__init__.py`
  - `tests/test_09_hybrid_recommender/test_p09_hybrid_recommender.py`
- **Nội dung công việc chi tiết:**
  1. **Đánh giá Thực nghiệm Đối sánh 5 Phương pháp (`evaluation.py`):**
     - Thiết lập giao thức đánh giá xếp hạng khách quan trên tập kiểm thử người dùng – phim giữ lại (*Holdout Evaluation Benchmark*): với mỗi trường hợp kiểm thử $(u, s, \mathcal{I}_{\text{pos}})$ trong đó người dùng $u$ đánh giá cao phim mồi $s$ và tập phim mục tiêu $\mathcal{I}_{\text{pos}}$ ($r \ge 4.0$), so sánh trực diện **05 hệ thống**:
       1. `Baseline 1 — Popularity / Bayesian Top-Rated`: Xếp hạng thuần túy theo độ phổ biến và `weighted_rating`.
       2. `Baseline 2 — Single-Stage Content-Based (Pure P06 SBERT)`: Chỉ dùng tương đồng ngữ nghĩa cốt truyện Sentence-BERT.
       3. `Baseline 3 — Single-Stage Collaborative Filtering (Pure P07 SVD)`: Chỉ dùng điểm dự báo ma trận nhân tử hóa Funk-SVD.
       4. `Baseline 4 — Single-Stage Co-Watching & Franchise (Pure P08)`: Chỉ dùng luật kết hợp đồng thưởng thức và thương hiệu.
       5. `Proposed — P09 Two-Stage Hybrid + GBDT Reranker`: Hệ thống lai ghép hai tầng tích hợp P05+P06+P07+P08 với mô hình xếp hạng GBDT.
     - Tính toán đầy đủ **07 thước đo chuẩn học thuật**:
       - `HitRate@5`, `HitRate@10` ($\text{HR@K}$)
       - `NDCG@5`, `NDCG@10` ($\text{NDCG@K}$)
       - `Precision@10`, `Recall@10`, `MRR@10`
       - `Catalog Coverage (%)` và `Intra-List Diversity (ILD@10)` (đo bằng trung bình khoảng cách Cosine $1 - \cos(\mathbf{e}_i, \mathbf{e}_j)$ giữa các phim trong cùng danh sách Top-10).
     - Đo kiểm độ trễ thực thi (*Latency Benchmark*: p50, p95, mean ms) cho từng công đoạn (Stage 1 Retrieval, Feature Extraction, Stage 2 GBDT Scoring, TreeSHAP Attribution) và xuất kết quả ra `src/09_hybrid_recommender/artifacts/p09_evaluation_metrics.json`.
  2. **Bộ 05 Biểu đồ Học thuật 300 DPI (`visualizations.py`):**
     Xuất đồng thời định dạng tĩnh sắc nét **PNG (300 DPI) + PDF vector** vào `docs/09_p09/figures/` và biểu đồ tương tác Plotly cho P10:
     - `fig01_two_stage_ablation_metrics.{png,pdf}`: Biểu đồ so sánh đa chỉ số (`HR@10`, `NDCG@10`, `MRR@10`, `ILD@10`) giữa 5 mô hình, chứng minh bước nhảy vọt hiệu năng của kiến trúc Two-Stage Hybrid P09.
     - `fig02_shap_global_beeswarm_summary.{png,pdf}`: Biểu đồ phân phối tác động toàn cục (Global SHAP Beeswarm / Bar Plot) của 14 đặc trưng lai ghép lên điểm xếp hạng GBDT.
     - `fig03_shap_local_waterfall_case_study.{png,pdf}`: Biểu đồ thác nước giải thích cục bộ (Local TreeSHAP Waterfall Plot) cho ca điển hình (*Seed: Inception (2010) $\to$ Recommended: Interstellar (2014) & Shutter Island (2010)*).
     - `fig04_cold_start_fallback_performance.{png,pdf}`: Biểu đồ phân tích chất lượng gợi ý và phân bổ tỷ trọng tín hiệu qua 3 chế độ khởi động lạnh (`WARM_HYBRID`, `COLD_USER_ITEM_SEED`, `COLD_NEW_RELEASE_ITEM`).
     - `fig05_box_office_shap_attribution.{png,pdf}`: Biểu đồ phân rã TreeSHAP giải thích các nhân tố quyết định doanh thu phòng vé (liên kết P04–P09).
  3. **Kịch bản điều phối 1-Click (`run_pipeline.py`) & Bộ kiểm thử Pytest (`test_p09_hybrid_recommender.py`):**
     - Lệnh `python -m src.09_hybrid_recommender.run_pipeline` chạy trọn vẹn từ nạp cầu nối dữ liệu, huấn luyện Stage-2 GBDT Meta-Ranker, kiểm định TreeSHAP, đánh giá 5 phương pháp, sinh 5 biểu đồ 300 DPI và in kết quả demo.
     - Viết $\ge 25$ ca kiểm thử đơn vị và tích hợp trong `tests/test_09_hybrid_recommender/test_p09_hybrid_recommender.py` kiểm tra toàn diện: cầu nối định danh P05/P06/P07/P08, bất biến không rò rỉ `fillna(0)` cho CPI, truy hồi Stage 1, 3 chế độ Cold-Start, tính chất cộng tính địa phương của TreeSHAP ($\sum \phi_j + \phi_0 = \hat{y}$), giải thích Box Office, và cam kết độ trễ SLA $<45\text{ ms}$.
- **Tiêu chí nghiệm thu Commit 5:**
  - `pytest tests/test_09_hybrid_recommender -v` đạt **100% PASSED**; mô hình P09 vượt trội hơn toàn bộ các baseline đơn lẻ về `NDCG@10` và `HR@10`.

---

### 🔹 COMMIT 6: Tài liệu Bàn giao cho P10 & Chương Báo cáo Học thuật LaTeX
- **Commit Message:**
  ```text
  docs(p09): write academic report section and P10 handoff documentation
  ```
- **Tệp tạo mới / cập nhật:**
  - `docs/09_p09/README.md` (Tài liệu hướng dẫn bàn giao & mã mẫu tích hợp cho P10 Streamlit)
  - `docs/09_p09/p09_report_section.tex` (Chương báo cáo học thuật LaTeX cho P09)
  - `README.md` (Cập nhật trạng thái hoàn thành của P09 trên bảng điều phối trung tâm)
- **Nội dung công việc chi tiết:**
  - Biên soạn `docs/09_p09/README.md` theo đúng chuẩn cấu trúc 4 mục của toàn dự án (Danh mục sản phẩm bàn giao, Hướng dẫn tiêu thụ nhanh kèm đoạn mã Python copy-paste chạy ngay cho P10 Subsystem 1, Quy cách lược đồ & ràng buộc dữ liệu, Tài liệu tham chiếu).
  - Biên soạn `docs/09_p09/p09_report_section.tex` trình bày chặt chẽ cơ sở lý thuyết kiến trúc gợi ý hai tầng (*Covington et al., 2016*), định lý giá trị Shapley và thuật toán *TreeSHAP* đa thức $O(TLD^2)$ (*Lundberg et al., 2020*), thiết kế kỹ thuật 14 đặc trưng lai ghép, chiến lược khởi động lạnh 3 tầng, bảng kết quả thực nghiệm đối sánh và phân tích 5 biểu đồ.
- **Tiêu chí nghiệm thu Commit 6:**
  - Tài liệu rõ ràng, chính xác tuyệt đối với số liệu trong `p09_evaluation_metrics.json`, biên dịch LaTeX không lỗi và sẵn sàng 100% để P10 nhúng lên giao diện Web.

---

## 4. BẢNG TỔNG HỢP LỘ TRÌNH THỰC THI NHANH

| Thứ tự | Commit Message | Nhóm tệp chính | Mục tiêu cốt lõi |
| :---: | :--- | :--- | :--- |
| **1** | `feat(p09): build unified cross-module corpus bridge and self-healing artifact loader` | `config.py`, `corpus_bridge.py` | Hợp nhất khóa `movie_key` cho P01–P08; tự giải nén P05 & tự chủ mô hình P07; bảo toàn ràng buộc CPI. |
| **2** | `feat(p09): implement stage-1 multi-channel candidate retrieval and 3-tier cold-start router` | `candidate_retrieval.py`, `cold_start.py` | Truy hồi ứng viên đa kênh (P06 + P05 + P08 + P07/Meta) và định tuyến 3 chế độ Cold-Start. |
| **3** | `feat(p09): implement stage-2 hybrid feature engineering and GBDT meta-ranker` | `hybrid_ranker.py` | Trích xuất 14 đặc trưng lai ghép giải thích được & huấn luyện Stage-2 GBDT Meta-Ranker + MMR. |
| **4** | `feat(p09): implement dual TreeSHAP explainability engine and real-time P10 service API` | `shap_explainer.py`, `api.py` | Giải thích kép bằng `shap.TreeExplainer` (RecSys XAI + Box Office XAI) & API thời gian thực $<45\text{ ms}$. |
| **5** | `feat(p09): add multi-baseline offline evaluation, 300-DPI publication figures and CLI pipeline` | `evaluation.py`, `visualizations.py`, `run_pipeline.py`, `tests/` | Đối sánh 5 mô hình trên 7 chỉ số, xuất 05 hình 300 DPI và vượt qua $\ge 25$ ca kiểm thử tự động. |
| **6** | `docs(p09): write academic report section and P10 handoff documentation` | `docs/09_p09/README.md`, `p09_report_section.tex`, `README.md` | Hoàn thiện tài liệu bàn giao cho P10 và chương báo cáo học thuật LaTeX. |
