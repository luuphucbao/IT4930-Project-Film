# BẢN ĐỒ TRA CỨU NHANH MÃ NGUỒN PHỤC VỤ BẢO VỆ (`src/CODE_MAP.md`)

> **Nhóm 4 — Học phần IT4930 (Nhập môn Khoa học Dữ liệu)**  
> **Cách dùng trong phòng bảo vệ:** Nhấn `Ctrl + Shift + F` trong VS Code $\to$ gõ mã Tag (ví dụ `[P01-ER-EXACT-FUZZY]`, `[P04-CQR-P10-P90]`, `[P09-DUAL-TREESHAP]`, `[P10-DUCKDB-GATEWAY]`) $\to$ nhảy thẳng tới đúng dòng code trong **< 3 giây**.

## Quy ước chuẩn hóa hệ thống comment

- **Tiêu đề chuẩn đầu tệp:** Mọi tệp `.py` trong `src/` đều có khối header thống nhất gồm `Phân hệ`, `Tệp`, `Phụ trách` và `Mô tả` bằng tiếng Việt có dấu.
- **Bình luận mọi hàm/phương thức:** Mọi `def` / `async def` (kể cả không nằm trong `CODE_MAP.md`) đều có tối thiểu 1–2 dòng comment `# ...` tiếng Việt có dấu ngay phía trên (trên decorator nếu có) nêu rõ chức năng.
- **Định dạng neo tra cứu:** `# [Pxx-TEN-CHUC-NANG] Mô tả súc tích chức năng lõi` đặt ngay phía trên `class` / `def` / khối thuật toán trọng tâm (hoặc ngay trên decorator tương ứng).
- **Tính duy nhất:** Mỗi mã Tag xuất hiện **đúng 1 lần** trong mã nguồn `src/` và **đúng 1 dòng** trong bảng tra cứu bên dưới.

| Phần | Thành viên phụ trách | Tệp mã nguồn | Dòng | Tag nhảy nhanh & Chức năng lõi |
| :---: | :--- | :--- | :---: | :--- |
| **P01** | Lưu Phúc Bảo (202416131) | `src/01_data_pipeline/ingestion.py` | `L1797` | `[P01-INGESTION-BRONZE]` — Điều phối thu nạp 6 nguồn thực tế (TMDB, OMDb, MovieLens 32M, Wikipedia, Kaggle) vào 20 bảng Bronze Parquet |
| **P01** | Lưu Phúc Bảo (202416131) | `src/01_data_pipeline/cleaning.py` | `L19` | `[P01-SILVER-CLEANING]` — Chuẩn hóa Unicode NFC, đảo mạo từ tiêu đề, trung thực tài chính (<= 0 -> NULL) & bóc tách giải thưởng |
| **P01** | Lưu Phúc Bảo (202416131) | `src/01_data_pipeline/entity_resolution.py` | `L38` | `[P01-ER-EXACT-FUZZY]` — Đối khớp thực thể 2 lớp: Exact ID (imdb_id/tmdb_id) + Fuzzy Jaro-Winkler >= 0.88 (|delta_year| <= 1) |
| **P01** | Lưu Phúc Bảo (202416131) | `src/01_data_pipeline/silver_builder.py` | `L26` | `[P01-BRONZE-TO-SILVER]` — Biến đổi 20 bảng Bronze -> Silver bằng DuckDB streaming COPY PARQUET & khử trùng lặp QUALIFY row_number() |
| **P01** | Lưu Phúc Bảo (202416131) | `src/01_data_pipeline/gold_builder.py` | `L41` | `[P01-GOLD-STAR-SCHEMA]` — Xây dựng 10 bảng Gold Star Schema (dim_*, bridge_*, fact_box_office_financials, fact_movie_ratings) |
| **P01** | Lưu Phúc Bảo (202416131) | `src/01_data_pipeline/benchmark_olap.py` | `L34` | `[P01-DUCKDB-OLAP]` — Đo hiệu năng OLAP DuckDB vs. Pandas trên 32M đánh giá & truy vấn đa bảng Star Schema |
| **P01** | Lưu Phúc Bảo (202416131) | `src/01_data_pipeline/daily_omdb.py` | `L101` | `[P01-DAILY-OMDB-SYNC]` — Tự động bổ sung OMDb hằng ngày theo hạn mức quota, ưu tiên phim có num_votes IMDb cao |
| **P02** | Nguyễn Tất Lê Huy (20235109) | `src/02_data_quality/contracts.py` | `L241` | `[P02-PANDERA-CONTRACTS]` — Hợp đồng kiểm toán tĩnh Pandera & schema vật lý cho 20 bảng Silver, cấm điền 0 cho NULL |
| **P02** | Nguyễn Tất Lê Huy (20235109) | `src/02_data_quality/governance.py` | `L128` | `[P02-SQL-GOVERNANCE]` — Kiểm định toàn bảng DuckDB SQL (PK/FK/miền giá trị) kết hợp mẫu Pandera trên Silver & Gold |
| **P02** | Nguyễn Tất Lê Huy (20235109) | `src/02_data_quality/features.py` | `L102` | `[P02-FEATURE-STORE]` — Đóng gói Feature Store v1.1.0 (29 đặc trưng), tách riêng 11 đặc trưng tiền phát hành chống rò rỉ cho P04 |
| **P02** | Nguyễn Tất Lê Huy (20235109) | `src/02_data_quality/drift.py` | `L96` | `[P02-COHORT-DRIFT]` — Kiểm định trôi dữ liệu tài chính/thuộc tính giữa các thập niên (KS + BH-FDR, Wasserstein, PSI) |
| **P02** | Nguyễn Tất Lê Huy (20235109) | `src/02_data_quality/rating_drift.py` | `L36` | `[P02-RATING-DRIFT]` — Đo trôi phân phối toàn quần thể 32M đánh giá MovieLens (2015-2019 vs. 2020-2023) bằng KS/PSI |
| **P02** | Nguyễn Tất Lê Huy (20235109) | `src/02_data_quality/export_delivery.py` | `L138` | `[P02-DELIVERY-EXPORT]` — Đóng gói ZIP bàn giao kiểm chứng SHA-256, loại bỏ dòng thô nhạy cảm & chống giả mạo |
| **P03** | Nguyễn Văn Phú Thái (20235214) | `src/03_eda_analytics/data_loader.py` | `L61` | `[P03-CPIU-COHORT]` — Quy đổi trượt giá CPI-U về USD thực 2001 & tách biệt cohort archive, tmdb_historical, recent_2026 |
| **P03** | Nguyễn Văn Phú Thái (20235214) | `src/03_eda_analytics/stats_utils.py` | `L177` | `[P03-POWERLAW-CSN]` — Kiểm định luật lũy thừa Clauset-Shalizi-Newman (KS-min xmin, MLE alpha, bootstrap GoF, Vuong LR) |
| **P03** | Nguyễn Văn Phú Thái (20235214) | `src/03_eda_analytics/08_pareto_summary.py` | `L30` | `[P03-PARETO-GINI]` — Đo bất bình đẳng thị trường (Budget Gini -> Revenue Gini, Pareto Top 10%/20% & lợi nhuận tích lũy) |
| **P03** | Nguyễn Văn Phú Thái (20235214) | `src/03_eda_analytics/09_season_analysis.py` | `L36` | `[P03-SEASONALITY-OLS]` — Tách hiệu ứng mùa phát hành Hè/Lễ khỏi thiên lệch chọn lọc ngân sách bằng OLS kiểm soát & Welch test |
| **P03** | Nguyễn Văn Phú Thái (20235214) | `src/03_eda_analytics/10_budget_paradox.py` | `L32` | `[P03-BUDGET-PARADOX]` — Kiểm chứng nghịch lý Ngân sách-ROI hình chữ U qua 10 phân vị ngân sách (Chi-square, Levene, LPM bậc 2) |
| **P03** | Nguyễn Văn Phú Thái (20235214) | `src/03_eda_analytics/15_franchise_and_critics.py` | `L26` | `[P03-FRANCHISE-CRITICS]` — Phân tích động học Franchise vs. Standalone và Nghịch lý Uy tín (Metascore vs. IMDb vs. Doanh thu) |
| **P03** | Nguyễn Văn Phú Thái (20235214) | `src/03_eda_analytics/extra/e1_portfolio_simulation.py` | `L32` | `[P03-SLATE-MONTECARLO]` — Mô phỏng Monte Carlo 20.000 danh mục đầu tư phim chứng minh lợi thế quy mô trước phân phối đuôi béo |
| **P04** | Nguyễn Đức Nguyên (202416305) | `src/04_box_office_prediction/preprocessing.py` | `L163` | `[P04-PRERELEASE-FEAT]` — Tạo đặc trưng tiền phát hành quy đổi CPI-U không rò rỉ & hỗ trợ hồ sơ đầu vào thưa (sparse) |
| **P04** | Nguyễn Đức Nguyên (202416305) | `src/04_box_office_prediction/history_audit.py` | `L20` | `[P04-STRICT-HISTORY]` — Mã hóa tiền nghiệm lịch sử đạo diễn/diễn viên/hãng phim chỉ dùng năm trước (year < t) chống look-ahead |
| **P04** | Nguyễn Đức Nguyên (202416305) | `src/04_box_office_prediction/models.py` | `L548` | `[P04-GBDT-HUBER]` — Huấn luyện LightGBM/CatBoost hàm mất mát Huber theo chuỗi thời gian mở rộng & hiệu chỉnh Duan smearing |
| **P04** | Nguyễn Đức Nguyên (202416305) | `src/04_box_office_prediction/models.py` | `L634` | `[P04-CQR-P10-P90]` — Xây dựng khoảng tin cậy doanh thu P10-P90 bằng LightGBM Quantile + Conformalized Quantile Regression |
| **P04** | Nguyễn Đức Nguyên (202416305) | `src/04_box_office_prediction/models.py` | `L330` | `[P04-ROI-PAV-CALIB]` — Hiệu chuẩn xác suất 3 mức ROI (Platt xuôi thời gian + chiếu đơn điệu PAV) chống đảo chiều xác suất |
| **P04** | Nguyễn Đức Nguyên (202416305) | `src/04_box_office_prediction/predictor.py` | `L31` | `[P04-BUNDLE-SHAP]` — Nạp bundle dự báo kiểm chứng SHA-256 kép, chuyển đổi complete/sparse & xuất TreeSHAP cộng tính chính xác |
| **P05** | Hồ Đoàn Bảo Châu (202400032) | `src/05_nlp_movie_absa/studies/semantic/tag_filter.py` | `L51` | `[P05-TAG-CANONICAL]` — Chuẩn hóa 2M nhãn MovieLens (NFKC + tag_policy.csv), chọn đại diện theo hợp số người dùng duy nhất |
| **P05** | Hồ Đoàn Bảo Châu (202400032) | `src/05_nlp_movie_absa/studies/semantic/topic_models.py` | `L116` | `[P05-BERTOPIC-MODEL]` — Phân cụm chủ đề BERTopic (UMAP cosine -> HDBSCAN -> c-TF-IDF), giữ cụm nhiễu -1 & suy luận transform độc lập |
| **P05** | Hồ Đoàn Bảo Châu (202400032) | `src/05_nlp_movie_absa/studies/sentiment/pipeline.py` | `L30` | `[P05-SENTIMENT-BENCH]` — Đánh giá cảm xúc 3 lớp trên nhãn phim (VADER, TF-IDF LogReg, MiniLM LogReg) dùng tập nhãn USER_REVIEWED |
| **P05** | Hồ Đoàn Bảo Châu (202400032) | `src/05_nlp_movie_absa/studies/prestige/awards_regex.py` | `L21` | `[P05-AWARDS-NULLSAFE]` — Bóc tách giải Oscar & giải thưởng chung bằng regex bảo toàn NULL != 0 và cách ly chuỗi mơ hồ (ambiguous) |
| **P05** | Hồ Đoàn Bảo Châu (202400032) | `src/05_nlp_movie_absa/studies/prestige/scoring.py` | `L102` | `[P05-CPI-PRESTIGE]` — Đối khớp Oscar OMDb-Wikipedia theo (title_key, year) & tính chỉ số uy tín nghệ thuật CPI giảm chấn log1p |
| **P05** | Hồ Đoàn Bảo Châu (202400032) | `src/05_nlp_movie_absa/audit_movie_mapping.py` | `L31` | `[P05-MAPPING-AUDIT]` — Kiểm toán read-only ánh xạ MovieLens <-> TMDB/IMDb/Gold/Prestige & cô lập xung đột ID (imdb_conflict) |
| **P06** | Phạm Đức Mạnh (20235155) | `src/06_semantic_search/corpus.py` | `L156` | `[P06-CORPUS-BUILDER]` — Ghép văn bản 10.885 phim từ Gold Star Schema + OMDb plot + Top-8 nhãn MovieLens, chống trùng lặp mô tả |
| **P06** | Phạm Đức Mạnh (20235155) | `src/06_semantic_search/embedder.py` | `L42` | `[P06-SBERT-EMBEDDER]` — Mã hóa văn bản bằng Sentence-BERT all-MiniLM-L6-v2 (384 chiều float32) chuẩn hóa L2 cho tích vô hướng Cosine |
| **P06** | Phạm Đức Mạnh (20235155) | `src/06_semantic_search/index.py` | `L35` | `[P06-EXACT-INDEX]` — Tìm kiếm Cosine chính xác (embeddings @ query_vector) + lọc trước & chọn Top-K O(N) bằng np.argpartition |
| **P06** | Phạm Đức Mạnh (20235155) | `src/06_semantic_search/search.py` | `L27` | `[P06-SEARCH-FACADE]` — Giao diện truy vấn Stage-1 cho P09/P10: tìm tự do, tìm phim tương tự & phân giải tiêu đề theo năm |
| **P06** | Phạm Đức Mạnh (20235155) | `src/06_semantic_search/finetune.py` | `L114` | `[P06-MNRL-FINETUNE]` — Tinh chỉnh tự giám sát MiniLM bằng MultipleNegativesRankingLoss trên cặp (OMDb plot, doc), loại sạch tập benchmark |
| **P06** | Phạm Đức Mạnh (20235155) | `src/06_semantic_search/evaluation.py` | `L133` | `[P06-BENCHMARK-EVAL]` — So sánh SBERT vs. TF-IDF & Random trên Genre Agreement, ILD@10, Collection HitRate@10 & truy vấn paraphrase |
| **P07** | Nguyễn Hoàng Anh (202416121) | `src/07_collaborative_svd/data.py` | `L21` | `[P07-TEMPORAL-SPLIT]` — Đọc luồng 32M đánh giá qua DuckDB read-only & cắt thời gian 90/10 bằng approx_quantile chống rò rỉ tương lai |
| **P07** | Nguyễn Hoàng Anh (202416121) | `src/07_collaborative_svd/model.py` | `L45` | `[P07-FUNKSVD-NUMBA]` — Nhân SGD biên dịch JIT bằng Numba cập nhật r_hat = mu + b_u + b_i + p_u^T q_i kèm điều chuẩn L2 |
| **P07** | Nguyễn Hoàng Anh (202416121) | `src/07_collaborative_svd/model.py` | `L153` | `[P07-SVD-SPARSE-COO]` — Huấn luyện Bias-Aware Funk-SVD 64 nhân tố theo lô scipy.sparse.coo_matrix (không tạo ma trận đặc) & dự phòng cold-start |
| **P07** | Nguyễn Hoàng Anh (202416121) | `src/07_collaborative_svd/evaluate_sampled_ranking.py` | `L19` | `[P07-SAMPLED-RANKING]` — Đánh giá xếp hạng Top-10 (HR@10, NDCG@10) với 1 phim dương cuối cùng + 100 phim âm chưa xem |
| **P07** | Nguyễn Hoàng Anh (202416121) | `src/07_collaborative_svd/validate_window.py` | `L18` | `[P07-VAL-WINDOW-8090]` — Chấm điểm tinh chỉnh siêu tham số trên cửa sổ thời gian 80-90%, giữ nguyên 10% tập test độc lập |
| **P07** | Nguyễn Hoàng Anh (202416121) | `src/07_collaborative_svd/hidden_gems_demo.py` | `L17` | `[P07-HIDDEN-GEMS]` — Khai phá phim đuôi dài (nhóm 25% ít phổ biến nhất) có điểm dự đoán SVD cá nhân hóa cao nhất |
| **P08** | Hoàng Ngọc Nam (20235172) | `src/08_association_franchise/fptree.py` | `L22` | `[P08-CUSTOM-FPTREE]` — Tự cài đặt cây tiền tố FP-Tree tiết kiệm RAM (__slots__), bảng header & đo tỷ số nén cây |
| **P08** | Hoàng Ngọc Nam (20235172) | `src/08_association_franchise/miner.py` | `L23` | `[P08-FPGROWTH-MINER]` — Khai phá luật kết hợp FP-Growth trên ma trận thưa, lọc Confidence/Lift & benchmark tốc độ với Apriori |
| **P08** | Hoàng Ngọc Nam (20235172) | `src/08_association_franchise/association_metrics.py` | `L16` | `[P08-ZHANG-METRICS]` — Tính độ đo Zhang bị chặn [-1, 1] khắc phục thiên lệch độ phổ biến của Lift & phân loại cùng/khác vũ trụ |
| **P08** | Hoàng Ngọc Nam (20235172) | `src/08_association_franchise/franchise_dynamics.py` | `L172` | `[P08-SEQUEL-DECAY]` — Quy đổi doanh thu thực CPI-U, hồi quy độ dốc log-gross theo thứ tự phần & bootstrap 95% CI cho 20 vũ trụ điện ảnh |
| **P08** | Hoàng Ngọc Nam (20235172) | `src/08_association_franchise/evaluate_recsys.py` | `L253` | `[P08-RECSYS-RRF-EVAL]` — Tái khai phá luật chỉ trên 90% train P07 & đánh giá kết hợp SVD + Luật (RRF) bằng paired bootstrap CI |
| **P08** | Hoàng Ngọc Nam (20235172) | `src/08_association_franchise/verify_rules.py` | `L84` | `[P08-SQL-RULE-VERIFY]` — Kiểm toán độc lập Support/Confidence/Lift bằng DuckDB SQL thuần đối chiếu mlxtend sai số < 1e-9 |
| **P09** | Nguyễn Quang Huy (20230039) | `src/09_hybrid_recommender/candidate_retrieval.py` | `L43` | `[P09-STAGE1-RETRIEVAL]` — Truy hồi ứng viên Giai đoạn 1 hợp nhất 4 kênh (P06 SBERT, P05 Tags/BERTopic, P08 FP-Growth, Metadata) |
| **P09** | Nguyễn Quang Huy (20230039) | `src/09_hybrid_recommender/cold_start.py` | `L38` | `[P09-COLD-START]` — Bộ định tuyến Cold-Start 3 tầng (WARM_HYBRID, COLD_USER_WITH_SEED, COLD_NEW_RELEASE_ITEM) thích ứng trọng số |
| **P09** | Nguyễn Quang Huy (20230039) | `src/09_hybrid_recommender/hybrid_ranker.py` | `L197` | `[P09-GBDT-MMR-RANKER]` — Xếp hạng Giai đoạn 2 bằng GradientBoostingRegressor (14 đặc trưng chéo) + đa dạng hóa tham lam MMR |
| **P09** | Nguyễn Quang Huy (20230039) | `src/09_hybrid_recommender/shap_explainer.py` | `L120` | `[P09-DUAL-TREESHAP]` — Giải thích TreeSHAP kép: gom 6 nhóm tín hiệu gợi ý kèm lời giải thích tiếng Việt & giải thích doanh thu P04 |
| **P09** | Nguyễn Quang Huy (20230039) | `src/09_hybrid_recommender/evaluation.py` | `L99` | `[P09-OFFLINE-BENCH]` — Thực nghiệm so sánh 5 cấu hình gợi ý (Popularity, P06, P07, P08, P09 Hybrid+MMR) theo HR@10, NDCG@10, MRR@10, ILD@10 |
| **P09** | Nguyễn Quang Huy (20230039) | `src/09_hybrid_recommender/api.py` | `L30` | `[P09-HYBRID-API]` — Facade production nối trọn luồng Stage-1 -> Stage-2 -> TreeSHAP kèm đo độ trễ từng chặng & SLA cho P10 |
| **P10** | Lê Quang Phúc (202416316) | `src/10_web_dashboard/data_gateway.py` | `L109` | `[P10-DUCKDB-GATEWAY]` — Cổng DuckDB In-Memory (17 views), nạp lười mô hình P04/P09 & bộ đệm đĩa tự nhận snapshot theo mtime + size |
| **P10** | Lê Quang Phúc (202416316) | `src/10_web_dashboard/app.py` | `L53` | `[P10-STREAMLIT-APP]` — Điểm vào Streamlit DSS: nạp singleton gateway, hiển thị kiểm toán P01/P02 & điều hướng 4 phân hệ + 3 kịch bản demo |
| **P10** | Lê Quang Phúc (202416316) | `src/10_web_dashboard/subsystem1_recommender.py` | `L373` | `[P10-SUB1-RECOMMENDER]` — Phân hệ 1 (Khám phá phim thông minh): gọi P09 + biểu đồ thác nước TreeSHAP & đóng góp 6 nhóm |
| **P10** | Lê Quang Phúc (202416316) | `src/10_web_dashboard/subsystem2_tag_prestige.py` | `L406` | `[P10-SUB2-TAG-PRESTIGE]` — Phân hệ 2 (Nhãn cộng đồng & Uy tín): radar cảm xúc 5 khía cạnh + đối chiếu IMDb/Metascore/Oscar CPI |
| **P10** | Lê Quang Phúc (202416316) | `src/10_web_dashboard/subsystem3_box_office_simulator.py` | `L252` | `[P10-SUB3-SIMULATOR]` — Phân hệ 3 (Mô phỏng phòng vé tiền phát hành): chạy dự báo P04, thác nước TreeSHAP & đường nhạy cảm Ngân sách-ROI |
| **P10** | Lê Quang Phúc (202416316) | `src/10_web_dashboard/subsystem4_benchmarks_franchise.py` | `L488` | `[P10-SUB4-BENCHMARKS]` — Phân hệ 4 (Chuẩn ngành & Vũ trụ điện ảnh): Pareto/ROI P03, bong bóng 20 franchise & suy giảm hậu bản P08 |
| **P10** | Lê Quang Phúc (202416316) | `src/10_web_dashboard/storytelling_mode.py` | `L324` | `[P10-STORY-OFFLINE]` — Chế độ kể chuyện bảo vệ 3 hồi (đường Lorenz Pareto + hiệu năng DAG P01-P10) chạy 100% Offline |
