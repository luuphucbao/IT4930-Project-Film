# Checklist vận hành và nghiệm thu P05

Checklist áp dụng cho **mỗi thí nghiệm cần bàn giao**. Đây là tiêu chí kiểm tra, không phải bản ghi hoàn thành của một người hoặc một lần chạy. Đánh dấu theo bằng chứng của run được chọn; dữ liệu/nguồn/policy đổi thì kiểm tra lại các mục liên quan.

## Chuẩn bị

- [ ] Môi trường Python đáp ứng requirements; chạy được tests phù hợp.
- [ ] Đầu vào study được chọn tồn tại và đúng schema; xác định provenance/phiên bản nguồn.
- [ ] Output đích rỗng hoặc dùng run directory mới.
- [ ] Encoder/model revision, thiết bị, sampling/split/model seeds và limits được ghi rõ.
- [ ] Annotation sentiment có nhãn hợp lệ, không trùng key giữa hai tập; trạng thái review có bằng chứng.

## Tag filter và semantic

- [ ] Kiểm tra event accounting, support union, canonical keys duy nhất và source hash.
- [ ] Đọc policy audit; review collisions có nguy cơ mất nghĩa và tránh sửa đoán.
- [ ] Corpus/split/reference dùng chung giữa mô hình; train-only vocabulary/IDF/model fitting theo protocol.
- [ ] LDA/NMF dùng K cấu hình; BERTopic giữ K tự nhiên và noise riêng.
- [ ] Đọc coherence cùng keyword coverage, số topic đủ hỗ trợ, diversity và noise.
- [ ] Review topics/tag/phim đại diện; không gán nhãn nghệ thuật nếu không có bằng chứng.
- [ ] Nếu chạy nhiều seed: xác nhận input/split/reference cố định, báo mean/SD/support và ARI.

## Ablation A1–A3

- [ ] Cùng tập tag cố định/order/reference qua variants và seeds.
- [ ] A1 giữ clustering config/weighting; có UMAP-2d đối chứng t-SNE-2d.
- [ ] A2 giữ labels/raw counts; kiểm tra hash labels và không tính alias như fit độc lập.
- [ ] A3 đánh giá cùng tag list, match_k từng seed và ghi SKIPPED khi không đủ điều kiện.
- [ ] Báo hai loại coherence reference, geometry gốc, coverage, ARI/support và thời gian.
- [ ] Giới hạn kết luận theo intrinsic protocol, quy mô mẫu và bias reference.

## Sentiment

- [ ] Không có leakage theo hard key; preprocessing/head chỉ fit train.
- [ ] Báo accuracy, Macro-F1, balanced accuracy, MCC và chỉ số/support từng lớp.
- [ ] Review confusion/errors; nêu giới hạn lớp ít mẫu và candidate-selection bias.
- [ ] Không gộp dataset có giao thành test độc lập hoặc dùng predictions làm gold.
- [ ] Khi cần tái lập: tải checkpoints tin cậy và đối chiếu predictions.

## Prestige và nguồn

- [ ] Kiểm tra missing/parse status và phạm vi title/year của từng nguồn.
- [ ] Phân biệt thiếu giao nguồn, không có alias, lệch năm và ambiguous/conflicting matches.
- [ ] Counts chưa biết giữ null; không cộng đúp Oscar/named/generic awards.
- [ ] Ghi quyết định review gắn với snapshot và căn cứ nguồn, không hard-code phim cho dữ liệu tương lai.
- [ ] Giải thích CPI heuristic, CPI null khi thiếu evidence, base chỉ áp dụng với evidence, correlation support và sensitivity theo coverage.
- [ ] Không gọi source disagreement là parser accuracy hoặc CPI là gold artistic ranking.

## Báo cáo và bàn giao

- [ ] Run COMPLETE; inventory/source/child hashes được kiểm tra theo contract.
- [ ] Bảng/hình lấy từ cùng run; caption phân biệt keyword coverage và assigned coverage.
- [ ] Trích dẫn thuật toán/nguồn phù hợp; không biến mục tiêu kế hoạch thành số đã đo.
- [ ] Protocol split được nêu đúng; không tuyên bố temporal/independent test nếu chưa thực hiện.
- [ ] PDF build thành công; kiểm tra hình, bảng dài, font, ngắt trang và tham chiếu.
- [ ] Gói bàn giao có schema/khóa/order/provenance và hướng dẫn tái lập bằng đường dẫn tương đối.

## Tích hợp tùy nhu cầu

- [ ] Nếu bên nhận dùng khác hệ ID, chốt khóa rồi kiểm tra mapping/cardinality.
- [ ] Nếu cần sentiment cấp phim, thống nhất cách tổng hợp tag scores.
- [ ] Nếu dọn outputs, lưu nguồn/annotation/policy và ghi chú không tự sinh lại trước.

Các mục tích hợp tùy nhu cầu không phải yêu cầu bắt buộc để chạy các study độc lập. Kết quả kiểm tra cụ thể thuộc manifest, audit và report của run, không được hard-code vào checklist này.
