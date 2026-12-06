# P06 — Phạm vi corpus cho tìm kiếm ngữ nghĩa

**Trạng thái:** ✅ Đã chuẩn hóa trên Lakehouse bản 29/11/2026 — **10.885 phim** có văn bản cốt truyện (1920–2026).
Số liệu đo lại ngày 06/12/2026 từ `artifacts/index_meta.json` và đọc trực tiếp các tệp Parquet tầng Gold/Silver.

---

## 1. Bối cảnh & Phân định phạm vi dữ liệu trong Lakehouse

Bảng `dim_movie.parquet` tầng Gold có 96.187 bản ghi phim, chia thành 2 phân mảnh:

| `catalog_source` | Số phim | `overview` | `omdb_plot` | `directors` | `top_cast` | `genres` | Phạm vi năm |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `tmdb_2026` (TMDB + OMDb) | 11.757 | 10.800 | 7.085 | 11.539 | 11.182 | 10.958 | **1920–2026** |
| `movielens_archive` | 84.430 | 0 | 0 | 0 | 0 | 0 | 1874–2026 |

- Phân mảnh `movielens_archive` (84.430 dòng) chỉ giữ tên phim từ MovieLens 32M để phục vụ lọc cộng tác (SVD của P07). Các dòng này không có tóm tắt cốt truyện; nhúng một chuỗi chỉ có tên phim sẽ sinh vector nhiễu, nên P06 không đưa vào chỉ mục. Những phim này vẫn được P07 (hành vi) và P05 (nhãn) phục vụ ở tầng hợp nhất P09.
- Phân mảnh `tmdb_2026` có siêu dữ liệu văn bản từ TMDB và OMDb cho 11.757 phim.

## 2. Tiêu chí chọn lọc & Quy mô Corpus P06

Một phim được đưa vào corpus khi:
- thuộc phân mảnh `catalog_source = 'tmdb_2026'`, **và**
- có `overview` TMDB từ 30 ký tự trở lên **hoặc** có `plot` OMDb từ 30 ký tự trở lên.

### Thống kê corpus (10.885 phim)

| Chỉ số | Giá trị |
| :--- | ---: |
| **Tổng số phim trong corpus** | **10.885** |
| Có thể loại (`genres`) | 10.220 (93,9%) |
| Có đạo diễn (`directors`) | 10.697 (98,3%) |
| Có top 3 diễn viên (`top_cast`) | 10.382 (95,4%) |
| Có overview TMDB | 98,8% |
| Có cốt truyện OMDb (`omdb_plot`) | 7.082 (65,1%) |
| Có câu khẩu hiệu (`tagline`) | 5.420 (49,8%) |
| Có nhãn cộng đồng MovieLens (`user_tags`) | 2.993 (27,5%) |
| Độ dài văn bản nhúng trung bình | 533,6 ký tự (≈ 124 token; 99,4% nằm trọn giới hạn 256 token) |
| Độ dài overview trung bình | 262,0 ký tự |
| Khoảng năm phát hành | **1920 – 2026** (100 năm phân biệt) |
| Số tựa phim trùng tên cần phân giải | 284 |

Lưu ý: 72,5% corpus là phim năm 2026, có văn bản trung bình 464 ký tự so với 714 ký tự của phim cũ hơn.
Với các phim có mô tả ngắn, phần đầu văn bản (tên phim, thể loại) chiếm tỷ trọng lớn trong vector
(xem [`02_experiments.md`](02_experiments.md)).

## 3. Cấu trúc văn bản đưa vào Sentence-BERT (`compose_text`)

Văn bản của mỗi phim ghép 8 trường theo thứ tự:

```text
{title} ({release_year}) Genres: {genres}. Directed by {directors}. Starring: {top_cast}. Keywords: {user_tags}. {tagline}. {overview} {omdb_plot_if_distinct}
```

- **Tên phim & năm phát hành:** định danh tác phẩm.
- **Thể loại, đạo diễn, diễn viên:** neo phong cách điện ảnh, giúp các phim cùng đạo diễn hoặc cùng loạt phim đứng gần nhau.
- **Nhãn MovieLens:** khái niệm cô đọng do người dùng gán (*twist ending, time travel, visually stunning*…).
- **Tagline, overview TMDB, plot OMDb:** nội dung cốt truyện; plot OMDb bị bỏ qua nếu trùng hoặc nằm trong overview.

**Phát hiện từ thực nghiệm:** đặt tên phim ở đầu văn bản khiến 25% kết quả tìm theo mô tả chỉ trùng từ với tên phim.
Bỏ tên phim khỏi văn bản nâng Recall@10 paraphrase từ 0,617 lên 0,702 và đồng thuận thể loại từ 0,596 lên 0,798,
đổi lại Collection HitRate giảm từ 0,959 xuống 0,926. Đây là đề xuất, production chưa đổi (chi tiết: [`02_experiments.md`](02_experiments.md)).

## 4. Giải pháp phân giải trùng tên (Disambiguation)

Corpus có 284 tựa phim trùng nhau (ví dụ *Arrival* bản 2016 của Denis Villeneuve và bản 2026; *Contact* bản 1997 và bản 2026).

P06 phân giải như sau:
1. `resolve_title(title, release_year=YYYY)` lọc chính xác theo năm phát hành.
2. Tự tách năm nếu người dùng gõ `"Arrival (2016)"` hoặc `"Contact (1997)"`.
3. Ưu tiên khớp chính xác tên phim trước khi khớp chuỗi con.
4. Mọi kết quả trả về dùng `movie_key` làm khóa, nên P09/P10 không bị nhầm giữa các bản trùng tên.

## 5. Kiểm chứng định tính (đo lại ngày 06/12/2026)

| Hạng | Truy vấn: *Inception (2010)* | Cosine | Truy vấn: *Interstellar (2014)* | Cosine |
| :---: | :--- | ---: | :--- | ---: |
| 1 | *Transcendence* (2014) | 0,5333 | *Prometheus* (2012) | 0,6264 |
| 2 | *In the Grey* (2026) | 0,5309 | *Alien Spa* (2026) | 0,5951 |
| 3 | *Total Recall* (1990) | 0,5197 | *Alienation* (2026) | 0,5936 |
| 4 | *Escape Plan* (2013) | 0,5098 | *Journey to the Center of the Earth* (2008) | 0,5903 |
| 5 | *The Taking of Pelham 1 2 3* (2009) | 0,5065 | *The Martian* (2015) | 0,5789 |

Phần lớn kết quả cùng chủ đề (khoa học viễn tưởng, giật gân trí tuệ, không gian). *Alien Spa* và *Alienation* (2026)
có văn bản chỉ khoảng 300 ký tự, nên phần tên phim và thể loại chiếm tỷ trọng lớn — đúng giới hạn nêu ở mục 2.
Tái lập: `python -m src.06_semantic_search.run --like "Inception" --year 2010 --top-k 5`.
