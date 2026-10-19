# Chuẩn hóa tags và chọn đại diện

## Quy tắc nền

1. Đọc raw Bronze events với `tag`, `movielens_user_id`, `movielens_movie_id`.
2. Soft normalize bằng Unicode NFKC, casefold, strip và gộp khoảng trắng. Giữ dấu câu trong soft text.
3. Hard key nền giữ chữ/số Unicode, bỏ dấu câu/khoảng trắng, giữ dấu tiếng Việt.
4. Áp dụng ngoại lệ trong `studies/semantic/tag_policy.csv` qua `tag_policy.py` để quyết định key/display khi có quy tắc đã duyệt.
5. Mặc định chọn đại diện theo distinct users giảm dần, event count giảm dần, rồi soft tag tăng dần. User lặp nhiều events chỉ tính một lần cho mỗi variant.
6. Support của key là hợp các users thuộc các variants, không cộng các user counts. User thiếu ID không được coi như một user giả. Events có key rỗng bị loại và audit.

Nguồn không bị sửa. `tag_original` và `tag_soft` giữ provenance trong xử lý. Tag kỹ thuật/ghi chú vẫn tồn tại nếu hợp lệ; không có blacklist nội dung hoặc ngưỡng user support tự động.

## Ngoại lệ và sửa display

Policy chỉ áp dụng cho tag khớp quy tắc; tag mới vẫn đi theo quy tắc nền. Không coi danh sách ngoại lệ hiện có là xác nhận nghĩa của toàn bộ dữ liệu tương lai.

| Loại | Xử lý |
| --- | --- |
| `split_group` | Dùng key riêng; namespace `p05review:` tránh gộp lại khi xóa ký hiệu |
| `normalize_spelling` | Dùng display đã duyệt; key tính từ display sửa |
| `repair_encoding` | Giữ đại diện đã được ghi trong policy, không tự đoán tên từ chuỗi hỏng |
| `review_context`, `review_alias` | Chưa có thay thế cụ thể; giữ cách nhóm/chọn đại diện mặc định |

Ví dụ: `3`, `:3`, `<3` cần phân biệt; `s word`/`s-word` khác `sword`; `alternating time lines` có thể chuẩn hóa thành `alternating timelines` nhưng không gộp thành `alternative timeline`.

FilmAffinity được chuẩn hóa theo thang 1–10: nhận dấu phẩy/chấm thập phân; số nguyên 11–100 được chia 10, ví dụ `55 filmaffinity` thành `5.5-filmaffinity`. Giá trị ngoài phạm vi quy tắc giữ nguyên để review. Khóa điểm có namespace riêng để bảo toàn giá trị số.

Ngoại lệ sửa display không sửa `tag_soft`, nên vẫn đếm support từ variants nguồn. `tag_selected_by_support` và `representative_policy` giúp phân biệt lựa chọn theo support với display ghi đè. Nếu display không tồn tại nguyên dạng trong nguồn thì các dòng `is_representative` của nhóm có thể đều false.

## Chạy và artifacts

```bash
python src/05_nlp_movie_absa/studies/semantic/tag_filter.py \
  --input data/01_bronze/bronze_raw_movielens_tags.parquet \
  --output-dir src/05_nlp_movie_absa/outputs/runs/filter_example
```

| Artifact | Nội dung |
| --- | --- |
| `canonical_tags.parquet` | Một dòng/key, tag đại diện và support |
| `tag_variants.parquet` | Các soft variants, support, key trước policy và đại diện |
| `movie_tag_counts.parquet` | Aggregate theo MovieLens movie ID, key và tag |
| `rejected_variants.parquet` | Biến thể bị loại và số events |
| `tag_policy_audit.csv` | Quy tắc ngoại lệ thực sự khớp dữ liệu |
| `filter_metrics.json` | Counts, source hash, policy version/hash và quy tắc |

Không xuất raw user IDs trong các bảng aggregate. Semantic và ablation tự gọi filter trước khi tạo corpus; không cần tạo output filter riêng trước khi chạy chúng.

## Review và thay đổi policy

Lọc key có nhiều soft variants; ưu tiên ký hiệu mang nghĩa, số thập phân và cách tách từ có thể khác nghĩa. Đây là danh sách ứng viên, không phải mọi nhóm đều sai. Xem ngữ cảnh khi cần, ghi quyết định và version policy. Thay policy rồi chạy lại thí nghiệm vào thư mục mới; kết quả `COMPLETE` đã có không tự đổi theo code.
