# Tổng quan nghiên cứu phục vụ P04

## Phạm vi

Tài liệu này tóm tắt một số công trình liên quan đến dự đoán doanh thu và lựa chọn thuật toán, không phải khảo sát hệ thống toàn bộ lĩnh vực. Các nghiên cứu sử dụng dữ liệu, thời điểm dự đoán và thước đo khác nhau; không so sánh trực tiếp chỉ số của chúng với P04.

## Dự đoán phòng vé

| Công trình | Cách tiếp cận và liên hệ với P04 |
| --- | --- |
| Parimi và Caragea (2013), [Pre-release Box-Office Success Prediction for Motion Pictures](https://doi.org/10.1007/978-3-642-39712-7_44) | Phân loại mức doanh thu trước phát hành và khai thác mạng liên kết giữa các phim. Nhãn theo nhóm doanh thu của bài báo khác nhãn ROI ≥ 2,5 trong P04. Nếu đưa quan hệ diễn viên hay franchise vào P04, cần chứng minh mỗi liên kết và dữ liệu dùng tạo đặc trưng đã có tại thời điểm dự báo. |
| Asur và Huberman (2010), [Predicting the Future with Social Media](https://arxiv.org/abs/1003.5699) | Khảo sát thông tin thảo luận trên Twitter để dự báo doanh thu. P04 hiện không có dữ liệu tín hiệu mạng xã hội được lưu theo thời điểm; không thể suy ra cải thiện tương tự nếu chưa thu thập và thử nghiệm nguồn phù hợp. |
| Liu (2006), [Word of Mouth for Movies: Its Dynamics and Impact on Box Office Revenue](https://journals.sagepub.com/doi/10.1509/jmkg.70.3.074) | Phân tích thảo luận trước và sau phát hành cùng doanh thu tổng, doanh thu theo tuần. Nghiên cứu gợi ý thông tin thảo luận hữu ích để giải thích doanh thu; tín hiệu sau phát hành không được sử dụng cho bài toán dự báo trước phát hành. |

Các nghiên cứu trên minh họa các thời điểm và mục tiêu khác nhau: dự đoán trước phát hành, dự đoán trong thời gian chiếu và giải thích doanh thu không phải cùng một bài toán. Điểm đánh giá, lượng thảo luận hay doanh thu được thu sau cutoff sẽ gây rò rỉ thông tin nếu dùng để dự đoán trước cutoff.

## Thuật toán và cách P04 áp dụng

- [LightGBM](https://proceedings.neurips.cc/paper_files/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html), Ke và cộng sự (2017), là phương pháp tăng cường cây quyết định với các kỹ thuật GOSS và EFB nhằm cải thiện hiệu quả xử lý. Tốc độ hay kết quả trên bộ dữ liệu của bài báo không bảo đảm kết quả tốt hơn với dữ liệu P04.
- [CatBoost](https://proceedings.neurips.cc/paper/2018/hash/14491b756b3a51daac41c24863285549-Abstract.html), Prokhorenkova và cộng sự (2018), đề xuất *ordered boosting* và xử lý biến phân loại để giảm một dạng thiên lệch do rò rỉ nhãn trong huấn luyện. Kỹ thuật này không thay thế việc xác minh dữ liệu đầu vào đã sẵn có trước ngày dự đoán.
- [XGBoost](https://arxiv.org/abs/1603.02754), Chen và Guestrin (2016), là hệ thống tăng cường cây có hỗ trợ dữ liệu thưa và thiết kế mở rộng quy mô. P04 đã so sánh một cấu hình mặc định; kết quả không đại diện cho mọi cấu hình có thể có.
- [Optuna](https://doi.org/10.1145/3292500.3330701), Akiba và cộng sự (2019), hỗ trợ xác định không gian tìm kiếm, thử tham số và dừng sớm các thử nghiệm. Tìm kiếm hữu hạn trong P04 giúp khảo sát một số cấu hình, không bảo đảm tìm được nghiệm toàn cục.

P04 đã so sánh một số cấu hình hồi quy trên ba fold thời gian trong train, với xử lý dữ liệu thiếu được học riêng theo từng fold. Bundle hiện chọn Ridge cho `log1p(revenue)` và Logistic cho nhãn ROI. Trong so sánh theo MAE USD của các cấu hình mặc định được ghi trong [báo cáo P04](BAO_CAO_P04.md), Ridge có kết quả tốt hơn ba mô hình cây đã nêu; điều này chỉ đúng trong phạm vi phép thử và dữ liệu đó. Ngưỡng ROI và lựa chọn mô hình được thực hiện trên cùng các fold, vì vậy kết quả chọn có thể lạc quan.

## Điều kiện áp dụng và giới hạn

1. **Thời điểm thông tin:** P02 đang đánh dấu các đặc trưng là `CANDIDATE_UNVERIFIED`. Cần lịch sử ghi nhận hoặc snapshot có mốc thời gian trước cutoff cho từng phim để xác nhận khả năng dùng trước phát hành. Ngày phát hành của một phim cũ không đủ chứng minh doanh thu cuối cùng của phim đó đã được biết tại cutoff của phim mới.
2. **Star Power và franchise:** hiện là khảo sát, chưa nằm trong mô hình bàn giao. Chỉ so sánh có và không có các nhóm đặc trưng khi có mapping đủ tin cậy, đủ độ phủ và dữ liệu lịch sử đúng cutoff; không diễn giải chênh lệch như quan hệ nhân quả.
3. **Đánh giá độc lập:** validation và test cũ đã được xem; khi có dữ liệu phù hợp, cần xác định trước cutoff, nguồn, chỉ số và cách chọn mô hình, sau đó đánh giá trên một giai đoạn hoặc tập độc lập mới. Phải báo cáo cả chênh lệch nguồn và dữ liệu thiếu.
4. **Ý nghĩa ROI:** P04 phân loại `(revenue - budget) / budget ≥ 2,5`; đây là tỷ lệ dựa trên doanh thu phòng vé và kinh phí sản xuất, không phải lợi nhuận ròng. Hai mô hình dự đoán doanh thu và phân loại ROI hoạt động riêng.

Thông tin dữ liệu, kết quả và cách tái lập của phiên bản hiện tại nằm trong [báo cáo P04](BAO_CAO_P04.md) và [hướng dẫn P04](README.md).
