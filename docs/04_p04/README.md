# P04 - Dự báo doanh thu phòng vé và phân loại phim bom tấn

**Nguyễn Đức Nguyên - MSSV 202416305.** Bản bàn giao: GBDT hồi cứu, `studio_refinement_train_oof` (đuôi phiên bản `input-repair-v1/studio-blockbuster-90c536f40175`). Đạt 20/21 phép so sánh hiệu năng; F1 hòa vốn chưa vượt baseline luôn dương. Chưa chứng nhận dự báo tiền phát hành hay đánh giá độc lập mới. ROI ở đây là `(revenue - budget) / budget`, không phải lợi nhuận ròng.

**Đối chiếu phiên bản kết quả:** `selected_model.archive_sha256` trong `ket_qua_validation.json` là mã băm gói tại thời điểm đánh giá complete trước cập nhật sparse (`2e5d64a0…`), không phải checksum gói hiện tại (`a16f1da9…`). Checksum hiện hành được kiểm tra qua file `.sha256.json` bên cạnh ZIP. Không sửa mã băm lịch sử hoặc coi kết quả validation cũ là đánh giá mới của toàn bộ gói hiện tại.

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables Manifest)

Các đường dẫn dưới đây tính từ thư mục gốc repository.

| Sản phẩm | Đường dẫn | Cách dùng |
| --- | --- | --- |
| Model và runtime tự chứa | `deliveries/p04/p04-release-01/p04-release-01-team.zip` | `BoxOfficePredictor()` tự đọc ZIP; không cần artifacts huấn luyện |
| Checksum ZIP | `deliveries/p04/p04-release-01/p04-release-01-team.zip.sha256.json` | Đối chiếu SHA-256 trước khi nạp |
| Pipeline một lệnh | `src/04_box_office_prediction/run_all.py` | Định vị nguồn, audit, CV/Optuna, lưu, vẽ và đóng gói |
| API dự đoán | `src/04_box_office_prediction/predictor.py` | `predict`, `predict_raw`, `predict_one_raw`, `get_tree_explainer_bundle` |
| Số liệu và bằng chứng | `docs/04_p04/ket_qua_validation.json` | `selected_model`, `commit3_candidate`, `pipeline`, `commit5_verification`, `commit6_verification` |
| Sáu biểu đồ 300 DPI | `docs/04_p04/figures/` | Danh sách bên dưới; bản sao tại `src/04_box_office_prediction/outputs/figures/` |
| Kiểm thử P04 và dashboard | `tests/test_04_box_office_prediction/`, `tests/test_10_web_dashboard/` | Lượt ngày 30/11/2026 đạt 312 test; warning được coi là lỗi |
| Model/bảng dự đoán sinh tại máy | `src/04_box_office_prediction/artifacts/training/` | `training_plan.joblib`, `model_selection.json`, `validation_predictions.csv`, `roi_predictions.csv`; Git bỏ qua |

Sáu hình: `validation_revenue.png`, `validation_roi.png`, `budget_response_example.png`, `model_comparison_benchmark.png`, `feature_importance_drivers.png`, `residual_cohort_diagnostics.png`. Metadata PNG khoảng 299,9994 DPI là cách biểu diễn 300 DPI theo pixels/mét, không phải ảnh thiếu độ phân giải.

### Cài đặt và tái lập

Khuyến nghị Python 3.10-3.12; mới kiểm tra thực tế trên Windows/Python 3.12. Từ thư mục gốc, dùng Python của venv:

```bash
./.venv/Scripts/python.exe -m pip install -r src/04_box_office_prediction/requirements-p04.txt
./.venv/Scripts/python.exe -m src.04_box_office_prediction.run_all
./.venv/Scripts/python.exe -m pytest tests/test_04_box_office_prediction -q
```

Pipeline ghi đè mặc định. Chạy hai lần liên tiếp và dùng `echo $?` ngay sau mỗi lần trong Git Bash để kiểm tra mã thoát 0. `CACHE HIT` tái sử dụng checkpoint có checksum/fingerprint khớp; đổi nguồn/cấu hình/code huấn luyện sẽ tính lại, `--force-retrain` buộc chạy lại. Bản bàn giao hiện có `performance_passed=false` vì F1 hòa vốn chưa vượt baseline luôn dương, không phải lỗi thực thi. Pytest P04 tắt cache tùy chọn để tránh lỗi quyền Windows, vẫn coi warning là lỗi. Không cần xóa cache hay đổi quyền hệ thống.

### Khi nhóm cập nhật dữ liệu

Xem `python -m src.04_box_office_prediction.run_all --help`. Có thể chỉ định `--input-root`, `--p03-path`, `--p02-run`, các mốc `--train-end-year`/`--validation-end-year`/`--test-end-year` và các lát cắt `--fold`. Nguồn mới phải có schema/hợp đồng và định danh đồng bộ. Chọn lại trong train, giữ validation/test tách biệt; không bảo đảm chỉ số sẽ tăng khi dữ liệu thay đổi. Sau khi chốt phải đồng bộ JSON, biểu đồ, tài liệu và ZIP/checksum.

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Start cho P09 & P10)

Tên thư mục bắt đầu bằng số nên dùng `importlib`, không viết câu lệnh `from src.04_...` vốn sai cú pháp Python. Ví dụ chạy từ thư mục gốc sau khi cài thư viện.

### a. Dự đoán hàng loạt từ 11 cột P02

```python
import importlib
import pandas as pd

P04 = "src.04_box_office_prediction"
config = importlib.import_module(f"{P04}.config")
consumer = importlib.import_module("src.02_data_quality.consumer")
Predictor = importlib.import_module(f"{P04}.predictor").BoxOfficePredictor
run = config.ensure_p02_run()
columns = consumer.candidate_feature_names(run)  # Kiểm tra bundle; opt-in hồi cứu.
candidates = pd.read_parquet(
    run / "features/p04_candidate_features.parquet", columns=["movie_key", *columns]
)
# Chỉ chọn vài dòng để thử; bỏ head khi thực sự cần suy luận toàn bộ bảng.
sample = candidates.set_index("movie_key")[columns].head(5)
result = Predictor().predict(sample)
print(result[["revenue_usd", "high_roi_score", "prob_blockbuster"]])
```

Đây là tương thích schema cũ: tên mật độ cạnh tranh được ánh xạ sang `competition_density`, các cột mở rộng vắng mặt được điền theo train. Không tự tạo năm/CPI/lịch sử nghệ sĩ. Mức thiếu đầu vào cao có thể làm kết quả kém hơn bộ đặc trưng đầy đủ; không coi suy luận hàng loạt là kết quả đánh giá khi chưa có nhãn/split hợp lệ.

### b. Kịch bản What-if cho P10

```python
import importlib
Predictor = importlib.import_module("src.04_box_office_prediction.predictor").BoxOfficePredictor
p = Predictor().for_input_profile("sparse")  # Thiếu credits: dùng profile đã học riêng.
movie = {
    "year": 2009, "budget_usd": 25_000_000, "runtime_minutes": 115,
    "release_month": 7, "genre": "Action, Adventure", "mpaa": "PG-13",
    "country": "United States", "original_language": "en",
}
response = p.predict_one_raw(movie)
print(response["prediction"])
```

Thay ngân sách và gọi lại cho cùng metadata để khảo sát phản ứng của mô hình. Profile `sparse` không sử dụng số đếm credits hoặc lịch sử nhân sự/franchise; profile mặc định `complete` nhận bộ đặc trưng đầy đủ. Không diễn giải đường cong thành hiệu quả đầu tư nhân quả. Với năm chưa có CPI trong bundle, phải truyền `cpi_multiplier` có nguồn rõ ràng; không tự thay bằng năm đã biết.

### c. TreeSHAP cho P09

```python
import importlib
import shap
p = importlib.import_module("src.04_box_office_prediction.predictor").BoxOfficePredictor()
tree, X, names = p.get_tree_explainer_bundle(task="revenue")
explanation = shap.TreeExplainer(tree)(X.iloc[:3])
print(names, explanation.values.shape)
```

`task` nhận `revenue`, `breakeven`, `roi` (bí danh `high_roi`) hoặc `blockbuster`. X mặc định là mẫu train đã tiền xử lý trong bundle, không phải phim nhập trên giao diện. Muốn giải thích phim cụ thể, tạo `features = p.prepare_raw_features(movie)` rồi truyền `features=features`. SHAP giải thích đầu ra thô của cây: phần dư log doanh thu hoặc raw margin phân loại; không cộng trực tiếp thành USD/xác suất đã hiệu chỉnh. Xu thế ngân sách và smearing nằm ngoài SHAP cây hồi quy.

## 3. Quy Cách Lược Đồ & Ràng Buộc Dữ Liệu (Schema & Data Contracts)

### Đầu vào

| API/trường | Kiểu và ràng buộc |
| --- | --- |
| `predict(features)` | DataFrame hoặc mapping số; các cột thuộc schema đã lưu, thiếu được điền theo train, giữ index |
| `predict_raw` / `predict_one_raw` | Thông tin phim thô; bắt buộc `year` và `budget_usd` cho bundle hiện tại |
| `year`, `budget_usd` | Năm nguyên; ngân sách USD danh nghĩa dương, hữu hạn |
| `runtime_minutes`, `release_month` | Thời lượng dương; tháng nguyên 1-12 hoặc thiếu, không giả ngày 01/01 |
| `genre`, `mpaa`, `country`, `original_language` | Chuỗi metadata; không dùng rating/votes thay phân loại độ tuổi |
| `director`, `star`, `company`, `franchise_name` | Metadata định danh; chuẩn hóa và tra thống kê đã fit; thực thể mới có thể thiếu lịch sử |
| `cpi_multiplier` | Hệ số dương, cần cung cấp nếu năm không có trong bảng CPI đã lưu |
| Đếm người/thể loại/cạnh tranh | Số nguyên không âm khi được cung cấp; `lead_cast_count` tối đa 5 |
| `competition_density_snapshot` | Bí danh của `competition_density` chỉ cho đầu vào số v2; không truyền cả hai tên |

Không đưa `movie_key` hoặc metadata nguồn vào `predict()` như đặc trưng số; giữ khóa ở index. Các trường `revenue`, `revenue_real`, `roi`, `is_blockbuster`, rating, votes, awards hay nhãn hậu phát hành không được nhận làm đầu vào dự đoán. Không fit encoder/imputer/calibrator trên validation/test. Lịch sử chỉ dùng nhãn phim có `year < t`; điều này chưa chứng minh doanh thu đã được công bố trước ngày công chiếu phim mới.

### Đầu ra

`predict()`/`predict_raw()` trả DataFrame. `predict_one_raw()` trả mapping JSON với kết quả tại khóa `prediction`, kèm thông tin định nghĩa/chế độ; không trả trực tiếp một số doanh thu.

| Trường trong `prediction` | Ý nghĩa |
| --- | --- |
| `revenue_usd`, `predicted_revenue_usd` | Hai tên cho dự báo điểm doanh thu USD danh nghĩa |
| `revenue_usd_p10`, `revenue_usd_p90` | Hai đầu khoảng quantile/CQR, coverage đánh giá thực nghiệm |
| `expected_roi_pct` | `100 * (revenue_usd / budget_usd - 1)`, không phải lợi nhuận ròng |
| `prob_breakeven` | Xác suất đã hiệu chỉnh cho ROI ≥ 0 |
| `high_roi_score`, `prob_high_roi` | Hai tên cho xác suất ROI ≥ 1 |
| `prob_blockbuster`, `is_blockbuster_pred` | Xác suất và quyết định theo ngưỡng train cho ROI ≥ 2,5 |
| `missing_feature_count`, `budget_imputed` | Thông tin thiếu/điền đầu vào |
| `mode`, `model_version` | Phạm vi hồi cứu và phiên bản model |

Ba xác suất có thứ tự `prob_breakeven ≥ high_roi_score ≥ prob_blockbuster` sau phép chiếu đơn điệu. Phân loại dùng các mô hình riêng nên không bắt buộc trùng nhãn tính từ dự báo điểm doanh thu.

Chỉ nạp joblib từ gói nhóm tin cậy: pickle có thể thực thi mã. Checksum phát hiện thay đổi byte, không xác thực người gửi. Khi bàn giao runtime mới, cập nhật ZIP/checksum và `selected_model` trong JSON cùng nhau.

## 4. Tài Liệu Nghiên Cứu Chi Tiết (Deep-Dive Documentation)

- [Báo cáo P04](BAO_CAO_P04.md): dữ liệu, phương pháp, kết quả, sai số, nghiệm thu và giới hạn.
- [Tổng quan nghiên cứu](TONG_QUAN_NGHIEN_CUU.md): tài liệu gốc và cách áp dụng đúng phạm vi.
- [Kết quả và provenance JSON](ket_qua_validation.json): nguồn chuẩn của các bảng số liệu; `legacy_pre_commit4` chỉ là lịch sử.
- [Chương LaTeX](chapter_p04.tex), [báo cáo tổng](../../BaoCao_TongKet_IT4930.pdf).
- [README mã nguồn](../../src/04_box_office_prediction/README.md): lịch sử các bước phát triển và lệnh nghiên cứu.

Hiện đạt **20/21 phép so sánh hiệu năng**; tỷ lệ 95,24% không phải độ chính xác dự đoán. F1 bom tấn 0,6577 vượt Logistic 0,6483; chỉ còn F1 hòa vốn bằng baseline luôn dương. Validation đã được xem nhiều lần; test cũ từng được xem, không có đánh giá độc lập mới. Biểu đồ phần dư chưa chứng minh riêng lợi ích CPI/thể loại; cần phép thử ablation phù hợp. Phân hệ 3 đã nối model P04 thật; không suy rộng thành đã tích hợp toàn bộ phân hệ P09.

### Đối chiếu hướng dẫn nhóm trưởng

| Công việc | Trạng thái có bằng chứng |
| --- | --- |
| 1. Môi trường và định vị nguồn | Đã nghiệm thu trên Windows/Python 3.12; không suy rộng sang mọi môi trường |
| 2. Đặc trưng và lịch sử | Đạt tiêu chí độ thiếu và bất biến trước nhãn cùng năm/tương lai |
| 3. GBDT và API | Đã bàn giao bản studio; còn một so sánh F1 hòa vốn chưa đạt |
| 4. Pipeline và biểu đồ | Có bằng chứng lịch sử hai lượt liên tiếp mã 0; sáu hình hiện tại đạt 300 DPI. Lượt cập nhật tài liệu không chạy lại huấn luyện |
| 5. Kiểm thử P04 | Ngày 30/11/2026: 312 test P04/dashboard đạt, warning được coi là lỗi; không phải kiểm thử toàn repo |
| 6. Tài liệu P04 | Đã cập nhật; chương P04 biên dịch sạch. Cảnh báo ngoài P04 cần phối hợp nhóm |
| Hướng dẫn chung: dashboard thật | Phân hệ 3 nạp ZIP P04, suy luận và giải thích phim được nhập; xem `dashboard_integration` trong JSON |

**Đối chiếu lại tiến độ.** Commit 2 đã đạt nghiệm thu trước các lượt tối ưu mới. Bộ mã hóa mùa vụ, thể loại, MPAA, quốc gia, CPI và các thống kê lịch sử đạo diễn/diễn viên/hãng/franchise đã có trong P04. Tỷ lệ thiếu mùa vụ train giảm còn 0,0690%, thể loại còn 0%; kiểm tra thay/xóa nhãn năm cùng hoặc sau năm truy vấn đã đạt. Việc nối thêm Silver và nghiên cứu hiệu quả hãng là cải thiện độ phủ, cách biểu diễn và chất lượng dự báo của phần đã hoàn thành.

Gói mặc định tại `selected_model` đã nâng từ 19/21 lên **20/21** nhờ tầng bom tấn studio, F1 tăng 0,627503 → 0,657698. Doanh thu, khoảng dự báo và hai nhiệm vụ ROI cha giữ nguyên từng giá trị trên 646 phim validation. Bộ đầu vào có 74 cột nền và 11 thống kê hãng; cây nền dùng 95 cột, cây bom tấn mới 117 cột. API số cũ thiếu ngữ cảnh dùng nhánh nền; profile `sparse` giữ nguyên. Xem `studio_refinement_release` trong JSON để kiểm tra bảo vệ kết quả và gói chạy độc lập. Chỉ còn F1 hòa vốn bằng baseline luôn dương (cùng 0,951299), nên trạng thái hiệu năng tổng vẫn false.

`_init_box_office_simulator()` trong `src/10_web_dashboard/data_gateway.py` nạp `BoxOfficePredictor()` một lần từ ZIP có checksum, không fit model khi mở web. `simulate_box_office()` trả dự báo và ba xác suất từ P04; giao diện `subsystem3_box_office_simulator.py` dùng tên nhân sự/franchise để tra lịch sử đã fit, không đổi điểm sức mạnh 0–1 thành đặc trưng. Mặc định minh họa năm 2009 và để metadata chưa biết ở trạng thái thiếu. Năm ngoài bảng CPI phải có hệ số do người dùng cung cấp. Preset là kịch bản giả định, không phải phim hoặc hiệu quả đầu tư đã xác minh.

Chạy `python -m streamlit run src/10_web_dashboard/app.py`, chọn **Phân hệ 3** và bấm **Nạp lại model và metadata P04** sau khi cập nhật bản bàn giao. Có hai cách:

1. **Chọn phim có sẵn:** tìm tên/năm, ví dụ The Dark Knight (2008), rồi bấm **Dự đoán phim đã chọn**. Chương trình nạp metadata đầy đủ từ P01–P03; doanh thu thật được đọc riêng sau dự đoán để hiển thị sai số. Không đưa doanh thu/ROI/rating vào đặc trưng.
2. **Nhập phim / kịch bản mới:** nhập năm/ngân sách/thể loại, bổ sung nhiều thể loại, tháng, thời lượng, độ tuổi, hãng, quốc gia và ngôn ngữ nếu biết. Mở **Nhân sự và franchise (tùy chọn)** để nhập tên và ba số đếm credits. Nếu thiếu một trong ba số đếm, dùng profile `sparse` học riêng bằng train: các tên nhân sự/franchise không được dùng để tính lịch sử trong profile này. Nếu có đủ số đếm đã xác minh, dùng `complete`; tên chưa nhận diện hoặc chưa có lịch sử trước năm phim vẫn được xử lý thiếu. Không giả số diễn viên để bật profile đầy đủ. Không biết franchise được giữ thiếu, khác với xác nhận phim không thuộc franchise. **Điều chỉnh lạm phát (tùy chọn)** cho phép nhập hệ số CPI có nguồn đối chiếu; nếu không tích ô, hệ thống tự tra CPI theo năm.

Màn hình kết quả gồm USD, P10–P90, ROI, ba xác suất và đối chiếu doanh thu thật nếu chọn phim có sẵn. Mã phiên bản, bảng trường thiếu và thông báo về tiêu chí hiệu năng không còn hiển thị trên màn hình dự đoán; dữ liệu chẩn đoán vẫn giữ trong API, còn số liệu nghiệm thu được ghi trong JSON và báo cáo. Việc dọn giao diện không đổi mô hình hay trạng thái nghiệm thu. Đường cong ngân sách và SHAP dùng cùng profile với dự báo điểm. Waterfall có giá trị nền, sáu đóng góp lớn và tổng phần còn lại; tổng khớp đầu ra cây phần dư log, không phải USD cuối. Không có gói/model hợp lệ thì hiển thị lỗi, không thay bằng dữ liệu giả.

### Sửa chất lượng đầu vào và profile nhập thiếu metadata

Nguồn số liệu mới: `input_repair` trong JSON. Trên cùng 646 phim validation, với đầu vào cơ bản chỉ gồm năm, ngân sách, tháng, thời lượng và thể loại chính:

| Chỉ số | Model đầy đủ nhận đầu vào thiếu trước sửa | Profile nhập thiếu mới |
| --- | ---: | ---: |
| RMSE log | 1,7242 | 0,8920 |
| R² log | -0,9258 | 0,4846 |
| MAE (triệu USD) | 156,06 | 90,10 |
| MdAPE | 79,66% | 47,22% |

Profile `complete` giữ RMSE log 0,7875 và MdAPE 45,21%; không dùng profile rút gọn để thay model đầy đủ. Đã chặn khóa franchise chưa đối chiếu, ví dụ The Dark Knight không còn bị gắn Star Wars, và fit lại lịch sử chỉ trên train. Sửa nguồn làm AP/ROC/Brier đầy đủ thay đổi rất nhỏ; không tuyên bố mọi chỉ số đều tốt hơn. Một số AP của profile nhập thiếu cũng giảm nhẹ so với model cũ nhận đầu vào thiếu, trong khi F1/Brier và sai số doanh thu cải thiện.

Profile mới chọn trong bốn cấu hình LightGBM Huber qua ba fold thời gian. Ba cách che metadata của mỗi phim chỉ là augmentation của cùng phim, không tăng số phim độc lập; các bản sao không đi sang fold khác. Smearing, calibration, ngưỡng và hiệu chỉnh khoảng dự báo chỉ học từ train/OOF. Coverage P10–P90 trên validation: 78,33% cho đầu vào cơ bản, 76,63% khi thiếu cả thời lượng; không bảo đảm coverage 80% trên dữ liệu mới.

`run_all.py` tự tạo/tái sử dụng profile có checksum và fingerprint nguồn/code. Có thể nghiên cứu riêng bằng `python -m src.04_box_office_prediction.models --sparse-input --output <thu-muc-moi>`; sau nghiệm thu, `--attach-sparse-input <bundle-profile> --output <bundle-moi>` gắn profile mà không thay trọng số cây đầy đủ. Bundle và ZIP mang cả hai profile, đọc được khi không có dữ liệu nguồn; catalog cần nguồn P01–P03 tại máy.

Kiểm thử tích hợp bằng `python -m pytest tests/test_04_box_office_prediction tests/test_10_web_dashboard -q -p no:cacheprovider -W error`: lượt ngày 30/11/2026 đạt **312 test** trong 240,59 giây, mã thoát 0. Luồng form và điều hướng `app.py` tới Phân hệ 3 được kiểm tra bằng Streamlit `AppTest`; kiểm tra luồng trang không đồng nghĩa chứng nhận chất lượng dự báo trên phim tương lai. Sau khi thay đổi form phải bấm Dự đoán lại; kết quả giữ từ lần bấm gần nhất và xóa khi lần dự đoán mới bị lỗi.

### Nghiệm thu tài liệu và biên dịch

Cần TeX Live/MiKTeX với hỗ trợ tiếng Việt (`vntex`) và các gói của báo cáo (`tcolorbox`, `tikzfill`, `listingsutf8`, `titlesec`, `booktabs`, ...); đây không phải thư viện Python. Từ thư mục gốc:

```bash
pdflatex -interaction=nonstopmode BaoCao_TongKet_IT4930.tex
pdflatex -interaction=nonstopmode BaoCao_TongKet_IT4930.tex
```

Trên máy hiện tại, công cụ portable nằm trong `src/04_box_office_prediction/artifacts/report-tools/TinyTeX/bin/windows/`; có thể gọi trực tiếp `pdflatex.exe` tại đó, không cần sửa PATH hệ thống. Công cụ này là artifact cục bộ, không nằm trong gói Git.

Lượt cập nhật ngày 30/11/2026 biên dịch lại báo cáo theo mã nguồn `main` hiện tại và chương P04 mới. Hai lượt cuối kết thúc mã 0, không lỗi LaTeX/thiếu tham chiếu/glyph; chương P04 có đủ sáu hình, không cảnh báo tràn. Đã kiểm tra ảnh render toàn bộ chương P04. Báo cáo chung còn **16 cảnh báo tràn ngang và 6 tràn dọc ngoài P04**; theo lựa chọn của người phụ trách, giữ nguyên nội dung và bố cục các phần khác như `main`. Vì vậy **chưa đạt tiêu chí 0 cảnh báo tràn trên toàn PDF**, không đánh dấu tiêu chí này pass. Bằng chứng, SHA-256 PDF và phạm vi hiện tại được ghi tại `commit6_verification.latest_review` trong JSON; các mục biên dịch cũ là lịch sử.

Theo yêu cầu giữ Chương 1 theo `main` của kế hoạch Commit 6, một số đoạn tổng quan dùng chung vẫn mô tả Ridge/Logistic cũ. Hồ sơ chuyên đề P04, Chương P04 và kết luận P04 đã mô tả GBDT hiện tại; dùng các phần đó và JSON khi tra cứu kết quả. Những đoạn tổng quan cũ cần thống nhất với nhóm trưởng trước khi sửa định hướng chung, không dùng chúng làm thông số bản bàn giao mới.
