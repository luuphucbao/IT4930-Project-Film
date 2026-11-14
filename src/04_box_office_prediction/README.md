# P04 — Chuẩn bị dữ liệu dự báo doanh thu

**Trạng thái:** Đã tạo gói bàn giao mô hình hồi cứu P04; chưa đánh giá trên dữ liệu độc lập mới.

## File hiện có

| File | Nhiệm vụ |
| --- | --- |
| `config.py` | Đường dẫn dữ liệu và mốc năm của thực nghiệm. |
| `data.py` | Chọn phim lịch sử, tách đầu vào và mục tiêu, chia tập theo thời gian. |
| `data_checks.py` | Báo cáo dữ liệu thiếu, đối chiếu ngân sách, cảnh báo định danh và kiểm tra đặc trưng P02. |
| `preprocessing.py` | Tạo bộ điền trung vị kèm cột đánh dấu thiếu. |
| `predictor.py` | Nạp bundle, chuyển thông tin phim và dự đoán doanh thu/ROI. |
| `delivery.py` | Tạo gói bàn giao mô hình, mã dự đoán, manifest và checksum. |
| `baseline.py` | Huấn luyện và đánh giá Dummy, Ridge trên tập validation. |
| `classification.py` | Tạo nhãn ROI ≥ 2,5 và đánh giá baseline phân loại. |
| `experiments.py` | So sánh mô hình và chạy các nghiên cứu đặc trưng train/validation. |
| `history_audit.py` | Khảo sát lịch sử Star Power và franchise. |
| `tuning.py` | Thử Optuna cho Huber theo các giai đoạn trong train. |
| `classification_selection.py` | Chọn ngưỡng và so sánh phân loại theo thời gian. |
| `error_analysis.py`, `feature_importance.py` | Phân tích sai số và đặc trưng trên validation. |
| `requirements-p04.txt` | Thư viện bổ sung đã dùng trong môi trường P04. |
| `inspect_data.py` | Chạy các bước khảo sát và thử nghiệm hiện tại. |

Các file so sánh phục vụ thực nghiệm và tái lập. Gói bàn giao cục bộ ở `deliveries/p04/p04-release-01/` gồm ZIP, checksum và hướng dẫn; xem [cách sử dụng gói](../../docs/04_p04/README.md#5-sử-dụng-gói-bàn-giao-p04).

## Chạy kiểm tra

Tại thư mục gốc repository, sau khi chuẩn bị môi trường và dữ liệu theo [hướng dẫn bàn giao P04](../../docs/04_p04/README.md):

```bash
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe -m pip install -r src/04_box_office_prediction/requirements-p04.txt
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.inspect_data
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction -q
```

Requirements P04 khai báo dải phiên bản cho Python 3.10–3.12 và gồm phụ thuộc đọc Parquet, học máy, vẽ biểu đồ, kiểm thử. Môi trường đã huấn luyện bundle cũ được ghi riêng trong manifest bàn giao; dải phiên bản không bảo đảm tương thích mọi bundle pickle cũ.

### Tiến độ sửa theo kế hoạch nhóm trưởng

Bước 1: bỏ phụ thuộc vào tên run P02 cố định. Khi chạy mặc định, chương trình tìm bản P02 đã giải nén tại `src/02_data_quality/artifacts/p02-release-02/`, rồi `team-release-02/`; nếu chưa có thì giải nén ZIP bàn giao vào `artifacts/cache/p02-release-02/` của P04. Chỉ tự chọn khi tìm được một run. P03 ưu tiên `src/03_eda_analytics/outputs/p03_analysis_table.parquet`, dự phòng tại `deliveries/p03/p03-release-01/data/`.

Đường dẫn tùy chỉnh qua `--p02-run` và `--p03-path` phải tồn tại; thiếu dữ liệu sẽ báo lỗi thay vì đổi sang snapshot mặc định. Consumer P02 và fingerprint dùng cùng đường dẫn đã định vị. Cơ chế này không thay đổi dữ liệu P01–P03 hay chứng nhận đặc trưng trước công chiếu.

Danh sách `er_suspects.csv` ưu tiên `src/03_eda_analytics/extra/outputs/`, dự phòng `deliveries/p03/p03-release-01/data/` trong cùng snapshot. Cách ly định danh và fingerprint chọn cùng tệp. `data.open_gold_catalog()` tạo DuckDB trong bộ nhớ với sáu views đọc trực tiếp `data/03_gold/`: `dim_movie`, `bridge_movie_genre`, `dim_genre`, `bridge_movie_person`, `dim_person`, `dim_franchise`. Dùng context manager để đóng kết nối; thiếu bảng được báo rõ. Việc tạo đặc trưng từ các views thuộc bước 2.

Nghiệm thu bước 1 trên Windows/Python 3.12.14: cài riêng `requirements-p04.txt` vào venv mới thành công, `pip check` không có xung đột, **174 test P04 đạt**. Mô phỏng chưa cài Optuna vẫn thu thập đủ 174 test. Bản sao mã nguồn cùng P03 và ZIP P02 (không có P02 giải nén sẵn) tự giải nén và đọc được **4.208 / 96.187 dòng**; đây là số của snapshot kiểm chứng, không phải điều kiện cố định trong mã nạp dữ liệu. Đã mở đọc cả sáu bảng Gold thật. Chưa chạy nghiệm thu trên Python 3.10/3.11 hay hệ điều hành khác.

Lệnh kiểm tra dữ liệu đúng cú pháp, vì tên thư mục `04_box_office_prediction` bắt đầu bằng số:

```bash
./.venv/Scripts/python.exe -X utf8 -c "import importlib; d=importlib.import_module('src.04_box_office_prediction.data'); a,b=d.load_raw_data(); print(len(a),len(b))"
```

### Commit 2 — đặc trưng đa nguồn và lịch sử

Đã có chế độ `experiments --prepare-features` dùng P03, Gold và membership P02, đọc P03 chỉ đến cuối validation. Bộ đặc trưng phiên bản mới gồm 74 cột trên snapshot hiện tại; không cố định số phim khi dữ liệu thay đổi. Các cột doanh thu, lợi nhuận, ROI, rating và tổng doanh thu franchise không được đưa vào X.

| Nhóm | Quy tắc |
| --- | --- |
| Mùa vụ | `sin/cos(2*pi*month/12)`, Hè 5–7, Lễ 11–12; tính nhất quán lại cho toàn bộ dữ liệu mới. Bundle cũ giữ quy ước P02 `month-1`, Hè 5–8. Không dùng ngày 01/01 placeholder của MovieLens làm tháng thật. |
| Thể loại | Hợp nhất Gold bridge với P03, 19 cờ TMDB và primary genre. Có cờ `other` cho Biography/nhãn ngoài TMDB, không tự đổi Biography thành Drama. `genre_count` đếm các thể loại được quan sát, không bảo đảm danh sách nguồn đầy đủ. |
| Metadata | MPAA G/PG, PG-13, R, Other và missing; cờ Mỹ, tiếng Anh, hãng lớn dựa trên taxonomy tên đã khai báo. Không biết ngôn ngữ/hãng thì giữ thiếu. |
| CPI | P03 dùng năm gốc **2001**, P04 mới dùng **2024** từ bảng CPI của P03. Giữ mục tiêu log doanh thu danh nghĩa; thêm `budget_real_log1p`, `cpi_deflator_log`, `release_decade_trend`. `budget_per_minute` dùng USD thực 2024/phút. Có hàm chuyển tiền thực/danh nghĩa hai chiều; năm ngoài bảng cần hệ số CPI rõ ràng. |
| Cạnh tranh | Đếm các phim khác cùng năm/tháng trong lịch P03/Gold có tháng thực, loại chính phim đó. Đây là mật độ catalog hồi cứu, không phải bằng chứng lịch phát hành đã được công bố trước dự báo. |
| Lịch sử | `HistoricalEntityEncoder.fit(X_train, y_reg_log)` lưu thống kê theo năm; `transform` chỉ tra năm `< t`, không cập nhật từ validation. Sức hút nhân sự/hãng dùng trung bình log doanh thu có làm trơn về trung bình lịch sử trước t; star hit rate dùng ROI ≥ 1. Số phim lịch sử được lấy trung bình theo các thực thể có mặt trong một phim. |
| Định danh | Tên nhân sự chuẩn hóa chỉ nối với person_key nếu duy nhất; tên trùng nhiều khóa bị loại khỏi fallback. Tên chưa có ID vẫn là liên kết ứng viên. Franchise lấy membership P02, khóa P03, collection Gold và Silver khớp duy nhất tên phim + năm; không tin trực tiếp tmdb_id của Silver. Không tìm thấy liên kết không chứng minh phim độc lập. |

`PreReleaseFeatureBuilder` là transformer sklearn, dùng được trong `make_enriched_pipeline()` để fit lại lịch sử/imputer/scaler trong mỗi fold hồi quy. Với phân loại, phải fit builder trên **log doanh thu train**, sau đó fit classifier trên nhãn ROI; không truyền nhãn 0/1 cho encoder doanh thu. `load_retrospective_study_data(enriched=True)` trả raw X và context ở cuối tuple; context chứa tham số builder và thông tin nguồn. Bộ nạp mặc định vẫn phục vụ baseline cũ để so sánh ở Commit 3.

Bundle mới có thể lưu builder train tại khóa `feature_builder`; khi đó `BoxOfficePredictor.predict_raw()` dùng cùng builder, nhận thêm `year`, thể loại, MPAA, tên nhân sự/hãng/franchise hoặc khóa thực thể đã phân giải. `year` và `budget_usd` là bắt buộc trong chế độ mới. Bundle cũ vẫn dùng hợp đồng raw cũ. Cột nhãn như `revenue` bị từ chối.

Nghiệm thu snapshot: train 2.898, validation 646. Tất cả các cột mùa vụ còn **2/2.898 = 0,0690%** thiếu, đạt **<0,1%**; tất cả cột thể loại/primary genre **0% thiếu**, thời lượng và ngân sách trên phút **0% thiếu**. Không xóa ba phim từng thiếu tháng và không đổi năm/nhãn/chia tập để đạt ngưỡng.

Phần bổ sung nguồn nằm trong [`release_date_evidence.csv`](../../docs/04_p04/release_date_evidence.csv). AFI ghi ngày phát hành Mỹ của *Five Days One Summer* là [7/11/1982](https://catalog.afi.com/Film/56780-FIVE-DAYS-ONE-SUMMER). Chương trình chỉ bổ sung khi khớp IMDb từ Gold, tên, đạo diễn và năm P03. P03 đang thiếu tháng ở thị trường Nhật; tháng Mỹ được dùng **như proxy khác thị trường**, được đánh dấu `release_month_market_proxy=1`, không khẳng định đó là tháng phát hành tại Nhật. Hai bản ghi AFI còn lại cho *O.C. and Stiggs* (1987 so với P03 1985) và *The House on Carroll Street* (1988 so với P03 1987) bị từ chối vì khác năm, tiếp tục giữ thiếu. Bảng bằng chứng có ngày đối chiếu, thị trường, URL nguồn và được lưu hash trong báo cáo; không có movie_key cố định trong mã nạp.

Kiểm tra chống rò rỉ được chạy trên **toàn bộ 2.898 phim train, tại từng năm t**: thay đổi toàn bộ nhãn năm ≥ t hoặc xóa các nhãn đó (NaN), fit lại encoder rồi đối chiếu từng thống kê lịch sử. Mọi kết quả bất biến, sai khác bằng 0. Unit test kiểm tra thêm trường hợp xóa cả dòng tương lai và không còn nhãn quá khứ nào. Encoder bỏ qua nhãn không quan sát được khi fit, không coi nhãn mất là doanh thu bằng 0. Các cột lịch sử vẫn thiếu khi không có phim trước hoặc chưa phân giải được thực thể; imputer học trong fold xử lý những trường hợp này. Chưa có kết luận mô hình tốt hơn trước Commit 3.

Chạy nghiệm thu (thư mục output phải mới):

```bash
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction/test_data_pipeline.py tests/test_04_box_office_prediction/test_predictor.py -q -p no:cacheprovider
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --prepare-features --output src/04_box_office_prediction/artifacts/commit2_check
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction -q -p no:cacheprovider
```

Output gồm đúng hai file local: `feature_preparation.json` (độ thiếu theo tập/cohort, các fold, kiểm tra nghiệm thu, SHA-256 nguồn), `feature_preparation.joblib` (builder và ma trận phục vụ Commit 3). Báo cáo ghi `acceptance_checks.passed=true` khi đạt cả hai tiêu chí; nếu không đạt thì chương trình báo lỗi sau khi lưu báo cáo để đối chiếu. Thư mục `commit2_verified/` là lần chạy kiểm chứng hiện tại. Chỉ nạp joblib tin cậy. Không sửa ZIP bàn giao, mô hình, hình hoặc số liệu validation cũ. Kết quả test mới nhất: **187 passed**, gồm kiểm thử nhãn cùng năm/tương lai, cold start, serialization, CPI và raw inference.

Trên Windows từng gặp `PermissionError [WinError 5]` trong thư mục `%TEMP%/pytest-of-*` do quyền sở hữu thư mục tạm. Fixture `tests/test_04_box_office_prediction/conftest.py` chỉ chuyển `tmp_path` của test P04 vào `artifacts/pytest_tmp/` có quyền ghi, tạo thư mục riêng cho mỗi case và dọn sau test. Không thay vị trí tạm của các bộ test khác.

Các bước tiếp theo: đánh giá mô hình và xác suất; nối P09/P10 với bundle thật; sửa biểu đồ và đồng bộ báo cáo. Hiện `run_all.py` còn biểu đồ dùng số ghi sẵn và đường PR/ROC dùng nhãn dự đoán; chưa dùng lệnh này để tái xuất báo cáo hoặc ghi đè gói bàn giao trước khi sửa các điểm đó.

Huấn luyện hai mô hình, lưu bundle và tạo bảng/biểu đồ validation cho doanh thu và ROI trong một lệnh:

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --run-revenue
```

Lệnh tạo `artifacts/revenue_run/` và không ghi đè thư mục đã có. Khi chạy lại, thêm `--output src/04_box_office_prediction/artifacts/revenue_run_moi` hoặc chọn một thư mục mới khác. Kết quả doanh thu nằm trong `validation/`, ROI trong `roi_validation/`. Báo cáo không đánh giá test.

Khi P01–P03 cập nhật, có thể chỉ định snapshot, mốc chia và từng fold qua CLI; dùng `--baseline-bundle` để so sánh hai phương án trên cùng validation mà không tự thay mô hình đã bàn giao. Xem [cách chạy với dữ liệu cập nhật](../../docs/04_p04/README.md#khi-nhóm-cập-nhật-dữ-liệu). Cần nguồn định danh đồng bộ và P02 hợp lệ; không thể bảo đảm chỉ số trên dữ liệu chưa biết sẽ tăng.

Bundle mới lưu hash từng khóa phim train để phát hiện trùng với validation khi so sánh. Bundle cũ thiếu bằng chứng này vẫn dùng được nhưng không xác minh được trùng phim; thay đổi `movie_key` giữa snapshot cũng cần nhóm đối chiếu riêng.

Thêm `--model-selection` vào lệnh `inspect_data` để tối ưu và so sánh các mô hình trên ba giai đoạn trong train; không dùng test trong bước này.

Chạy các nghiên cứu riêng bằng `python -m src.04_box_office_prediction.experiments` với một trong các cờ `--feature-study`, `--loss-study`, `--roi-study`, `--history-study`, `--franchise-study`. Hai cờ lịch sử chỉ là thí nghiệm hồi cứu ngoài danh sách P02; xem kết quả và giới hạn trong [tài liệu P04](../../docs/04_p04/README.md).

Chạy phương án đã chốt bằng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --training-plan`. Lệnh fit Ridge cho doanh thu và chọn phương án ROI theo các fold thời gian; snapshot hiện tại chọn Logistic. Lệnh chỉ báo validation, không chạy test. Pipeline tồn tại trong bộ nhớ, chưa lưu. Phương án ROI, ngưỡng và chỉ số được tính lại khi chạy; xem cấu hình và hạn chế trong tài liệu P04.

Dùng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --save-training-plan` để huấn luyện và lưu hai pipeline cùng cấu hình vào một bundle `artifacts/training/training_plan.joblib`. Bundle được Git bỏ qua và không bị ghi đè; chạy lại với `--output <duong-dan-moi>` nếu cần bản khác. Chỉ nạp file joblib từ nguồn tin cậy; xem chi tiết trong tài liệu P04.

So sánh Ridge và các mô hình cây theo MAE USD qua ba giai đoạn train: `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --revenue-benchmark`. Lệnh chọn theo train, chỉ báo validation của mô hình được chọn và không thay bundle.

Tạo bảng và biểu đồ validation bằng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.error_analysis`. Báo cáo mặc định được lưu ở `artifacts/revenue_validation/` và không ghi đè; dùng `--output-dir <thu-muc-moi>` để chạy lại. Biểu đồ ngân sách là kịch bản giả định, không chứng minh tăng kinh phí làm tăng doanh thu.

## Dự đoán một phim

Lớp có thể nhận thông tin phim ở dạng gốc. Ví dụ trong Python tại thư mục gốc dự án:

```python
import importlib

BoxOfficePredictor = importlib.import_module(
    "src.04_box_office_prediction.predictor"
).BoxOfficePredictor

predictor = BoxOfficePredictor(
    "src/04_box_office_prediction/artifacts/revenue_run/training_plan.joblib"
)
movie = {
    "budget_usd": 12_000_000,  # USD danh nghĩa; số minh họa
    "runtime_minutes": 110,
    "release_month": 6,
    "genre_count": 2,
    "cast_count": 10,
    "director_count": 1,
    "lead_cast_count": 5,
    "competition_density_snapshot": None,
}
print(predictor.predict_raw(movie).to_string(index=False))
```

`predict_raw` tính các đặc trưng ngân sách và tháng theo P02; không tự suy đoán tháng, cạnh tranh hoặc nhân sự chưa biết. Nó nhận một mapping hoặc `DataFrame`, giữ index và trả bảng kết quả. `predict` vẫn nhận các đặc trưng P02 đã tính sẵn. Cột thiếu được xử lý bởi pipeline đã lưu; `missing_feature_count` cho biết số cột thiếu và `budget_imputed` đánh dấu ngân sách thiếu. Cột lạ, dữ liệu sai miền và dòng thiếu toàn bộ đặc trưng bị từ chối. Dự đoán có nhiều đặc trưng thiếu cần được đọc thận trọng. Để giao diện nhận JSON, có thể dùng `predictor.predict_raw(movie).to_dict(orient="records")[0]`; tên và ID phim cần được phía gọi giữ riêng.

Với một phim, gọi `predictor.predict_one_raw(movie)` để nhận dict có `schema_version`, kết quả, danh sách đặc trưng thiếu và trạng thái hồi cứu; dict chuyển được thành JSON. Xem [đầu vào, đầu ra và cách chuẩn bị gói](../../docs/04_p04/README.md#5-sử-dụng-gói-bàn-giao-p04).

Nếu không truyền đường dẫn, `BoxOfficePredictor()` dùng bundle mặc định ở `artifacts/training/training_plan.joblib`. Để dùng mô hình từ lần `--run-revenue` khác, truyền đường dẫn bundle của lần chạy đó như ví dụ trên.

Kết quả gồm doanh thu danh nghĩa USD (`predicted_revenue_usd`), điểm ROI, loại điểm, ngưỡng và nhãn `roi_high`. Điểm Logistic chưa được chứng minh hiệu chỉnh; điểm từ mô hình hồi quy không phải xác suất. Hai tác vụ dùng hai mô hình riêng. Nếu doanh thu trên thang log dự đoán âm, doanh thu USD được đặt về 0 và `revenue_clipped_at_zero` bật; giá trị log gốc vẫn được trả về. Các đặc trưng P02 chưa được chứng nhận có sẵn trước công chiếu, nên kết quả chỉ dùng trong phạm vi hồi cứu.

Với snapshot đã kiểm tra: 4.036 phim lịch sử ứng viên; train 2.898, validation 646, test 492. Ridge trên validation có MAE **91,04 triệu USD**, trung vị sai lệch tuyệt đối **50,56 triệu USD**, trung vị sai lệch phần trăm **48,03%** và RMSE log **0,9000**. Logistic có F1 **0,5724**. Trước đó, phương án Huber/Logistic cũ đã được đánh giá trên test hồi cứu; các kết quả test đó không phải kết quả test của phương án hiện tại. Validation đã được dùng lặp lại và test đã được xem; xem chi tiết trong tài liệu P04.

## Đánh giá phân loại ROI

Chạy `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --roi-benchmark` để so sánh sáu cấu hình Logistic theo AP trên ba fold train. Ngưỡng được chọn theo F1 trên các dự đoán ngoài mẫu của cùng fold, rồi chỉ báo validation; lệnh không đổi bundle và không đánh giá test. Vì đã thử nhiều phương án và chọn ngưỡng trên cùng fold, kết quả lựa chọn có thể lạc quan.

Phép thử bổ sung chỉ dùng train: `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --regression-robust-study` so sánh Ridge/spline, còn `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.classification_selection --forward-threshold-study` chọn ngưỡng từ fold trước. Cả hai không thay bundle và không phải đánh giá độc lập.

Tạo báo cáo của **bundle hiện tại** bằng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.classification_selection --report`. Kết quả gồm `validation_predictions.csv`, `validation_summary.json` và `validation_roi.png` trong `artifacts/roi_validation/`. Báo cáo chỉ đánh giá validation, kiểm tra hai dấu vân tay nguồn chính và không ghi đè; thêm `--output-dir <thu-muc-moi>` khi chạy lại. Trong CSV, TP là dự đoán đúng ROI cao, TN là đúng ROI không cao, FP là dự đoán nhầm cao và FN là bỏ sót ROI cao.

Trên snapshot hiện tại, bundle đạt precision **0,5119**, recall **0,6491**, F1 **0,5724**, AP **0,5745**, balanced accuracy **0,6093**. Mốc dự đoán tất cả ROI cao có F1 **0,5818**, AP **0,4102** và balanced accuracy **0,5000**; mốc này không nhận diện ROI không cao. Cấu hình Logistic cân bằng lớp đạt AP trung bình fold **0,4229** so với **0,4220** hiện tại; validation F1 **0,5871** và AP **0,5754**. Khác biệt nhỏ và validation đã được xem nhiều lần; cấu hình này mới là khảo sát, chưa thay bundle.

Trên cùng validation, MAPE doanh thu là **81,61%**, còn PR-AUC ROI tính theo hình thang là **0,5726**. MAPE là trung bình, khác trung vị sai lệch phần trăm 48,03%; PR-AUC hình thang cũng khác average precision. Các JSON được tạo lại bằng mã mới có thêm hai chỉ số này; báo cáo cũ không bị ghi đè.

Lần kiểm tra gần nhất: **157 bài kiểm thử P04 đạt**.

## Giới hạn và việc tiếp theo

Các đặc trưng P02 là ứng viên hồi cứu, chưa được chứng nhận có sẵn trước công chiếu. Cần duy trì cảnh báo về định danh, độ thiếu và khác biệt nguồn khi xây dựng mô hình.

Star Power và franchise mới được khảo sát, chưa đưa vào mô hình. Cần đánh giá độc lập khi có dữ liệu phù hợp; xem [báo cáo kết quả P04](../../docs/04_p04/BAO_CAO_P04.md), [JSON kết quả validation](../../docs/04_p04/ket_qua_validation.json) và tài liệu bàn giao.
