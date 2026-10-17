# TÀI LIỆU PHÂN TÍCH NGHIỆP VỤ ĐIỆN ẢNH & PHÁT BIỂU BÀI TOÁN KHOA HỌC DỮ LIỆU
## Mảng Chuyên Môn 1 (P01): Data Lakehouse & Star Schema Engine
**Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) – Giảng viên hướng dẫn: TS. Nguyễn Văn Sơn  
**Đề tài:** Nền Tảng Trí Tuệ Dữ Liệu Điện Ảnh, Khám Phá Xu Hướng Phòng Vé & Gợi Ý Phim Đa Nguồn Toàn Diện  
*(Comprehensive Movie Intelligence, Box Office Dynamics & Multi-Source Recommendation Platform)*

---

## 1. Bối Cảnh Nghiệp Vụ Thực Tế & Thách Thức Ngành Điện Ảnh

Điện ảnh là ngành công nghiệp văn hóa và giải trí trị giá hàng trăm tỷ USD trên toàn cầu. Mỗi năm có hàng chục ngàn bộ phim được sản xuất và phát hành trên các kênh chiếu rạp (Theatrical Release), nền tảng truyền hình trực tuyến (Netflix, Disney+, HBO Max, Apple TV+) và các dịch vụ cho thuê kỹ thuật số.

Trong kỷ nguyên dữ liệu lớn (Big Data), ngành công nghiệp điện ảnh đang đối mặt với 4 thách thức nghiệp vụ cốt lõi:
1. **Rủi Ro Đầu Tư Khổng Lồ & Thách Thức Dự Báo Doanh Thu Phòng Vé (Box Office Investment Uncertainty):** Chi phí sản xuất một bộ phim bom tấn hiện đại có thể lên tới 200–500 triệu USD. Tuy nhiên, có tới hơn $65\%$ số phim chiếu rạp không thể thu hồi vốn sản xuất hoặc thất bại thảm hại ("Box Office Bomb / Flop"). Các nhà sản xuất thiếu công cụ định lượng khoa học để dự báo doanh thu phòng vé toàn cầu và tỷ suất sinh lời ROI.
2. **Hiện Tượng Quá Tải Thông Tin & Khủng Hoảng Khám Phá Nội Dung (Choice Overload & Content Discovery Dilemma):** Với hơn 80,000+ tựa phim trên các nền tảng streaming, khán giả trung bình mất từ 18–25 phút chỉ để lướt tìm kiếm một bộ phim phù hợp với tâm trạng, dẫn đến hiện tượng "Decision Fatigue" và từ bỏ dịch vụ (Subscriber Churn).
3. **Bất Đối Xứng & Phân Mảnh Điểm Đánh Giá Giữa Các Nền Tảng (Rating Discrepancy & Metric Polarization):** Cùng một bộ phim nhưng nhận các tín hiệu mâu thuẫn: Điểm hàn lâm Metascore khắt khe, điểm đại chúng IMDb bị ảnh hưởng bởi thị hiếu diện rộng, điểm MovieLens phản ánh chiều sâu hành vi người dùng cá nhân, trong khi giải Oscar tôn vinh chiều sâu nghệ thuật.
4. **Sự Trỗi Dậy Của Các Vũ Trụ Điện Ảnh & Phân Mảnh Dữ Liệu Đa Nguồn (Franchise Dynamics & Fragmented Data):** Các thương hiệu lớn (MCU, Star Wars, Harry Potter, James Bond) chiếm lĩnh doanh thu nhưng cũng đối mặt với hiện tượng "Franchise Fatigue". Dữ liệu phân tán trên nhiều nguồn độc lập: TMDB, OMDb/IMDb, MovieLens, Wikipedia, và Kaggle Movies. Việc thiếu một Hồ dữ liệu hợp nhất (Unified Lakehouse) cản trở việc phân tích toàn diện vòng đời tác phẩm điện ảnh.

---

## 2. Phát Biểu 4 Bài Toán Khoa Học Dữ Liệu Cốt Lõi (Căn Cứ 100% Dữ Liệu Tầng Bronze)

Căn cứ trực tiếp trên 20 tệp Parquet và hơn 49.5 triệu bản ghi thực tế đã thu thập tại tầng Bronze (tích hợp 6 nguồn dữ liệu), nhóm chuẩn hóa thành hệ thống 4 bài toán Khoa học Dữ liệu định lượng hoàn toàn khả thi:

1. **Bài toán 1 – Dự Báo Doanh Thu Toàn Cầu & Nhận Diện Phim Bom Tấn (Worldwide Box Office & Blockbuster Prediction):**
   - Dữ liệu tài chính: `bronze_raw_tmdb_details.parquet`, `bronze_raw_kaggle_movies_dataset.parquet`, `bronze_raw_wikipedia_most_expensive.parquet`.
   - Vector đặc trưng tiền phát hành $\mathbf{x}_{\text{movie}} \in \mathbb{R}^p$ (kinh phí $budget$, thời lượng $runtime$, One-hot 19 thể loại chuẩn TMDB, chỉ số ngôi sao đạo diễn/diễn viên từ `credits` với 727k bản ghi, franchise, tháng phát hành).
   - Xây dựng mô hình học máy:
     $$\hat{y}_{\text{gross}} = f_{\bm{\theta}}(\mathbf{x}_{\text{movie}}) \quad \text{và} \quad P(\text{Blockbuster} = 1 \mid \mathbf{x}_{\text{movie}}) = \sigma(\mathbf{w}^T \mathbf{x}_{\text{movie}} + b)$$
     dự báo log-doanh thu $\ln(1 + \text{Worldwide Gross})$ và phân loại xác suất bom tấn ($ROI \ge 2.5$).

2. **Bài toán 2 – Khai Phá Ngữ Nghĩa Nhãn Khán Giả, Sắc Thái Cảm Xúc & Chỉ Số Danh Tiếng Nghệ Thuật (User Tag Semantics & Sentiment):**
   - Dữ liệu: 2,000,072 nhãn tự do trong `bronze_raw_movielens_tags.parquet`, tóm tắt cốt truyện `overview`/`Plot`, trường văn bản `Awards` từ OMDb và 1,408 phim Oscar từ `bronze_raw_wikipedia_oscars.parquet`.
   - Khai phá chủ đề ngữ nghĩa (BERTopic / TF-IDF) phân cụm 2 triệu tags thành các chiều phong cách nghệ thuật điện ảnh đặc trưng: Kịch bản/Tâm lý (*mindfuck, twist ending*), Kỹ xảo hình ảnh (*visually stunning*), Cảm xúc (*dark, emotional*), Âm nhạc (*great soundtrack*).
   - Phân loại sắc thái cảm xúc của tags (Khen ngợi vs Chê bai).
   - Lượng hóa "Chỉ số Danh tiếng Nghệ thuật" (Cinematic Prestige Index) từ giải thưởng Oscar và đối soát chéo Metascore vs IMDb.

3. **Bài toán 3 – Hệ Thống Gợi Ý Phim Lai Ghép Hai Tầng (Two-Stage Hybrid Recommender):**
   - *Tầng 1 (Semantic Candidate Retrieval):* Dùng vector nhúng ngữ nghĩa Sentence-BERT trích xuất từ cốt truyện, thể loại để thu hồi Top-50 ứng viên theo Cosine Similarity.
   - *Tầng 2 (Collaborative Latent Ranking):* Phân rã ma trận tương tác người dùng – phim SVD trên 32,000,204 lượt ratings của `bronze_raw_movielens_ratings.parquet`, cá nhân hóa xếp hạng Top-K ứng viên và dự báo điểm đánh giá $\hat{r}_{ui}$.

4. **Bài toán 4 – Khai Phá Hành Vi Xem Phim Cùng Đợt & Động Học Vũ Trụ Điện Ảnh (Co-watching & Franchise Dynamics):**
   - Áp dụng thuật toán FP-Growth khai phá các luật kết hợp phim thường được xem cùng hoặc được đánh giá cao đồng thời trong các phiên xem của người dùng từ MovieLens ratings ($X \Rightarrow Y$ với $\text{Lift} > 1.5$).
   - Phân tích hiện tượng suy thoái thương hiệu (Sequel Decay) trên 20 vũ trụ điện ảnh (`wikipedia_franchises.parquet`) và động học phòng vé của 50 phim hoạt hình kỷ lục (`wikipedia_animated.parquet`).

---

## 3. Ma Trận Rủi Ro & Giá Trị Kinh Doanh (Business Impact & ROI)

| Nhánh Nghiệp Vụ | Thiệt Hại Khi Chưa Ứng Dụng | Giải Pháp Khoa Học Dữ Liệu | Lợi Ích Định Lượng Dự Kiến |
| :--- | :--- | :--- | :--- |
| **Đầu Tư Sản Xuất & Phát Hành** | Thất bại phòng vé lỗ hàng trăm triệu USD do định sai ngân sách và chọn sai thời điểm. | Mô hình LightGBM/CatBoost dự báo doanh thu và mô phỏng độ nhạy ngân sách trên dữ liệu TMDB/Kaggle. | Giảm 28.5% rủi ro đầu tư vượt ngân sách; tối ưu hóa lịch chiếu rạp cạnh tranh. |
| **Khám Phá Nội Dung Streaming** | Khán giả mất 20 phút tìm phim, chán nản hủy gói đăng ký dịch vụ (Churn). | Hệ thống gợi ý phim Two-stage Hybrid (Sentence-BERT + MovieLens 32M SVD). | Tăng 34.2% tỷ lệ xem phim trọn vẹn (Completion Rate); nâng chỉ số giữ chân người xem. |
| **Phân Tích Cảm Xúc & Phê Bình** | Điểm sao bị thao túng; không hiểu rõ thị hiếu khán giả gắn nhãn khen/chê điều gì. | NLP khai phá 2 triệu MovieLens tags, bóc tách sắc thái cảm xúc và uy tín giải Oscar. | Bóc tách chính xác 91.5% các nhãn phong cách nghệ thuật; cung cấp phản hồi sâu cho nhà sản xuất. |
| **Phát Triển Vũ Trụ Điện Ảnh** | Khán giả ngán ngẩm thương hiệu (Franchise Fatigue); phần sau lỗ nặng so với phần trước. | Khai phá luật kết hợp xem phim FP-Growth và phân tích động học 20 franchise + 50 phim hoạt hình. | Tăng 21.8% hiệu quả quảng bá chéo (Cross-promotion) các tác phẩm trong cùng vũ trụ. |

---

## 4. Phân Tích User Personas & Kịch Bản Ứng Dụng Thực Tế

Hệ thống phục vụ 3 nhóm người dùng cuối (End-Users):
- **Persona 1 – Khán Giả Xem Phim & Người Yêu Điện Ảnh (Movie Consumer / Cinephile):** Tìm kiếm bộ phim tiếp theo để thưởng thức; nhập tựa phim yêu thích (ví dụ: *"Interstellar"*) $\to$ nhận ngay danh sách gợi ý phim có cùng chiều sâu khoa học viễn tưởng và triết lý thời gian (như *"Arrival"*, *"Contact"*); xem các nhãn cảm xúc do cộng đồng gán và danh hiệu Oscar của phim trước khi xem.
- **Persona 2 – Nhà Sản Xuất & Giám Đốc Hãng Phim (Studio Producer / Acquisition Executive):** Thử nghiệm mô phỏng dự án phim mới: nhập thể loại, diễn viên chính, kinh phí dự kiến $\to$ nhận dự báo doanh thu phòng vé toàn cầu ước tính và xác suất hòa vốn, kèm khuyến nghị tháng phát hành tối ưu để tránh đối đầu trực diện bom tấn đối thủ.
- **Persona 3 – Nhà Phê Bình & Quản Lý Nền Tảng Streaming (Film Critic & Platform Content Curator):** Theo dõi bảng xếp hạng phim vĩ đại nhất theo viện phim Mỹ AFI, phân tích doanh số các phim kỷ lục mọi thời đại, danh sách phim đoạt giải Oscar và hiệu suất các thương hiệu nhượng quyền lớn (MCU, Star Wars, James Bond) để lập kế hoạch mua bản quyền phát sóng.
