# P09 — Hệ gợi ý phim lai hai tầng

P09 hợp nhất nhãn và chủ đề từ P05, vector cốt truyện từ P06, sở thích SVD từ P07 và quan hệ xem kèm từ P08. `HybridMovieRecommenderAPI` bàn giao cho Phân hệ 1 của P10 danh sách Top-K, điểm GBDT và giải thích TreeSHAP bằng tiếng Việt.

## Chạy thử trên dashboard

Chuẩn bị Silver/Gold và môi trường Python theo [hướng dẫn sử dụng hệ thống](../../HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md). Gói P05 và dữ liệu bàn giao P08 nằm trong repo. Để thử đầy đủ tìm kiếm bằng mô tả và cá nhân hóa P07, chuẩn bị chỉ mục P06 và `svd_model.npz` theo mục khởi tạo artifact trong hướng dẫn đó.

Chạy từ thư mục gốc của repo.

```powershell
python -m streamlit run src/10_web_dashboard/app.py
```

Mở Phân hệ 1, nhập `Inception` và chọn Top-5. Kiểm tra các thẻ phim, lý do gợi ý và thông báo nguồn đang chạy. Danh sách và thứ tự phim có thể thay đổi theo snapshot và artifact đang nạp.

| Dấu hiệu | Chế độ |
| --- | --- |
| `engine_source=p09_hybrid_gbdt`, `svd_source=p07_full` | P09 chạy GBDT và TreeSHAP với mô hình SVD P07 đầy đủ. |
| `engine_source=p09_hybrid_gbdt`, `svd_source=p09_svd_fallback` | P09 vẫn chạy GBDT và TreeSHAP, dùng mô hình SVD dự phòng. |
| `engine_source=fallback_heuristic` | P10 dùng cơ chế gợi ý theo quy tắc của dashboard khi API P09 chưa trả kết quả. |

## Đọc benchmark

[Tệp đối sánh hiện có](../../src/09_hybrid_recommender/artifacts/p09_evaluation_metrics.json) ghi kết quả trên tám kịch bản nội bộ. Các phim mẫu giao với danh sách dùng để tạo cặp huấn luyện GBDT, và các mô hình tạo ứng viên theo các cách khác nhau. Dùng kết quả để mô tả ca thử nội bộ. Khi so sánh chất lượng tổng quát, cần tập kiểm thử độc lập và ghi rõ nguồn dữ liệu cùng danh mục ứng viên. Các giá trị p50/p95 cố định trong báo cáo cũ cần phép đo trực tiếp để nghiệm thu SLA.
