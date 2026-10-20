# P06 — Phạm vi corpus cho tìm kiếm ngữ nghĩa

**Trạng thái:** quyết định tạm thời (release-01, chỉ dùng TMDB 2026).
Đề xuất mở rộng ở mục 4 cần chốt với nhóm trước release-02.

---

## 1. Vì sao phải chốt phạm vi

Spec P06 và `docs/01_p01/01_business_formulation.md` mô tả corpus là `dim_movie` (96.187 phim).
Số liệu thực tế trong `data/03_gold/dim_movie.parquet` không như vậy: cột văn bản
chỉ tồn tại ở một nửa bảng.

| `catalog_source` | Số phim | `overview` | `tagline` | `genres` | `runtime` |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `tmdb_2026` | 8.764 | ✅ 8.764 | ✅ 8.764 | ✅ 7.965 | ✅ |
| `movielens_archive` | 87.423 | ❌ NULL 100% | ❌ NULL 100% | ❌ 0 | ❌ 0 |

Nhóm 87.423 phim MovieLens archive chỉ có `title` và `original_title` — không có
một trường văn bản nào để nhúng. Vì vậy corpus semantic **không thể** là 96.187 phim.

## 2. Corpus release-01

**7.758 phim**, sinh bởi `src/06_semantic_search/corpus.py::load_corpus`.

Bộ lọc đang áp dụng:

- `catalog_source = 'tmdb_2026'`
- `overview IS NOT NULL AND length(trim(overview)) >= 30` (loại 957 dòng overview rỗng)

Thống kê đo được:

| Chỉ số | Giá trị |
| :--- | ---: |
| Số phim | 7.758 |
| Có `genres` | 7.107 (91,6%) |
| Có `tagline` | 2.477 (31,9%) |
| Độ dài `overview` trung bình | 261,1 ký tự |
| Độ dài văn bản nhúng trung bình | 318,3 ký tự |

Văn bản đưa vào Sentence-BERT (`compose_text`):

```text
{title} ({release_year}) Genres: {genres}. {tagline} {overview}
```

## 3. Giới hạn của release-01 — phải nói rõ trong báo cáo

1. **Toàn bộ corpus là phim năm 2026.** `release_date` chỉ nằm trong
   2026-01-01..2026-12-31; `release_year` = 2026 cho cả 7.758 dòng. Trong đó
   8.203 phim `Released`, còn lại `Post Production` / `In Production` / `Planned`.
2. **Không demo được kịch bản Persona 1** trong `docs/01_p01/01_business_formulation.md`
   ("nhập *Interstellar* → nhận *Arrival*, *Contact*"): cả ba phim đều thuộc nhóm
   archive, `overview` NULL, không nằm trong corpus.
3. **Không có phim kinh điển để đối chiếu chất lượng.** Mọi truy vấn đều trả về
   phim 2026 ít tên tuổi, khó đánh giá bằng mắt thường.
4. **160 tựa phim bị trùng** trong corpus (khác `movie_key`), nên tra cứu theo
   `title` phải dùng `movie_key` làm định danh chính.

## 4. Đề xuất mở rộng (chờ chốt với nhóm)

Nguồn văn bản thay thế duy nhất còn lại trong lakehouse là
`data/02_silver/silver_tags.parquet`:

| Chỉ số | Giá trị |
| :--- | ---: |
| Tổng số tag | 2.000.049 |
| Số phim có tag | 51.323 |
| Tag trung bình / phim | 10,3 |
| Số phim archive khớp được qua `movielens_movie_id` | 51.259 |

**Đánh đổi:** corpus mở rộng lên ~59.000 phim và phủ được phim kinh điển
(*Pulp Fiction* 6.697 tag, *Inception* 6.568 tag, *The Matrix* 5.722 tag) — nhưng
tag là chuỗi thô, nhiễu và không phải văn xuôi:

```text
animated, friendship, fun, antenna, fanciful, unny, encouragement,
rejection, globe, affection, playskool, "lifting a female into the air"
```

Ba phương án để nhóm chọn:

| Phương án | Corpus | Chất lượng ngữ nghĩa | Rủi ro |
| :--- | ---: | :--- | :--- |
| **A. Giữ nguyên** | 7.758 | Cao (văn xuôi thật) | Demo hẹp, chỉ phim 2026 |
| **B. TMDB + tags** | ~59.000 | Trung bình, lệch giữa 2 nhóm | Phim archive xếp hạng kém hơn có hệ thống |
| **C. Hai chỉ mục tách biệt** | 7.758 + 51.259 | Cao ở chỉ mục TMDB | Phức tạp hơn cho P09, phải chọn chỉ mục khi truy vấn |

Phương án **C** giữ được chất lượng của release-01 mà vẫn phủ phim cũ; đổi lại P09
phải gọi đúng chỉ mục. Cần chốt trước khi P09 bắt đầu tích hợp.

**Lưu ý phụ thuộc:** `silver_tags` là bảng P05 đang khai thác (BERTopic). Nếu chọn
B hoặc C, cần thống nhất với P05 về cách dùng chung để tránh trùng lặp công việc.

## 5. Ghi chú kỹ thuật

- `data/movie_lakehouse.duckdb` chứa 75 VIEW trỏ path tuyệt đối ổ D của máy
  upstream (`D:/Hust/...`), nên **mọi truy vấn qua file này đều lỗi** trên máy
  khác. P06 đọc thẳng Parquet qua `read_parquet(...)`.
- Embedding lưu ở `src/06_semantic_search/artifacts/` (đã gitignore), sinh lại bằng
  `python -m src.06_semantic_search.run --rebuild`.
