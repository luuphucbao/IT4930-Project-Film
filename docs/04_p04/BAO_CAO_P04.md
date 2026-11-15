# Báo cáo P04: Dự báo doanh thu và phân loại phim có ROI cao

> **Cập nhật Commit 4:** Bản bàn giao mặc định vẫn là GBDT `commit3_classifier_baseline_guard`, RMSE log 0,7875; R² log 0,5982; F1 bom tấn 0,6275. Pipeline một lệnh và sáu biểu đồ 300 DPI đã dùng mô hình này và nhãn thật. Còn hai tiêu chí F1 chưa đạt. Xem [README hiện tại](README.md) và `selected_model`/`commit3_candidate`/`pipeline` trong [JSON validation](ket_qua_validation.json). Nội dung bên dưới còn mô tả bản trước Commit 3 để đối chứng; các ảnh cùng tên nay là bản mới, vì vậy chưa dùng phần thân này làm chương báo cáo cuối cho đến khi đồng bộ tại bước báo cáo.

## 1. Mục tiêu và phạm vi

P04 xây dựng hai mô hình từ dữ liệu phim lịch sử: hồi quy doanh thu phòng vé và phân loại phim có tỷ suất sinh lời cao. Theo quy ước nhãn ROI trong dữ liệu nhóm, phim được xếp vào nhóm ROI cao khi:

```text
ROI = (doanh thu - kinh phí) / kinh phí
ROI cao khi ROI ≥ 2,5, tương đương doanh thu ≥ 3,5 × kinh phí
```

Đây là thước đo thu hồi kinh phí sản xuất, **không phải lợi nhuận ròng**: chưa tính đầy đủ tiếp thị, phân phối và phần doanh thu rạp giữ lại. ROI cao không đồng nghĩa với doanh thu tuyệt đối cao; phim kinh phí thấp cũng có thể thuộc nhóm này.

**Phạm vi thực tế của kết quả là hồi cứu.** P02 cung cấp 11 đặc trưng ứng viên nhưng chưa xác nhận chúng đã có tại thời điểm trước công chiếu (`CANDIDATE_UNVERIFIED`, `predictive_status=NOT_AVAILABLE`). Chưa thể coi đây là hệ thống dự báo trước công chiếu đã được kiểm chứng hoặc công cụ ra quyết định đầu tư.

## 2. Dữ liệu và cách chuẩn bị

P04 nhận dữ liệu từ các phần trước theo chuỗi:

1. **P01:** thu thập và chuẩn hóa nguồn, tổ chức dữ liệu Silver/Gold.
2. **P02:** quản trị chất lượng và xuất bảng 11 đặc trưng ứng viên cùng chính sách sử dụng, nguồn và cảnh báo thời gian.
3. **P03:** bàn giao bảng phân tích phim, gồm ngân sách, doanh thu và các cảnh báo định danh. P04 ghép với bảng P02 theo `movie_key`, kiểm tra khóa duy nhất và giữ thông tin phiên bản nguồn.

Bảng P03 có **4.208 phim**, không phải toàn bộ phim trong kho: đây là tập phân tích đã lọc theo điều kiện tài chính, trong đó budget ít nhất 100.000 USD và doanh thu lớn hơn 0. P04 tạm cách ly 14 phim archive có cảnh báo định danh và tách 158 phim năm 2026 do doanh thu có thể chưa hoàn tất. Còn **4.036 phim lịch sử** trong snapshot này. Quy tắc tạm cách ly không xóa dữ liệu nguồn và cần được rà soát khi nguồn thay đổi.

| Tập | Năm phát hành | Số phim | Vai trò |
| --- | --- | ---: | --- |
| Train | Đến 2001 | 2.898 | Huấn luyện và lựa chọn qua các giai đoạn thời gian nội bộ |
| Validation | 2002–2009 | 646 | Kiểm tra và phân tích mô hình trong quá trình nghiên cứu |
| Test | 2010–2025 | 492 | Đã được xem trong một thử nghiệm trước |

Mốc chia được điều chỉnh theo độ phủ dữ liệu và khác kế hoạch gốc. Tập train gồm 2.574 phim archive; validation gồm phim TMDB lịch sử. Tám đặc trưng cùng thiếu ở khoảng 43,6% train và không thiếu trên validation. Khác biệt nguồn, năm và độ thiếu có thể ảnh hưởng đến kết quả, nhưng chưa đủ căn cứ quy toàn bộ sai số cho một nguyên nhân.

Đặc trưng ứng viên gồm log kinh phí, thời lượng, sin/cos tháng, cờ mùa hè, số thể loại, số diễn viên, số đạo diễn, số diễn viên chính, mật độ cạnh tranh trong snapshot và kinh phí trên phút. Các trường doanh thu, ROI, điểm đánh giá và giải thưởng không được đưa vào đầu vào. Giá trị thiếu được điền bằng trung vị học từ train; cờ thiếu được giữ lại và phép xử lý được fit riêng trong từng fold. Không dùng ngày giả `01/01` của dữ liệu chỉ có năm như ngày phát hành thật.

## 3. Phương pháp và lựa chọn mô hình

Mục tiêu hồi quy là `log1p(revenue)`; khi hiển thị, kết quả được chuyển về USD danh nghĩa. Dùng log giúp mô hình làm việc với dải doanh thu rộng, nhưng chỉ số trên log không diễn giải trực tiếp thành phần trăm sai số.

Quá trình nghiên cứu đã thử baseline tuyến tính, Ridge, Huber, LightGBM và CatBoost, cùng tối ưu Optuna hữu hạn; XGBoost cũng được so sánh ở cấu hình mặc định. Các mô hình được so sánh qua ba giai đoạn thời gian trong train. Có khảo sát thêm biến tương tác, trọng số thời gian, nhóm đặc trưng và các cấu hình robust loss. Việc tìm kiếm chỉ bao phủ các cấu hình đã thử, không chứng minh mô hình tốt nhất trên mọi cấu hình.

[Tổng quan nghiên cứu P04](TONG_QUAN_NGHIEN_CUU.md) đối chiếu các công trình về dự đoán phòng vé, LightGBM, CatBoost, XGBoost và Optuna với dữ liệu và thời điểm dự báo của dự án.

| Tác vụ | Phương án trong bundle | Quy tắc chọn trên train |
| --- | --- | --- |
| Hồi quy doanh thu | Ridge, `alpha=1`, dùng 11 đặc trưng P02 | RMSE trên log trung bình của ba fold thời gian: **1,3143** |
| Phân loại ROI | Logistic, `C=1`, bỏ cạnh tranh và ba số lượng diễn viên/đạo diễn | Average precision trung bình ba fold: **0,4220**; ngưỡng từ dự đoán ngoài mẫu trên các fold: **0,2511** |

Một phép so sánh riêng theo MAE USD trung bình của ba fold, mỗi mô hình một cấu hình mặc định, cho Ridge **43,90 triệu**, CatBoost **46,32 triệu**, LightGBM **47,19 triệu**, XGBoost **50,60 triệu USD**. Các mô hình trong phép so sánh này vẫn được fit trên log doanh thu. Ridge đứng đầu trong tập cấu hình đó, không phải bảo đảm tối ưu toàn cục. Huber mặc định có RMSE log validation thấp hơn Ridge (**0,8822** so với **0,9000**); phương án bàn giao vẫn giữ quy tắc lựa chọn theo train thay vì đổi theo validation đã xem nhiều lần.

Theo yêu cầu so sánh trong kế hoạch, một khảo sát bổ sung dùng kiểm định t ghép cặp trên **1.604 phim ngoài mẫu thuộc ba fold train**; sai số là trị tuyệt đối trên thang log của cùng phim. Chênh lệch MAE log LightGBM trừ Random Forest là **+0,0085** (p hai phía **0,3987**); so với Ridge là **+0,0780** (p **2,41 × 10⁻⁹**). Dấu dương nghĩa là LightGBM có sai số lớn hơn trong phép thử này, không phải cải thiện. Các cấu hình cố định được thử trên train đã dùng lựa chọn mô hình, p chưa hiệu chỉnh hai so sánh và giả định độc lập giữa phim/fold có thể không đúng. Đây là kết quả thăm dò, không phải chứng nhận tổng quát hay đánh giá độc lập. Chạy lại bằng `python -X utf8 -m src.04_box_office_prediction.experiments --paired-revenue-study`; lệnh không nạp nhãn validation/test và không thay bundle.

Mô hình và ngưỡng phân loại dùng cùng các fold nội bộ để chọn, nên kết quả lựa chọn có thể lạc quan. Hai tác vụ dùng hai mô hình riêng: nhãn ROI dự đoán không nhất thiết trùng với ROI tính từ doanh thu Ridge và kinh phí. Điểm Logistic chưa được chứng minh là xác suất đã hiệu chỉnh.

### Khảo sát bổ sung trên train

Để kiểm tra khả năng cải thiện mà không dùng nhãn validation/test, khảo sát tiếp ba fold thời gian 1991–1994, 1995–1998 và 1999–2001. Mỗi fold chỉ fit trên các năm trước giai đoạn chấm; xử lý thiếu và biến đổi đặc trưng được học riêng trong từng fold. Giá trị trung bình dưới đây là trung bình đều của ba fold, không phải đánh giá độc lập.

| Hồi quy | RMSE log trung bình | MAE USD trung bình |
| --- | ---: | ---: |
| Ridge `alpha=1` trong bundle | 1,3143 | 43,90 triệu |
| Ridge `alpha=10` | 1,3148 | 43,85 triệu |
| Ridge `alpha=10` với spline kinh phí/thời lượng | 1,3120 | 44,48 triệu |

Spline giảm nhẹ RMSE log nhưng tăng MAE USD; Ridge `alpha=10` giảm rất ít MAE nhưng tăng RMSE log. Đã thử thêm cấu hình cây và spline khác; các fold này cũng từng được dùng lựa chọn mô hình, nên chênh lệch nhỏ có thể do chọn theo dữ liệu. Không có cơ sở để bảo đảm một phương án mới không làm xấu chỉ số hoặc phim bất kỳ. Bundle Ridge hiện tại được giữ nguyên.

Tái lập ba dòng trong bảng bằng `python -X utf8 -m src.04_box_office_prediction.experiments --regression-robust-study`. Spline dùng ba nút bậc ba cho `budget_log1p` và `runtime_minutes`, ngoại suy tuyến tính; điền thiếu, spline và chuẩn hóa đều được fit trong từng fold.

Với ROI, Logistic hiện tại và Logistic cân bằng lớp đạt average precision trung bình lần lượt **0,42200** và **0,42289**; chênh lệch nhỏ. Trong phép thử chọn ngưỡng từ dự đoán ngoài mẫu của fold trước rồi áp dụng cho fold tiếp theo, F1 của hai cấu hình lần lượt là **0,4107 so với 0,4084** ở 1995–1998 và **0,5018 so với 0,4781** ở 1999–2001. Ngưỡng và mô hình đều đã được khảo sát nhiều lần trên train, vì vậy đây không phải đánh giá độc lập. Logistic trong bundle được giữ nguyên.

Tái lập phép chọn ngưỡng bằng `python -X utf8 -m src.04_box_office_prediction.classification_selection --forward-threshold-study`. Hai lệnh khảo sát chỉ dùng nhãn của train, in kết quả và không lưu hay thay bundle.

Lưu ý khi chọn mô hình: các phép thử bổ sung không cải thiện đồng thời mọi chỉ số trong các giai đoạn đã khảo sát. Giữ bundle hiện tại để bảo toàn kết quả đã bàn giao; kết luận này không bảo đảm sai số của từng phim hoặc hiệu quả trên dữ liệu tương lai.

## 4. Kết quả trên validation

Các kết quả trong mục này đo trên **646 phim validation**, là kết quả hồi cứu trên tập đã được xem lặp lại, không phải đánh giá độc lập cuối cùng. [JSON kết quả tổng hợp](ket_qua_validation.json) được tạo lại từ mô hình trong gói bàn giao và mã báo cáo hiện tại, kèm SHA-256 của gói và mô hình; không chứa bảng dự đoán từng phim.

### 4.1. Doanh thu

| Chỉ số Ridge | Kết quả | Cách hiểu |
| --- | ---: | --- |
| MAE | 91,04 triệu USD | Trung bình độ lệch tuyệt đối theo USD danh nghĩa |
| Trung vị độ lệch tuyệt đối | 50,56 triệu USD | Một nửa phim có độ lệch không quá mức này |
| Trung vị độ lệch phần trăm tuyệt đối | 48,03% | Trung vị của sai số tuyệt đối chia cho doanh thu thực tế |
| MAPE | 81,61% | Trung bình phần trăm sai lệch tuyệt đối; nhạy với doanh thu thực tế nhỏ |
| Tỷ lệ lệch không quá 50% | 51,86% | Tỷ lệ phim validation có sai số tương đối không quá 50% |
| RMSE log / R² log | 0,9000 / 0,4753 | Đo trên thang `log1p(revenue)` |

MAE có thể bị chi phối bởi phim có doanh thu rất lớn. Theo kinh phí danh nghĩa, trung vị sai lệch phần trăm là **67,37%** ở nhóm dưới 10 triệu USD (95 phim), **53,00%** ở nhóm 10 đến dưới 50 triệu (266 phim) và **39,54%** ở nhóm từ 50 triệu trở lên (285 phim). Đây là thống kê mô tả của các nhóm trong validation; không chứng minh tăng kinh phí làm giảm sai số.

![Doanh thu thực tế, dự đoán và sai số trên validation](figures/validation_revenue.png)

### 4.2. Phân loại ROI

Trong validation có 265/646 phim ROI cao. Ma trận dưới đây cho thấy 172 phim ROI cao được nhận diện đúng, 93 phim ROI cao bị bỏ sót và 164 phim ROI không cao bị dự đoán nhầm là cao.

| Thực tế / dự đoán | ROI không cao | ROI cao |
| --- | ---: | ---: |
| ROI không cao | 217 (TN) | 164 (FP) |
| ROI cao | 93 (FN) | 172 (TP) |

| Chỉ số | Logistic | Mốc luôn dự đoán ROI cao |
| --- | ---: | ---: |
| Precision | 0,5119 | 0,4102 |
| Recall | 0,6491 | 1,0000 |
| F1 | 0,5724 | 0,5818 |
| Average precision | 0,5745 | 0,4102 |
| PR-AUC hình thang | 0,5726 | — |
| ROC-AUC | 0,6559 | 0,5000 |
| Balanced accuracy | 0,6093 | 0,5000 |

PR-AUC được tính bằng nội suy hình thang trên đường precision–recall, còn average precision dùng tổng có trọng số theo các mức recall; hai giá trị không đồng nhất. Mốc luôn dự đoán ROI cao có F1 nhỉnh hơn nhưng không nhận diện được phim ROI không cao. Mô hình Logistic phân biệt được cả hai lớp ở một mức độ, song vẫn có nhiều dự đoán sai và không nên đánh giá chỉ bằng một chỉ số. Trong một khảo sát khác, `class_weight=balanced` đạt validation F1 **0,5871**, nhưng chênh lệch nhỏ, validation đã được dùng nhiều lần và cấu hình đó chưa thay bundle.

![Ma trận phân loại và đường precision–recall trên validation](figures/validation_roi.png)

### 4.3. Các yếu tố mô hình sử dụng

Hoán vị từng đặc trưng 30 lần trên validation cho mức tăng RMSE log trung bình lớn nhất ở `budget_log1p` **0,3920**, tiếp theo là `is_summer_release` **0,0392**, `budget_per_minute` **0,0367** và `release_month_cos` **0,0299**. Con số thể hiện mức phụ thuộc của mô hình vào từng cột trên tập kiểm tra này; nó không phải phần trăm đóng góp doanh thu, hệ số nhân quả hay bằng chứng rằng một can thiệp sẽ làm doanh thu thay đổi. Các đặc trưng có thể tương quan.

Biểu đồ sau thay đổi kinh phí của một phim giả định, giữ các thông tin còn lại theo kịch bản. Đường biểu diễn là phản ứng của mô hình, **không chứng minh tác động nhân quả của kinh phí**.

![Kịch bản thay đổi kinh phí của phim giả định](figures/budget_response_example.png)

Star Power và franchise đã được khảo sát riêng nhưng chưa đưa vào pipeline chính. Doanh thu quá khứ có năm phát hành trước chưa chứng minh giá trị đã được biết tại cutoff; mapping franchise chỉ bao phủ 15/2.898 phim train và 13/646 phim validation. So sánh hiện có chưa đủ cơ sở kết luận tác động hoặc lợi ích tổng quát của hai nhóm đặc trưng.

## 5. Kiểm thử, bàn giao và tái lập

Gói [bàn giao P04](../../deliveries/p04/p04-release-01/README.md) gồm hai pipeline đã lưu, `predictor.py`, yêu cầu thư viện, manifest và checksum. Sau khi xác minh checksum và cài thư viện, thành viên nhận có thể dùng `BoxOfficePredictor.predict_one_raw` cho một phim hoặc `predict_raw` cho nhiều phim; dự đoán không cần nạp dữ liệu gốc P01–P03. Kết quả gồm doanh thu ước tính, điểm và nhãn ROI, thông tin đặc trưng thiếu cùng cảnh báo `retrospective`. Chỉ nạp joblib từ nguồn tin cậy: checksum phát hiện thay đổi nhưng không tự xác thực người gửi.

Điểm ROI dự đoán của Logistic dành cho nhãn ROI ≥ 2,5; nó không phải xác suất hòa vốn và chưa được chứng minh hiệu chỉnh. P04 chưa cung cấp một mô hình riêng cho xác suất hòa vốn hoặc ước tính ROI liên tục đã được kiểm định. Khi xây giao diện, nhóm cần giữ phân biệt giữa doanh thu dự đoán và nhãn ROI từ hai pipeline.

Trên môi trường đã kiểm tra, mô hình trong gói cho dự đoán trùng bản gốc trên 646 dòng validation. Bộ kiểm thử P04 gần nhất có **157 bài đạt**. Đã tạo venv Python 3.12.14 mới trên cùng máy Windows, cài thư viện offline từ cache, chạy `pip check` và dự đoán từ gói đã giải nén. Chưa kiểm tra tải các wheel từ Internet hoặc cài trên máy/hệ điều hành khác; cache chưa được đối chiếu checksum với nhà phát hành. Hai dấu vân tay nguồn chính trong bundle đã bàn giao không bao phủ mọi tệp bàn giao và đối chiếu định danh.

Chạy lại kiểm thử từ thư mục gốc bằng Git Bash:

```bash
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction -q
```

Để huấn luyện lại hai mô hình và tạo cả hai báo cáo validation từ dữ liệu nguồn đã chuẩn bị, chạy `python -X utf8 -m src.04_box_office_prediction.experiments --run-revenue --output <thu-muc-moi>`. Kết quả gồm bundle, JSON, CSV và biểu đồ trong các thư mục doanh thu và ROI. Lệnh không ghi đè thư mục có sẵn. Xem [hướng dẫn P04](README.md) để cài thư viện, chuẩn bị dữ liệu và chọn bundle.

### 5.1. Chạy lại khi dữ liệu nhóm cập nhật

P04 không cố định danh sách phim hoặc số dòng huấn luyện. Một lần chạy `--run-revenue` đọc lại snapshot P01–P03 đã chuẩn bị, kiểm tra bàn giao P02 và ghép P03 theo `movie_key`; sau đó huấn luyện lại hai pipeline, tính các chỉ số và ghi báo cáo CSV, JSON cùng biểu đồ vào một thư mục đầu ra mới. Cần cung cấp đồng thời đường dẫn nguồn, các mốc chia và ít nhất hai fold thời gian phù hợp theo [hướng dẫn chạy snapshot mới](README.md#khi-nhóm-cập-nhật-dữ-liệu). Việc chuẩn bị và đồng bộ snapshot là trách nhiệm của các bước P01–P03, không tự thực hiện bởi P04.

Quy trình kiểm tra khóa, định danh và ngân sách giữa P02/P03; ngân sách không khớp ở phim chưa cách ly làm chương trình dừng để đối chiếu. Dấu vân tay của các nguồn được chọn và hash mã phim train được lưu trong bundle mới. Khi so sánh bundle, chương trình kiểm tra trùng mã phim giữa train và validation nếu có bằng chứng; bundle cũ không có dữ liệu này sẽ được cảnh báo. Kiểm tra này dựa trên `movie_key` ổn định và không nhận diện được cùng phim đã đổi khóa.

Tham số `--baseline-bundle` so sánh hai bundle trên cùng tập validation theo 14 chỉ số doanh thu và ROI. Kết quả được ghi vào `comparison_validation.json`; một chỉ số chưa xác định hoặc xấu đi khiến cờ không xấu đi là `false`. Chương trình không tự thay bundle đang bàn giao. Việc ghi vào thư mục mới thay cho ghi đè giúp giữ kết quả cũ để đối chiếu; báo cáo Markdown, LaTeX và PDF trong Git là bản tĩnh, cần cập nhật riêng sau khi rà soát một lần chạy mới.

Thử nghiệm kiểm tra luồng trên snapshot hiện có dùng 2.989 phim train đến năm 2002 và 175 phim validation 2003–2004. MAE doanh thu của bundle cũ và phương án vừa huấn luyện lần lượt là **84,86** và **84,06 triệu USD**; F1 ROI là **0,5912** và **0,5897**, average precision ROI là **0,6592** và **0,6570**. Do có chỉ số giảm, phương án thử không thay bundle cũ. Tập này đã được xem trước đó và bundle cũ thiếu bằng chứng mã phim train, nên đây là phép kiểm tra hồi cứu, không phải đánh giá độc lập. Không so trực tiếp các số này với mục 4 vì tập validation khác nhau.

Việc chạy trên hai snapshot tổng hợp đã được kiểm thử; một số bước handoff P02 được mô phỏng. Cần chạy lại trên bản P02/P03 cập nhật thực tế khi nhóm cung cấp. Nếu cấu trúc hoặc ý nghĩa đặc trưng thay đổi, cần cập nhật hợp đồng và mã P04; việc nhận snapshot mới không tự bảo đảm kết quả tốt hơn.

## 6. Giới hạn và việc cần tiếp tục

- Validation đã tham gia nhiều lần thử nghiệm. Test 2010–2025 từng được xem cho phương án **Huber/Logistic cũ**; các số đó không phải kết quả test của Ridge/Logistic hiện tại. Chưa có tập độc lập mới để kết luận khả năng tổng quát hoặc khẳng định phương án hiện tại vượt phương án khác.
- Chưa có bằng chứng lịch sử quan sát để chứng nhận các đặc trưng P02 sẵn có trước công chiếu. Cần nguồn có thời điểm ghi nhận và cutoff rõ ràng, đối soát định danh, phạm vi doanh thu và tình trạng hoàn tất trước khi đánh giá dự báo thực tế.
- Bộ dữ liệu được chọn theo độ sẵn có tài chính, có khác biệt nguồn và thời gian. Kết quả không đại diện cho mọi phim; sai số hiện còn lớn, đặc biệt không nên diễn giải mức lệch trung vị 48,03% thành «độ chính xác 52%».
- Đề xuất ban đầu nêu LightGBM/CatBoost và các đặc trưng Star Power/franchise. Các phương án đó đã được khảo sát trong phạm vi dữ liệu hiện có; bundle chọn Ridge/Logistic theo quy tắc trên train và chưa sử dụng hai nhóm đặc trưng lịch sử. Nếu cần hoàn tất đánh giá theo điều kiện tiền công chiếu, cần bổ sung dữ liệu và kiểm thử độc lập cùng nhóm.

## 7. Đối chiếu với đề xuất nhóm

| Nội dung đề xuất | Trạng thái ở snapshot P04 |
| --- | --- |
| Hồi quy doanh thu, phân loại ROI cao, `BoxOfficePredictor` và gói mô hình | Đã triển khai và có ví dụ sử dụng. Nhãn ROI cao không phải nhãn bom tấn theo doanh thu tuyệt đối. |
| Khảo sát Ridge/Lasso, LightGBM, CatBoost, XGBoost, Huber và Optuna | Đã thử các cấu hình hữu hạn; bundle hiện chọn Ridge/Logistic theo quy tắc trên train. Không khẳng định đó là phương án tối ưu toàn cục. |
| Star Power, franchise và mức tăng R² 18,6% | Đã khảo sát nhưng chưa đưa vào bundle; chưa có bằng chứng tăng R² hoặc chứng nhận dữ liệu trước cutoff. |
| Chia train trước 2021, test 2022–2026 | Snapshot P04 dùng mốc khác: train đến 2001, validation 2002–2009, test cũ 2010–2025. Phim 2026 đã tách vì doanh thu có thể chưa hoàn tất. |
| R² log 0,742, RMSE log 0,58, PR-AUC 0,795 trên test độc lập | Chưa xác nhận đạt. Các chỉ số validation ở mục 4 được đo trên tập khác, đã xem nhiều lần; không so như cùng một phép đánh giá. |
| Kiểm định LightGBM cải thiện so với Random Forest và hồi quy | Phép thử thăm dò ở mục 3 không chứng minh cải thiện theo hướng đề xuất. |
| Chương báo cáo, biểu đồ và tích hợp | Có chương LaTeX và hình P04; PDF chung chưa được biên dịch lại. Gói cung cấp hàm Python; giao diện và thử nghiệm tích hợp là công việc tiếp theo của nhóm. |

Nguồn đối chiếu: [hợp đồng P02](../02_p02/03_handoff_contract.md), [bàn giao P03](../03_p03/README.md), [hướng dẫn và thực nghiệm P04](README.md), cùng CSV dự đoán và JSON của hai báo cáo validation trong `src/04_box_office_prediction/artifacts/` trên máy đã chạy. MAPE, PR-AUC hình thang và ROC-AUC cũng có trong JSON tổng hợp mới; các JSON cũ trong `artifacts/` không tự bổ sung những trường này.
