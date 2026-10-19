# Khóa dữ liệu và tích hợp kết quả

Các study chạy độc lập. Chỉ cần chuyển hệ ID khi bên nhận nối dữ liệu cấp phim bằng hệ khóa khác; không cần tạo mapping mới để hoàn thành từng study.

| Artifact | Grain / khóa |
| --- | --- |
| Canonical tags / sentiment tag labels | `tag_key` |
| Movie-tag counts | MovieLens movie ID và `tag_key` |
| Semantic corpus/assignments | `document_id` = MovieLens movie ID |
| Prestige | IMDb ID, TMDB ID và `movie_key` dựa trên TMDB |
| Gold catalog | Kiểm tra schema/provenance của nguồn catalog trước khi chọn khóa |

**Key tag cũng cần đối chiếu policy:** sentiment hiện tính lại key bằng hard normalization nền; semantic có thể dùng key ngoại lệ. Không mặc định mọi `tag_key` của hai study ghép trực tiếp được. Khi cần nối, dùng variants/policy để tạo quan hệ từ văn bản annotation sang canonical key phù hợp và kiểm tra ambiguity.

Không đổi tên một loại ID thành loại khác để giả làm mapping. Nếu bên nhận đã dùng MovieLens ID thì nối trực tiếp semantic theo `document_id`. Sentiment ở cấp tag; muốn điểm cấp phim cần thống nhất quy tắc tổng hợp qua movie–tag, không chỉ nối khóa.

## Khi cần mapping

Ưu tiên bảng links/IDs được nguồn cung cấp hoặc mapping đã kiểm tra trong Silver/Gold. Tên/năm chỉ dùng kiểm tra chéo hoặc tìm ứng viên có review; tên giống nhau không đủ xác nhận cùng phim, tên khác nhau không tự chứng minh nối sai.

Kiểm tra định dạng/null, một-nhiều và nhiều-nhiều, key đích tồn tại, xung đột giữa nguồn và số dòng sau join. Tách thiếu mapping khỏi có mapping nhưng không có record OMDb/prestige. Missing CPI không được tự thay bằng base score.

Tiện ích audit local:

```bash
python src/05_nlp_movie_absa/audit_movie_mapping.py \
  --root . \
  --output-dir src/05_nlp_movie_absa/outputs/runs/mapping_example
```

Script đọc các file local Gold/Silver/Bronze và corpus/prestige ở output mặc định. Cần các nguồn đó tồn tại trước khi chạy; đây không phải bước bắt buộc của runner. Kiểm tra cấu hình script nếu dùng run ở directory khác. Gold/Silver có thể cùng upstream, nên đồng thuận giữa chúng là kiểm tra nhất quán, không phải xác minh độc lập.

## Bàn giao

Chốt trước grain/khóa, schema và ý nghĩa null/status với bên nhận. Kèm manifest, phiên bản policy/encoder, thứ tự corpus/embeddings và ví dụ join có kiểm tra cardinality. Chỉ copy đường dẫn máy cục bộ không tạo thành gói bàn giao; chọn artifacts cần thiết và dùng đường dẫn tương đối trong gói.
