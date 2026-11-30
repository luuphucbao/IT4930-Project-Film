# Tổng quan nghiên cứu và cơ sở phương pháp P04

**Nguyễn Đức Nguyên - 202416305.** Tài liệu giải thích lựa chọn phương pháp; số liệu P04 lấy từ [JSON thực nghiệm](ket_qua_validation.json), không sao chép kết quả bài báo thành kết quả dự án. Đây là tổng quan chọn lọc, không phải khảo sát hệ thống.

## 1. Dự đoán phòng vé và thời điểm thông tin

| Nguồn gốc | Liên hệ với P04 |
| --- | --- |
| [Asur & Huberman (2010), Predicting the Future with Social Media](https://arxiv.org/abs/1003.5699) | Nghiên cứu tín hiệu mạng xã hội cho doanh thu. P04 chưa có snapshot thảo luận theo thời điểm; không suy ra mức cải thiện tương tự. |
| [Liu (2006), Word of Mouth for Movies](https://journals.sagepub.com/doi/10.1509/jmkg.70.3.074) | Phân biệt thông tin trước/sau công chiếu. Dữ liệu sau cutoff không được dùng như đầu vào tiền phát hành. |
| [Parimi & Caragea (2013), Pre-release Box-Office Success Prediction](https://doi.org/10.1007/978-3-642-39712-7_44) | Bài toán phân loại doanh thu khác nhãn ROI của nhóm; quan hệ diễn viên chỉ hữu ích cho dự báo khi định danh và thời điểm khả dụng phù hợp. |

Đặc trưng mang tên tiền phát hành chưa đủ chứng minh đã được biết trước công chiếu. Ngày phát hành của phim cũ không đồng nghĩa doanh thu cuối cùng của phim đó đã được công bố. P04 kiểm soát nhãn theo năm nhưng vẫn công bố trạng thái hồi cứu.

## 2. Thuật toán và vai trò thực tế

| Phương pháp/tài liệu gốc | Cách áp dụng và giới hạn |
| --- | --- |
| [LightGBM, Ke et al. (2017)](https://proceedings.neurips.cc/paper_files/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html) | Cây tăng cường cho hồi quy Huber trên phần dư log doanh thu và phân loại hòa vốn. Chất lượng phải đo trên dữ liệu P04. |
| [CatBoost, Prokhorenkova et al. (2018)](https://proceedings.neurips.cc/paper/2018/hash/14491b756b3a51daac41c24863285549-Abstract.html) | Chốt cho ROI ≥ 1 và ROI ≥ 2,5. Ordered boosting không thay thế kiểm soát thời gian giữa phim. |
| [XGBoost, Chen & Guestrin (2016)](https://arxiv.org/abs/1603.02754) | Một họ đối chứng trong benchmark; không kết luận cho mọi cấu hình. |
| [Optuna, Akiba et al. (2019)](https://doi.org/10.1145/3292500.3330701) | Tìm tham số hữu hạn trên forward folds train; không bảo đảm tối ưu toàn cục. |
| [SHAP, Lundberg & Lee (2017)](https://arxiv.org/abs/1705.07874) | Giải thích đầu ra mô hình. P09 nhận cây thật và X biến đổi; đóng góp không phải tác động nhân quả. |
| [Conformalized Quantile Regression, Romano et al. (2019)](https://arxiv.org/abs/1905.03222) | Cơ sở cho khoảng quantile/CQR. Với dữ liệu thời gian lệch phân phối, P04 chỉ công bố coverage thực nghiệm, không khẳng định bảo đảm tương lai. |

Ridge/Logistic, Dummy và Random Forest là đối chứng cần giữ để biết mô hình phức tạp có ích trong điều kiện nào. Bản bàn giao hiện tại đã chuyển sang GBDT; các bảng Ridge/Logistic cũ thuộc lịch sử, không mô tả phiên bản đang chạy.

## 3. Kiểm soát thời gian và thống kê

Imputer, prior, calibration và ngưỡng chỉ fit trên phần train của từng lát cắt. HistoricalEntityEncoder dùng các phim `year < t` và shrinkage về trung bình lịch sử, không lấy trung bình toàn kho chứa phim tương lai. Star Power, hãng và franchise đã có trong schema; coverage không phải chứng nhận point-in-time.

Kiểm định t ghép cặp của bản chọn có p thô 0,03734 trên 1.604 phim train OOF trước smearing. Đây là kết quả thăm dò sau nhiều lựa chọn, chưa hiệu chỉnh toàn bộ tìm kiếm; giả định độc lập có thể không đúng. Không coi đó là xác nhận trên test mới. CI benchmark bootstrap 500 lần theo tám khối năm validation, có điều kiện trên các model đã fit.

## 4. Giải thích kết quả đúng phạm vi

Bản `studio_refinement_train_oof` đạt 20/21 phép so sánh; tỷ lệ 95,24% không phải độ chính xác dự đoán. F1 hòa vốn còn bằng baseline luôn dương (0,9513). F1 bom tấn đã tăng lên 0,6577 và vượt Logistic 0,6483. Cải thiện này gồm lịch sử hãng, phối hợp mô hình và hiệu chỉnh; chưa tách riêng tác động của từng thành phần. Gain đo chia nhánh cây phần dư, permutation nhóm đo thay đổi lỗi toàn mô hình; hai loại importance không được đổi thành hệ số nhân quả. Star Power có permutation nhỏ so với dao động, không đủ để tuyên bố ảnh hưởng mạnh. Franchise có tín hiệu trong phép hoán vị nhưng chưa có ablation phù hợp tách riêng lợi ích.

Biểu đồ phần dư theo thập kỷ/thể loại giúp chẩn đoán cohort, không chứng minh CPI/thể loại là nguyên nhân cải thiện. What-if là phản ứng mô hình khi thay đầu vào, không phải kết quả can thiệp thực tế. ROI dự án không bao gồm toàn bộ chi phí và chia sẻ doanh thu nên khác lợi nhuận ròng.

## 5. Điều kiện để kết luận mạnh hơn

Ưu tiên bằng chứng thời điểm ghi nhận, mapping đáng tin cậy và tập đánh giá độc lập mới. Định trước cách chọn/chỉ số/cutoff, thực hiện ablation cùng split và không học từ validation/test. Cho tới khi có bằng chứng mới, giữ nguyên tiêu chí F1 hòa vốn chưa đạt và các giới hạn hồi cứu. [Báo cáo P04](BAO_CAO_P04.md) trình bày số liệu; [README](README.md) mô tả API và cách chạy.

## 6. Đánh giá khi giao diện thiếu metadata

Chỉ số trên đặc trưng đầy đủ không đại diện cho form nhập ít thông tin. Bản sửa `input-repair-v1` đánh giá riêng các view complete/basic/minimal của cùng phim. Các bản sao metadata chỉ ở trong phần train của chính fold đó; không coi augmentation là tăng số phim độc lập. Chọn cấu hình và học hiệu chỉnh từ train/OOF, kiểm tra phát hành trên validation đã được xem nhiều lần.

Profile rút gọn loại số đếm credits và lịch sử nhân sự/franchise để giảm phụ thuộc vào các proxy mà người dùng chưa có. Profile đầy đủ vẫn phục vụ catalog và các đầu vào đã xác minh. Đây là thay đổi hợp đồng và quy trình huấn luyện có kiểm chứng, không phải thay số dự đoán bằng doanh thu thật. Đánh giá đồng thời sai số USD/log, F1, AP, Brier và coverage; cải thiện một số chỉ số không chứng minh mọi mặt tốt hơn hoặc hiệu quả đầu tư nhân quả. Bảng số liệu mới và các đánh đổi nằm trong mục 10 của báo cáo và `input_repair` trong JSON.
