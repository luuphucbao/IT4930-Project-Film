# Báo cáo P04: Dự báo doanh thu phòng vé và phân loại phim bom tấn

**Sinh viên:** Nguyễn Đức Nguyên - **MSSV:** 202416305.

**Phiên bản kết quả:** `p04-commit3-classifier-refinement-2026-11-14T14:37:33.977817+00:00/input-repair-v1/studio-blockbuster-90c536f40175`.

**Nguồn số liệu:** [ket_qua_validation.json](ket_qua_validation.json), các mục `selected_model`, `commit3_candidate`, `pipeline`, `studio_refinement_release` và `commit6_verification`. Bằng chứng cập nhật tài liệu ngày 30/11/2026 nằm tại `commit6_verification.latest_review`. Kết quả cũ tại `legacy_pre_commit4` không đại diện bản bàn giao hiện tại.

**Phạm vi số liệu:** Bảng complete trong báo cáo này phản ánh kết quả validation đã lưu trước cập nhật profile sparse. ZIP hiện tại có checksum `a16f1da9…`, khác mã băm ZIP lịch sử `2e5d64a0…` trong JSON; checksum ZIP hiện hành khớp file `.sha256.json`. Không coi các số liệu complete lịch sử là kết quả đánh giá mới của toàn bộ ZIP hiện tại. Kết quả sparse mới và các phép so sánh đầu vào basic/complete xem [hồ sơ missingness](KE_HOACH_SUA_MISSINGNESS_BIAS_P04.md) và `artifacts/p04_sparse_clean_v2/model_selection.json`.

## 1. Mục tiêu và phạm vi đóng góp

P04 nhận dữ liệu P01-P03, tái dựng đặc trưng, xây dựng hồi quy doanh thu và ba bộ phân loại ROI, lưu phương án đã chọn và cung cấp `BoxOfficePredictor` cho P09/P10. Quy trình bao gồm kiểm định dữ liệu, chia thời gian, so sánh mô hình, tối ưu hữu hạn, phân tích sai số, xuất hình và đóng gói runtime.

Đây là **thực nghiệm hồi cứu**: P02 chưa chứng nhận tính sẵn có tiền phát hành. Mã kiểm soát nhãn tương lai theo năm nhưng chưa có lịch công bố tài chính ở cấp ngày. Không đồng nhất kết quả này với hiệu quả đầu tư thực tế hoặc hệ thống dự báo tiền phát hành đã xác minh.

## 2. Nguồn và phạm vi dữ liệu

P01 cung cấp bảng Gold về phim, thể loại, nhân sự và franchise; P02 bàn giao 96.187 phim ứng viên cùng hợp đồng consumer; P03 cung cấp bảng phân tích 4.208 phim đủ điều kiện tài chính. P04 ghép theo khóa và kiểm tra ngân sách, không cộng các bảng khác grain thành số mẫu huấn luyện. Tạm cách ly 14 phim có cảnh báo định danh, tách 158 phim năm 2026 có doanh thu chưa hoàn tất; còn 4.036 phim lịch sử ứng viên. Các số dòng mô tả snapshot, không phải hằng số bắt buộc trong loader.

| Tập | Năm | Số phim | Vai trò |
| --- | --- | ---: | --- |
| Train | ≤ 2001 | 2.898 | Fit và chọn qua forward folds |
| Validation | 2002-2009 | 646 | Phân tích và chốt phát hành hồi cứu |
| Test cũ | 2010-2025 | 492 | Đã từng được xem trước; không đánh giá lại trong các công việc hiện tại |

Ba fold train: train đến 1990 / kiểm định 1991-1994; train đến 1994 / kiểm định 1995-1998; train đến 1998 / kiểm định 1999-2001. Có 1.604 dự đoán OOF. Không chia ngẫu nhiên để trộn phim tương lai vào train.

## 3. Xây dựng đặc trưng và kiểm soát rò rỉ

### 3.1. Đặc trưng tĩnh và CPI

P04 backfill tháng phát hành, thời lượng và thể loại từ P03/Gold, không tạo tháng giả khi nguồn thật sự thiếu. Sin/cos dùng `2π * month / 12`, mùa Hè tháng 5-7, mùa lễ tháng 11-12; mật độ cạnh tranh nhóm theo năm/tháng của lịch snapshot. Mã hóa gồm 19 thể loại TMDB và thể loại chính, MPAA, quốc gia/ngôn ngữ, hãng lớn, ngân sách/thời lượng. Tỷ lệ thiếu mùa vụ train giảm từ 43,5818% xuống **0,0690%**, thể loại còn **0%**. Ngày chỉ biết năm không được diễn giải là ngày 01/01 thật.

CPI quy đổi `budget_real = budget * CPI_2024 / CPI_year`; cung cấp log ngân sách thực, hệ số giảm phát và xu thế thập kỷ. Bộ chuyển đổi target thực/danh nghĩa đã có kiểm thử; **mô hình được chọn hiện dự báo log doanh thu danh nghĩa**, không phải target doanh thu thực. Không kết luận CPI riêng lẻ cải thiện mô hình nếu chưa có ablation cùng điều kiện. CPI/metadata vẫn là snapshot hồi cứu.

### 3.2. Star Power, hãng phim và franchise

Ánh xạ kết hợp bridge/dimension P01 với director/star/company của P03 và nguồn franchise có kiểm tra. `HistoricalEntityEncoder` tính trung bình log doanh thu, số phim trước đó, tỷ lệ hit của ngôi sao và lịch sử franchise; chỉ dùng phim có `year < t`. Trung bình được làm trơn về trung bình lịch sử theo số mẫu; hit lịch sử dùng ROI ≥ 1. Thực thể mới/không đủ mapping giữ trạng thái thiếu, không gán thành ít ảnh hưởng.

Kiểm toán trên 2.898 phim, 73 năm và chín thống kê cho sai khác tối đa **0** khi thay hoặc bỏ nhãn năm ≥ t. Kiểm thử bổ sung kiểm tra nhãn thiếu và bỏ dòng tương lai. Encoder được lưu trong bundle và không học thêm nhãn validation khi suy luận. Các nhóm này **đã nằm trong schema bản hiện tại**, không còn là khảo sát ngoài mô hình; tuy nhiên chưa chứng minh lợi ích nhân quả hay tính sẵn có theo ngày.

### 3.3. Tiền xử lý

Có **85 cột đầu vào** gồm 74 cột nền và 11 thống kê hiệu quả hãng. Nhánh nền vẫn dùng **95 cột cho cây**; nhánh tinh chỉnh bom tấn dùng **117 cột**, gồm thống kê hãng và chỉ báo thiếu. Từng fold fit imputer/prior trên phần quá khứ tương ứng. Prior cũng dùng `year < t`. Các trường doanh thu, ROI, rating/votes/awards hiện tại và nhãn bom tấn không được nhận làm đặc trưng dự đoán.

## 4. Thuật toán, hàm mất mát và cách chọn

Nhãn hồi quy là `log1p(revenue)`. Huber giảm ảnh hưởng tương đối của sai số lớn bằng mất mát bình phương gần 0 và tuyến tính ngoài ngưỡng. Mô hình chốt dùng **LightGBM với Huber**, học phần dư `log1p(revenue) - 0.75 * log1p(budget)`. Khi suy luận cộng lại xu thế ngân sách và sửa bias USD bằng smearing học trong train. Hệ số 0,75 được chọn từ phép thử OOF, không phải trọng số nhân quả suy ra từ SHAP.

Đã khảo sát Dummy, Ridge/Lasso/Huber, Random Forest và XGBoost/CatBoost/LightGBM; Optuna tìm hữu hạn trong các fold thời gian. Pipeline mặc định có 24 trial hồi quy và 12 trial phân loại mỗi họ GBDT/nhiệm vụ. Các nghiên cứu tinh chỉnh có thêm nhánh trọng số và ngưỡng; không coi cấu hình đứng đầu một bảng là tối ưu toàn cục.

Ba nhãn phân loại dùng `ROI = (revenue-budget)/budget`: hòa vốn ROI ≥ 0, sinh lời cao ROI ≥ 1, bom tấn theo quy ước ROI ≥ 2,5 (doanh thu ≥ 3,5 lần ngân sách). Mô hình chốt: **LightGBM** cho hòa vốn, **CatBoost** cho hai nhãn còn lại. Platt calibration và ngưỡng chọn bằng forward/train OOF; phép chiếu đơn điệu bảo đảm thứ tự xác suất. Hòa vốn có chính sách ngưỡng theo cohort nên không diễn giải một giá trị `threshold=null` trong bảng tổng hợp là chưa có ngưỡng: giá trị áp dụng theo từng phim nằm trong CSV/decision rule.

| Cây trong bản chốt | Số cây | Learning rate | Một số tham số thực |
| --- | ---: | ---: | --- |
| LightGBM doanh thu | 150 | 0,06403 | 11 lá; tối thiểu 39 mẫu/lá; Huber alpha 0,79358; L2 0,82500 |
| LightGBM hòa vốn | 100 | 0,03201 | 14 lá; tối thiểu 71 mẫu/lá; L2 12,44892 |
| CatBoost ROI ≥ 1 | 550 | 0,02194 | Depth 3; L2 1,86600 |
| CatBoost bom tấn | 550 | 0,01576 | Depth 3; L2 10,80937 |

Tham số lấy trực tiếp từ các cây đã lưu, giá trị gốc ở `commit6_verification.runtime_model_parameters` trong JSON. Bảng không thay thế toàn bộ trạng thái calibration, ngưỡng, prior và smearing của bundle.

Validation đã được dùng lặp lại để xem và bảo vệ bản bàn giao; đây là lựa chọn hồi cứu, có rủi ro lạc quan sau lựa chọn. Chốt thay thế giữ RMSE/R²/MAE/MdAPE, AP/ROC/F1/Brier/log loss và các tiêu chí đã đạt, chỉ thay khi có cải thiện. Ứng viên pipeline gần nhất không qua chốt nên giữ mô hình cũ; không đổi nhãn hoặc xóa phim vì dự đoán sai.

## 5. Kết quả validation

### 5.1. Hồi quy

| Chỉ số | Bản bàn giao |
| --- | ---: |
| RMSE log | 0.7875 |
| R² log | 0.5982 |
| MAE | 83.43 triệu USD |
| Sai số tuyệt đối trung vị | 41.18 triệu USD |
| MdAPE | 45.21% |
| MAPE | 84.91% |
| Tỷ lệ sai số tương đối ≤ 10% | 71/646 (10.99%) |
| Tỷ lệ sai số tương đối ≤ 20% | 145/646 (22.45%) |
| Tỷ lệ sai số tương đối ≤ 50% | 57.43% |
| Phân vị 90 của sai số tương đối | 134.57% |

R² log không phải phần trăm phim dự đoán đúng. MAE nhạy với phim doanh thu rất lớn; MdAPE mô tả phim trung vị nhưng không thay thế sai số USD. Chỉ số còn cho thấy sai số đáng kể, chưa phù hợp để cam kết doanh thu của một dự án mới.

Ngưỡng 20% giúp diễn giải độ sát của dự đoán điểm. Trên cùng tập validation 2002–2009, Ridge đạt 113/646 phim trong ngưỡng này. P04 đạt 12/95 phim trong nhóm ngân sách dưới 10 triệu USD và 83/285 phim trong nhóm từ 50 triệu USD trở lên. Các kết quả được tính từ sai số tuyệt đối chia cho doanh thu thực tế của từng phim.

Khoảng quantile LightGBM + CQR OOF có coverage danh nghĩa 80%, coverage validation **86.38%**, độ rộng trung bình **284.56 triệu USD**. Khoảng rộng phản ánh bất định lớn; coverage thời gian chỉ là quan sát thực nghiệm, không bảo đảm tương lai.

### 5.2. Phân loại

| Nhiệm vụ | Họ mô hình | AP | ROC-AUC | F1 | Brier |
| --- | --- | ---: | ---: | ---: | ---: |
| breakeven (ROI ≥ 0) | lightgbm | 0.9564 | 0.6769 | 0.9513 | 0.0907 |
| high_roi (ROI ≥ 1) | catboost | 0.8383 | 0.6889 | 0.8267 | 0.2133 |
| blockbuster (ROI ≥ 2.5) | catboost + lịch sử hãng | 0.6878 | 0.7458 | 0.6577 | 0.2035 |

AP là average precision, khác diện tích PR tính bằng quy tắc hình thang. Mỗi nhiệm vụ có tỷ lệ dương khác nhau; F1 hòa vốn cao chịu ảnh hưởng của tỷ lệ dương 90,71%. Baseline luôn dương cũng đạt F1 0,9513. F1 bom tấn mới 0,6577 vượt Logistic 0,6483. Nhãn ROI ≥ 1 đạt cả sáu so sánh với hai baseline.

**20/21 phép so sánh đạt; `performance_passed=false`.** Tỷ lệ 95,24% này không phải độ chính xác dự đoán hay phần trăm hoàn thành dự án. Chỉ còn F1 hòa vốn bằng baseline luôn dương, chưa vượt như tiêu chí yêu cầu.

### Bản bàn giao bổ sung lịch sử hiệu quả hãng

Gói mặc định đã thay riêng tầng bom tấn bằng phiên bản studio. Lịch sử hãng có trên 591/646 phim validation, hãng kết hợp thể loại trên 582/646 phim. Thống kê chỉ dùng phim năm trước; ánh xạ Silver theo định danh và năm/tiêu đề đã đối chiếu. Kết quả gồm cả thay đổi biểu diễn, phối hợp mô hình và hiệu chỉnh xác suất, chưa phải ablation riêng tác động hãng.

Đã đối chiếu từng giá trị: doanh thu, P10/P90 và hai xác suất/nhãn ROI cha giữ nguyên. Xác suất bom tấn được chặn không vượt xác suất ROI ≥ 1. API số 11 cột cũ dùng nhánh nền khi thiếu ngữ cảnh hãng; profile `sparse` giữ nguyên. Vì vậy kết quả cải thiện này áp dụng profile đầy đủ trên cùng validation, không suy rộng cho mọi cách nhập.

TreeSHAP bom tấn trả cây thành phần và 117 cột khớp chiều; không giải thích toàn bộ phép phối hợp, calibration và chặn xác suất. Khi dùng nhánh số cũ, getter trả cây nền 95 cột. ZIP, checksum, JSON và sáu hình đã đồng bộ. Validation đã được xem lặp; chưa đánh giá độc lập mới.

### 5.3. So sánh họ mô hình

| Họ/cấu hình | RMSE log | R² log | MdAPE (%) | AP bom tấn |
| --- | ---: | ---: | ---: | ---: |
| Dummy | 2.0058 | -1.6061 | 83.82 | 0.4102 |
| Ridge | 0.9006 | 0.4747 | 50.53 | 0.6753 |
| Huber | 0.8483 | 0.5339 | 47.00 | 0.6753 |
| Random Forest | 1.0086 | 0.3411 | 53.93 | 0.6654 |
| XGBoost | 0.9373 | 0.4309 | 50.92 | 0.6448 |
| LightGBM | 0.8060 | 0.5792 | 43.94 | 0.6633 |
| CatBoost | 1.7149 | -0.9050 | 48.32 | 0.6822 |
| Selected GBDT | 0.7875 | 0.5982 | 45.21 | 0.6878 |

Nguồn: `pipeline.model_comparison`. Hai hàng Ridge/Huber dùng **Logistic** cho cột phân loại, không có bộ HuberClassifier giả định. Dự đoán benchmark họ mô hình đứng trước một số hiệu chỉnh USD, còn Selected GBDT gồm các hiệu chỉnh bàn giao; không coi bảng này là thí nghiệm chỉ thay một yếu tố. CatBoost ở đây là cấu hình hồi quy riêng, không phải kết quả của hai CatBoost phân loại.

Khoảng tin cậy 95% trong hình benchmark lấy từ 500 lần bootstrap ghép cặp theo **khối năm validation**, seed 42; chỉ có tám khối năm. Đây là bất định có điều kiện trên các model đã fit và năm quan sát, không bao gồm bất định huấn luyện/tuning.

### 5.4. Kiểm định t ghép cặp

Trên 1,604 phim train OOF, sai số tuyệt đối log trung bình của ứng viên là 0.9027, Ridge là 0.9195; thống kê t = -2.0837, p hai phía = **0.03734**. So sánh ở đầu ra log tái dựng trước smearing. p thô sau nhiều lựa chọn OOF, chưa hiệu chỉnh toàn bộ tìm kiếm và không xác nhận độc lập. Phim/fold có thể phụ thuộc nhau; không dùng p-value để chứng minh nhân quả.

## 6. Yếu tố ảnh hưởng, phần dư và kịch bản

Gain đo đóng góp chia nhánh của cây học phần dư, không bao gồm toàn bộ xu thế ngân sách cố định. Trong khi đó permutation nhóm đi qua toàn mô hình và tính lại các prior phụ thuộc. Hai phép đo không cùng đơn vị, không đổi importance thành trọng số thủ công.

| Nhóm | Tăng RMSE log khi hoán vị | Độ lệch chuẩn 20 lần |
| --- | ---: | ---: |
| Budget | 0.555510 | 0.022746 |
| Franchise | 0.091899 | 0.010970 |
| Genre | 0.031531 | 0.005153 |
| Runtime | 0.012746 | 0.004959 |
| Other metadata | 0.007257 | 0.002549 |
| Season | 0.006998 | 0.002441 |
| Star Power | 0.000982 | 0.003198 |
| Studio | 0.000000 | 0.000000 |
| CPI / time | -0.000637 | 0.001219 |
| Competition | -0.001290 | 0.003750 |

Ngân sách có mức tăng lớn nhất trong phép hoán vị này; franchise đứng sau. Star Power có mức tăng nhỏ so với độ dao động, chưa có căn cứ tuyên bố tác động mạnh. Gain còn nhấn vào chỉ báo thiếu và prior tuyến tính; mô hình có thể khai thác khác biệt cohort. Giá trị permutation âm/0 được giữ nguyên, không sửa thành dương. Các kết quả phụ thuộc tương quan, coverage và snapshot, không phải phép đo nhân quả hay ablation có/không nhóm đặc trưng.

Chẩn đoán phần dư trình bày theo thập kỷ và thể loại chính với số mẫu; train OOF và validation được phân biệt. Nó giúp phát hiện sai lệch theo cohort nhưng chưa chứng minh CPI/thể loại làm sai số giảm. What-if so phim hành động mùa Hè với phim chính kịch tháng 2 ở cùng năm, có dải P10/P90; đây là hai kịch bản giả định, không phải hai nhóm đối chứng thực nghiệm.

![validation_revenue](figures/validation_revenue.png)

![validation_roi](figures/validation_roi.png)

![budget_response_example](figures/budget_response_example.png)

![model_comparison_benchmark](figures/model_comparison_benchmark.png)

![feature_importance_drivers](figures/feature_importance_drivers.png)

![residual_cohort_diagnostics](figures/residual_cohort_diagnostics.png)

## 7. Tái lập, kiểm thử và bàn giao

`run_all.py` thực hiện sáu bước: định vị/giải nén và kiểm định; xây đặc trưng/audit; temporal CV/Optuna/benchmark; lưu model/JSON; sáu hình 300 DPI; ZIP/checksum. Chạy lại ghi đè mặc định, cache có fingerprint và checksum. Không hardcode số dòng hay bảng điểm để vượt nghiệm thu.

Ngày 30/11/2026, toàn bộ hai thư mục `tests/test_04_box_office_prediction` và `tests/test_10_web_dashboard` đạt **312 passed** trong 240,59 giây, mã thoát 0; warning được coi là lỗi. Đây không phải kiểm thử toàn repository. Mốc 252 test trong `commit5_verification` là bằng chứng lịch sử. Test gồm dữ liệu/split, lịch sử, schema 11 cột cũ, zero-config trong clone tối thiểu, TreeSHAP thật bốn nhiệm vụ, đầu ra P10, CRC/checksum và từ chối gói bị sửa. Pytest tắt cache tùy chọn để tránh lỗi quyền Windows giữa các phiên; không che cảnh báo. Những kiểm tra này xác nhận hành vi phần mềm, không chứng minh model chính xác tuyệt đối.

ZIP chứa model cùng runtime tối thiểu và đã kiểm tra suy luận độc lập bằng Python `-I`. Bản studio thay tầng bom tấn, giữ nguyên hồi quy và hai nhiệm vụ ROI cha; runtime vẫn hỗ trợ schema số cũ. Lượt kiểm tra sau tích hợp trước đây đạt 311 test P04/dashboard; lượt mới nhất là 312 test nêu trên. Các ví dụ tiêu thụ, đơn vị và ràng buộc ở [README](README.md). Phân hệ 3 đã nối ZIP P04 qua `_init_box_office_simulator()` và `simulate_box_office()` tại `src/10_web_dashboard/data_gateway.py`; không còn fit 500 mẫu ngẫu nhiên hoặc tính xác suất bằng công thức giả lập. Khi model không nạp được, phân hệ báo lỗi thay vì dựng dự báo thay thế.

Giao diện nhận năm, ngân sách, tháng, thể loại, thời lượng và metadata nhân sự/hãng/franchise; tra lịch sử đã fit theo năm và xử lý thiếu theo train. Không gán thanh trượt sức mạnh 0–1 thành dữ liệu lịch sử thật. Đầu ra USD, ROI, khoảng P10/P90 và ba xác suất được lấy trực tiếp từ API. TreeSHAP dùng đúng phim được nhập, gồm giá trị nền và tổng đóng góp 95 cột; phần ngoài sáu cột lớn được gộp để giữ tính cộng. Nó giải thích cây phần dư log, không bao gồm xu thế ngân sách hoặc smearing. Đường cong ngân sách dùng batch inference trên cùng metadata/năm, không dùng công thức ROI theo thể loại.

Kiểm thử tích hợp đối chiếu ba kịch bản với API P04, tính cộng SHAP, điểm trên đường cong với batch inference, CPI ngoài bảng và lỗi nạp model. Streamlit `AppTest` kiểm tra form dự đoán, thay ngân sách và xóa kết quả cũ khi nhập năm thiếu CPI. Bằng chứng phiên kiểm thử mới nằm tại `dashboard_integration` trong JSON; không trộn với lượt 252 test của công việc 5.

## 8. Giới hạn và hướng tiếp theo

1. Chưa có dữ liệu đánh giá độc lập mới; validation đã xem lặp, test cũ từng được xem.
2. Temporal encoder loại nhãn cùng/tương lai theo năm, chưa chứng nhận lịch công bố doanh thu/credit/franchise theo ngày. Competition density dùng lịch hồi cứu.
3. Tài chính có độ phủ hạn chế, cohort lệch thời gian/nguồn; 4.036 phim ứng viên không đại diện hàng trăm nghìn phim trong kho.
4. F1 hòa vốn còn bằng baseline luôn dương, chưa vượt như tiêu chí yêu cầu; không cam kết tối ưu toàn cục hoặc mọi chỉ số cùng tăng.
5. Chưa có ablation phù hợp để tách riêng lợi ích CPI, thể loại, Star Power/franchise; residual/permutation không thay thế phép thử đó.
6. ROI thiếu chi phí marketing/phân phối và phần doanh thu rạp giữ lại; không diễn giải thành lợi nhuận ròng hay tư vấn đầu tư.

Sau tích hợp, cần nhóm phối hợp chạy demo trên môi trường bàn giao, thống nhất protocol, bổ sung chứng cứ point-in-time/nguồn tài chính và giai đoạn độc lập khi có; tối ưu trong train rồi cập nhật model/JSON/hình/báo cáo/ZIP đồng bộ. Giữ nguyên các giới hạn cho đến khi có bằng chứng mới.

## 9. Nghiệm thu tài liệu công việc 6

README đã theo khung bốn phần; ba ví dụ P02/P10/P09 đã chạy trên bản bàn giao. Markdown và LaTeX được đối chiếu với JSON, đủ sáu hình 300 DPI. Hồ sơ sinh viên và kết luận P04 trong báo cáo tổng đã cập nhật; các phần còn lại giữ theo `main`.

Phạm vi tài liệu P04 đã hoàn thành. Không tính các cảnh báo bố cục của thành viên khác thành lỗi riêng của P04. Theo yêu cầu khôi phục Chương 1 về `main`, các đoạn tổng quan dùng chung còn nhắc Ridge/Logistic cũ được giữ nguyên; khi trình bày bản hiện tại phải dùng hồ sơ P04, Chương P04 và JSON. Cần nhóm trưởng thống nhất cập nhật các đoạn tổng quan đó trong báo cáo chung.

Ngày 30/11/2026, báo cáo được biên dịch lại từ mã nguồn chung mới nhất và chương P04 đã cập nhật. Hai lượt cuối `pdflatex` kết thúc mã 0, không lỗi LaTeX, glyph thiếu hoặc tham chiếu `??`. Riêng chương P04 không cảnh báo tràn và đã kiểm tra bố cục qua ảnh render toàn chương. **Toàn báo cáo còn 16 cảnh báo tràn ngang, 6 tràn dọc ở các phần khác**. Người phụ trách chọn giữ đúng phạm vi P04, nên giữ nguyên mã nguồn báo cáo chung và không tuyên bố đạt tiêu chí 0 tràn trên toàn PDF. Bằng chứng mới, hash tài liệu/PDF và ba ví dụ tiêu thụ nằm tại `commit6_verification.latest_review`; các lần kiểm tra trước vẫn được giữ như lịch sử. Không huấn luyện lại hoặc sửa chỉ số mô hình trong công việc tài liệu.


## 10. Sửa đầu vào dashboard và huấn luyện profile thiếu metadata

Lần đối chiếu The Dark Knight phát hiện form cũ chỉ nhận một thể loại và thiếu credits/lịch sử. Cùng model, đầu vào đầy đủ dự báo 544,18 triệu USD, đầu vào cơ bản chỉ 74,60 triệu USD; doanh thu snapshot là 1.008,48 triệu USD. Trên 646 phim, MdAPE của cách nhập cơ bản là 79,66%, khác rõ chỉ số 45,21% của đặc trưng đầy đủ. Test tích hợp trước đó chứng minh API khớp giao diện, chưa chứng minh khả năng chịu thiếu metadata.

### 10.1. Sửa nguồn và thống nhất đường đi đặc trưng

Catalog mới chỉ đọc các cột metadata được phép từ P03, ghép P02/Gold và áp dụng cách ly định danh; số dòng thay đổi theo nguồn. Doanh thu thật được đọc qua hàm riêng sau dự đoán, không nằm trong raw record/ma trận. Dữ liệu hiện tại có 4.194 phim sau cách ly 14 dòng; đây là số snapshot, không hardcode. Form mới hỗ trợ nhiều thể loại và các số đếm credits đã biết; trường không biết giữ thiếu.

Không sử dụng trực tiếp `P03.franchise_key` để suy ra membership: The Dark Knight có khóa 3 trong fact, nhưng dimension khóa 3 là Star Wars. Chỉ nhận tên từ P02 đã xác minh, Silver khớp tên/năm và collection Gold; bỏ qua 63 khóa fact chưa được đối chiếu trong catalog hiện tại. Nhãn Star Wars đã được loại khỏi phim này. Lịch sử đầy đủ được fit lại chỉ bằng 2.898 phim train, giữ nguyên trọng số cây/preprocessor/calibration. RMSE/MdAPE doanh thu đầy đủ giữ nguyên; AP/ROC/Brier ROI thay đổi rất nhỏ và đã cập nhật bảng 5.2. Các benchmark đối chứng và OOF trước sửa vẫn là nghiên cứu lịch sử, không tự nhận đã tái huấn luyện chúng.

### 10.2. Profile dành cho phim nhập mới thiếu credits

Không gán median rồi giả rằng credits đã quan sát. Thay vào đó, train một profile GBDT riêng chỉ dùng ngân sách, thời lượng, CPI/năm, mùa vụ, thể loại và metadata tĩnh phù hợp. Không dùng credits hay lịch sử nhân sự/franchise trong profile này; nhóm đó vẫn được sử dụng trong profile đầy đủ. Mỗi phim train có ba view complete/basic/minimal; cùng nhãn và cùng fold thời gian. Không tăng số phim độc lập: train vẫn 2.898 phim, OOF 1.604 phim, hai view kiểm định tạo 3.208 dự đoán.

So sánh bốn cấu hình LightGBM Huber trong ba fold train; chọn RMSE log OOF thấp nhất: hệ số xu thế ngân sách 1,0, 15 lá, 180 cây, learning rate 0,035, min child 40, L2 10. Smearing chọn bằng MAE train OOF; CatBoost cho ba nhiệm vụ ROI được chọn bằng AP OOF so với LightGBM. Platt, ngưỡng F1 và hiệu chỉnh khoảng quantile đều học trong train/OOF. Validation không dùng để fit; được xem lại để kiểm tra phát hành, nên không là đánh giá độc lập.

| Đầu vào / chỉ số | Trước sửa | Profile mới |
| --- | ---: | ---: |
| Basic: RMSE log | 1,7242 | 0,8920 |
| Basic: R² log | -0,9258 | 0,4846 |
| Basic: MAE triệu USD | 156,06 | 90,10 |
| Basic: MdAPE | 79,66% | 47,22% |
| Minimal: RMSE log | 1,7166 | 0,8932 |
| Minimal: MdAPE | 78,87% | 46,71% |

Basic là năm/ngân sách/tháng/thời lượng/thể loại chính; minimal thiếu cả thời lượng. Các số là kết quả cùng 646 phim, không so đầu vào khác nhau để tạo mức cải thiện. Phân loại basic: F1 hòa vốn 0,8869 → 0,9513; ROI ≥ 1 từ 0,1800 → 0,8233; bom tấn 0,1672 → 0,5074. Brier cả ba giảm, nhưng AP ROI ≥ 1 giảm 0,75174 → 0,75165 và AP bom tấn giảm 0,57961 → 0,57848. Minimal AP ROI ≥ 1 cũng giảm 0,75695 → 0,75134. Không kết luận mọi chỉ số cùng tốt lên.

| Phim | Doanh thu snapshot (triệu USD) | Form cũ | Profile basic mới | Catalog đầy đủ |
| --- | ---: | ---: | ---: | ---: |
| The Dark Knight | 1.008,48 | 74,60 | 501,67 | 544,18 |
| Avatar | 2.923,71 | 89,71 | 510,48 | 751,90 |
| Iron Man | 585,17 | 69,64 | 260,30 | 441,04 |
| Finding Nemo | 940,34 | 44,98 | 246,48 | 336,76 |

Đây là minh họa lỗi còn lớn ở các phim doanh thu cực cao, không phải lựa chọn bốn phim để thay đánh giá toàn tập. Khoảng P10/P90 mới có coverage basic 78,33%, minimal 76,63%, thấp hơn danh nghĩa 80%; độ rộng trung bình lần lượt 256,08 và 238,94 triệu USD. Không cam kết doanh thu thật nằm trong khoảng hay dự đoán tương lai chính xác hơn.

### 10.3. Bàn giao và kiểm tra

ZIP chứa cả profile complete và sparse; `BoxOfficePredictor().for_input_profile("sparse")` chạy không cần nguồn. Dashboard mặc định cho chọn phim có sẵn; chỉ metadata đi vào dự đoán, doanh thu thật hiển thị sau đó. Nhập mới thiếu credits tự chọn sparse; SHAP và đường cong ngân sách dùng cùng profile, không giải thích nhầm model. Đã bỏ theme Plotly tự đổi màu chữ gây khó đọc trên nền sáng.

`run_all.py` tạo/tái sử dụng sparse profile có checksum/fingerprint nguồn, code và khóa train. Pipeline không cố định danh sách phim, số dòng hoặc ngân sách để làm khớp doanh thu. Sáu hình 300 DPI đã cập nhật; biểu đồ what-if dùng sparse profile vì kịch bản thiếu credits. Số liệu và bằng chứng mới ở `input_repair` trong JSON. Lượt bộ kiểm thử sau sửa đầu vào ghi nhận 293 passed; các kiểm tra cuối sau đóng gói được ghi riêng, không coi số test là độ chính xác mô hình.
