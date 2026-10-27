# P06 — Phạm vi corpus cho tìm kiếm ngữ nghĩa

**Trạng thái:** ✅ Đã hoàn thiện và chuẩn hóa (10.795 phim có văn bản cốt truyện phong phú từ năm 1920–2026).

---

## 1. Bối cảnh & Phân định phạm vi dữ liệu trong Lakehouse

Theo thiết kế Star Schema tầng Gold (`dim_movie.parquet`), tổng cộng có 96.187 bản ghi phim được phân chia thành 2 phân mảnh rõ rệt:

| `catalog_source` | Số phim | `overview` | `omdb_plot` | `directors` | `top_cast` | `genres` | Phạm vi năm |
| :--- | ---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `tmdb_2026` (TMDB + OMDb) | 11.757 | ✅ 11.757 | ✅ 2.200 | ✅ 10.585 | ✅ 10.297 | ✅ 10.141 | **1920–2026 (100 năm)** |
| `movielens_archive` | 84.430 | ❌ NULL 100% | ❌ NULL 100% | ❌ NULL | ❌ NULL | ❌ NULL | 1874–2026 |

- Phân mảnh `movielens_archive` (84.430 dòng) chỉ lưu giữ tiêu đề gốc từ tập MovieLens 32M phục vụ phân rã ma trận tương tác User–Item (SVD của P07). Những dòng này hoàn toàn không có tóm tắt kịch bản. Việc nhúng một chuỗi chỉ có tên phim sẽ làm biến dạng không gian ngữ nghĩa và sinh vector nhiễu.
- Phân mảnh `tmdb_2026` kết hợp dữ liệu Silver từ OMDb chứa siêu dữ liệu văn bản dày đặc của **11.757 tác phẩm** trải dài suốt một thế kỷ lịch sử điện ảnh (1920 đến 2026).

## 2. Tiêu chí chọn lọc & Quy mô Corpus P06

Corpus tìm kiếm ngữ nghĩa P06 thu thập toàn bộ các phim thỏa mãn điều kiện có văn bản kịch bản thực sự:
- Thuộc phân mảnh có siêu dữ liệu văn bản (`catalog_source = 'tmdb_2026'`)
- Có `overview` TMDB hợp lệ ($\ge 30$ ký tự) **hoặc** có `plot` OMDb hợp lệ ($\ge 30$ ký tự).

### Thống kê đo được trên dữ liệu thực tế:

| Chỉ số thống kê | Giá trị đo được |
| :--- | ---: |
| **Tổng số phim đưa vào corpus** | **10.795 phim** |
| Phim có danh mục thể loại (`genres`) | 10.141 (93,9%) |
| Phim có thông tin đạo diễn (`directors`) | 10.585 (98,1%) |
| Phim có top 3 diễn viên chính (`top_cast`) | 10.297 (95,4%) |
| Phim có câu khẩu hiệu (`tagline`) | 5.418 (50,2%) |
| Phim được bổ sung cốt truyện OMDb (`omdb_plot`) | 2.200 (20,4%) |
| Phim có từ khóa nhãn cộng đồng MovieLens (`user_tags`) | 2.993 (27,7%) |
| Độ dài văn bản nhúng trung bình | 474,2 ký tự (~85 tokens) |
| Độ dài tóm tắt kịch bản trung bình | 264,2 ký tự |
| Khoảng năm phát hành | **1920 – 2026 (100 năm điện ảnh)** |
| Số lượng năm phát hành phân biệt | 100 năm |
| Số tựa phim trùng tên cần phân giải | 283 trường hợp |

## 3. Cấu trúc văn bản đưa vào Sentence-BERT (`compose_text`)

Để đảm bảo vector nhúng nắm bắt toàn diện cả bản sắc nghệ thuật lẫn chiều sâu cốt truyện, văn bản được ghép theo thứ tự cấu trúc:

```text
{title} ({release_year}) Genres: {genres}. Directed by {directors}. Starring: {top_cast}. Keywords: {user_tags}. {tagline}. {overview} {omdb_plot_if_distinct}
```

- **Tiêu đề & Năm phát hành:** Định vị danh tính tác phẩm.
- **Thể loại & Đạo diễn & Diễn viên:** Neo giữ phong cách điện ảnh (ví dụ: các tác phẩm của đạo diễn Christopher Nolan, Denis Villeneuve, Martin Scorsese sẽ có độ gần tự nhiên trong không gian ẩn).
- **Từ khóa nhãn MovieLens:** Bổ sung các khái niệm phong cách cô đọng do người dùng gán (*mindfuck, twist ending, time travel, visually stunning, atmospheric*).
- **Tagline & Overview TMDB + Plot OMDb:** Cung cấp diễn biến kịch bản chi tiết.

## 4. Giải pháp phân giải trùng tên (Disambiguation)

Trong 10.795 phim có 283 trường hợp tựa phim trùng nhau (ví dụ: *Arrival* có cả bản 2016 của Denis Villeneuve và bản phim 2026; *Contact* có cả bản 1997 của Robert Zemeckis và bản 2026).

P06 cung cấp cơ chế phân giải chính xác:
1. `resolve_title(title, release_year=YYYY)`: Lọc chính xác theo năm phát hành.
2. Tự động bóc tách năm nếu người dùng gõ cú pháp `"Arrival (2016)"` hoặc `"Contact (1997)"`.
3. Nếu không truyền năm, hệ thống ưu tiên bản phim có đầy đủ thông tin làm giàu (OMDb plot, tags) hoặc `movie_key` chuẩn thay vì chọn ngẫu nhiên.

## 5. Kịch bản ứng dụng & Đối chiếu chất lượng thực tế

Nhờ mở rộng corpus lên 10.795 phim (1920–2026), P06 đáp ứng xuất sắc cả 2 kịch bản trọng tâm của đề tài:
1. **Kịch bản Persona 1 (Không gian khoa học viễn tưởng & Triết lý thời gian):**
   - Truy vấn: *Interstellar (2014)* $\to$ Hệ thống tìm ra chính xác các tác phẩm kinh điển tương đồng: *Arrival (2016)*, *Contact (1997)*, *2001: A Space Odyssey (1968)*, *The Martian (2015)*.
2. **Kịch bản Khám phá tầng nấc tâm lý & Ảo ảnh thực tại:**
   - Truy vấn: *Inception (2010)* $\to$ Hệ thống gợi ý: *The Prestige (2006)*, *Memento (2000)*, *Shutter Island (2010)*, *The Matrix (1999)*.
