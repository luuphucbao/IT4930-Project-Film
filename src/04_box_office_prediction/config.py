# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/config.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Quản lý cấu hình đường dẫn dữ liệu P01/P02/P03, các mốc năm chia tập
#            train/validation/test, fold thời gian và tham số CLI cho toàn bộ phân hệ P04.
# ==============================================================================

"""Cấu hình nguồn dữ liệu và các mốc thời gian của thực nghiệm P04.

Mặc định giữ nguyên thí nghiệm lịch sử. Có thể gọi ``configure`` một lần ở
điểm vào chương trình để chọn snapshot và giai đoạn khác; không tự lấy năm
hiện tại hoặc chuyển dữ liệu test vào train.
"""

from dataclasses import dataclass
from numbers import Integral
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_ROOT = PROJECT_ROOT
P03_PATH = PROJECT_ROOT / "src" / "03_eda_analytics" / "outputs" / "p03_analysis_table.parquet"
P02_RUN = PROJECT_ROOT / "src" / "02_data_quality" / "artifacts" / "p02-release-02"
TRAIN_END_YEAR = 2001
VALIDATION_END_YEAR = 2009
TEST_END_YEAR = 2025
# Mỗi tuple là (năm cuối fit, năm đầu đánh giá, năm cuối đánh giá).
FOLD_PERIODS = ((1990, 1991, 1994), (1994, 1995, 1998), (1998, 1999, 2001))
GOLD_TABLES = (
    "dim_movie", "bridge_movie_genre", "dim_genre",
    "bridge_movie_person", "dim_person", "dim_franchise",
)


# Định vị thư mục run P02 chứa tệp đặc trưng ứng viên, hỗ trợ tìm tự động với cấu hình mặc định và
# báo lỗi nếu đường dẫn tùy chỉnh không tồn tại.
def ensure_p02_run(run_dir: Path | None = None) -> Path:
    """Tìm run mặc định; đường dẫn tùy chỉnh phải tồn tại, không đổi snapshot."""
    target = _path(P02_RUN if run_dir is None else run_dir, "p02_run")
    candidate = Path("features/p04_candidate_features.parquet")
    if (target / candidate).is_file():
        return target
    default = PROJECT_ROOT / "src/02_data_quality/artifacts/p02-release-02"
    if run_dir is not None or target != default.resolve():
        raise FileNotFoundError(f"Khong tim thay du lieu P02 da chi dinh: {target / candidate}")

    # Tìm duy nhất một thư mục run P02 hợp lệ trong thư mục chỉ định và báo lỗi nếu phát hiện nhiều
    # hơn một run.
    def find_run(directory):
        if (directory / candidate).is_file():
            return directory.resolve()
        matches = sorted(path.parent.parent for path in directory.glob("*/features/p04_candidate_features.parquet"))
        if len(matches) > 1:
            raise ValueError(f"Co nhieu run P02 trong {directory}; hay chi dinh --p02-run.")
        return matches[0].resolve() if matches else None

    for directory in (default, PROJECT_ROOT / "src/02_data_quality/artifacts/team-release-02"):
        found = find_run(directory)
        if found is not None:
            return found
    cache = PROJECT_ROOT / "src/04_box_office_prediction/artifacts/cache/p02-release-02"
    found = find_run(cache)
    if found is not None:
        return found
    zip_path = PROJECT_ROOT / "deliveries" / "p02" / "p02-release-02" / "p02-release-02-team.zip"
    if zip_path.is_file():
        import zipfile
        with zipfile.ZipFile(zip_path) as archive:
            for member in archive.infolist():
                if not (cache / member.filename).resolve().is_relative_to(cache.resolve()):
                    raise ValueError(f"Duong dan ngoai cache trong goi P02: {member.filename}")
            archive.extractall(cache)
        found = find_run(cache)
        if found is not None:
            return found
        raise ValueError(f"Goi P02 khong chua features/p04_candidate_features.parquet: {zip_path}")
    raise FileNotFoundError(f"Khong tim thay P02: {target}; can goi {zip_path} hoac --p02-run.")


# Kiểm tra tồn tại của bảng phân tích P03 và tự động chuyển sang đường dẫn deliveries dự phòng khi
# dùng cấu hình mặc định.
def ensure_p03_path(p03_path: Path | None = None) -> Path:
    """Đảm bảo đường dẫn bảng phân tích P03 tồn tại, fallback tự động nếu cần."""
    target = _path(P03_PATH if p03_path is None else p03_path, "p03_path")
    if target.is_file():
        return target
    default = PROJECT_ROOT / "src/03_eda_analytics/outputs/p03_analysis_table.parquet"
    if p03_path is not None or target != default.resolve():
        raise FileNotFoundError(f"Khong tim thay du lieu P03 da chi dinh: {target}")
    alt_p03 = PROJECT_ROOT / "deliveries" / "p03" / "p03-release-01" / "data" / "p03_analysis_table.parquet"
    if alt_p03.is_file():
        return alt_p03
    raise FileNotFoundError(f"Khong tim thay bang P03: {target}; can --p03-path.")


# Cập nhật đồng bộ đường dẫn P02_RUN và P03_PATH đã định vị vào cấu hình toàn cục và trả về ảnh chụp
# RuntimeConfig.
def resolve_inputs():
    """Dùng cùng đường dẫn đã tìm cho đọc dữ liệu, consumer và fingerprint."""
    global P02_RUN, P03_PATH
    p02 = ensure_p02_run()
    p03 = ensure_p03_path()
    P02_RUN, P03_PATH = p02, p03
    return current_config()


# Tìm tệp danh sách phim nghi vấn định danh (er_suspects.csv) của P03 trong cùng snapshot đầu vào.
def ensure_p03_suspects(input_root=None, *, require_exists=True):
    """Tìm danh sách cách ly P03 trong cùng snapshot, không bỏ qua khi thiếu."""
    root = _path(INPUT_ROOT if input_root is None else input_root, "input_root")
    paths = (
        root / "src/03_eda_analytics/extra/outputs/er_suspects.csv",
        root / "deliveries/p03/p03-release-01/data/er_suspects.csv",
    )
    for path in paths:
        if path.is_file():
            return path
    if not require_exists:
        return paths[0]
    raise FileNotFoundError(f"Khong tim thay er_suspects.csv trong snapshot {root}.")


# Trả về ánh xạ tên bảng sang đường dẫn Parquet của các bảng Gold P01 và kiểm tra sự tồn tại của
# từng tệp.
def gold_table_paths(input_root=None, *, tables=None):
    """Định vị các bảng Gold P01 để đọc trực tiếp Parquet ở bước đặc trưng."""
    root = _path(INPUT_ROOT if input_root is None else input_root, "input_root")
    names = GOLD_TABLES if tables is None else tuple(tables)
    if not names or len(set(names)) != len(names) or set(names) - set(GOLD_TABLES):
        raise ValueError(f"Bang Gold phai thuoc {GOLD_TABLES} va khong trung lap.")
    paths = {name: root / "data/03_gold" / f"{name}.parquet" for name in names}
    missing = [str(path) for path in paths.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Thieu bang Gold P01: " + ", ".join(missing))
    return paths


@dataclass(frozen=True)
class RuntimeConfig:
    input_root: Path
    p03_path: Path
    p02_run: Path
    train_end_year: int
    validation_end_year: int
    test_end_year: int
    fold_periods: tuple[tuple[int, int, int], ...]


# Trả về bản sao bất biến RuntimeConfig chứa toàn bộ cấu hình đường dẫn và mốc thời gian đang hoạt
# động.
def current_config() -> RuntimeConfig:
    """Lấy ảnh chụp cấu hình đang dùng, không sửa trạng thái."""
    return RuntimeConfig(INPUT_ROOT, P03_PATH, P02_RUN, TRAIN_END_YEAR, VALIDATION_END_YEAR,
                         TEST_END_YEAR, FOLD_PERIODS)


# Xác thực chuỗi/Path không rỗng và chuẩn hóa thành đường dẫn tuyệt đối tính từ PROJECT_ROOT.
def _path(value, name):
    if not isinstance(value, (str, Path)) or not str(value).strip():
        raise ValueError(f"{name} phai la duong dan khong rong.")
    path = Path(value).expanduser()
    return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()


# Xác thực giá trị năm là số nguyên dương trong đoạn [1, 9999] và không phải kiểu bool.
def _year(value, name):
    if isinstance(value, bool) or not isinstance(value, Integral) or not 0 < value <= 9999:
        raise ValueError(f"{name} phai la nam nguyen tu 1 den 9999.")
    return int(value)


# Kiểm tra danh sách ít nhất hai fold thời gian dạng (fit_end, check_start, check_end) tăng dần và
# nằm gọn trong train_end_year.
def _periods(value, train_end_year):
    try:
        periods = tuple(tuple(period) for period in value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Moi fold can 3 moc nam: fit_end, check_start, check_end.") from exc
    if len(periods) < 2:
        raise ValueError("Can it nhat hai fold theo thoi gian.")
    checked = []
    for period in periods:
        if len(period) != 3:
            raise ValueError("Moi fold can 3 moc nam: fit_end, check_start, check_end.")
        end, start, stop = (_year(year, "Nam trong fold") for year in period)
        if end != start - 1 or not start <= stop <= train_end_year:
            raise ValueError("Fold can fit den ngay truoc check va check nam trong train.")
        if checked and start <= checked[-1][2]:
            raise ValueError("Cac fold phai theo thu tu, khong chong lan.")
        checked.append((end, start, stop))
    return tuple(checked)


# Xác thực tính nhất quán của đường dẫn, mốc năm, fold thời gian rồi cập nhật trạng thái cấu hình
# toàn cục.
def configure(*, input_root=None, p03_path=None, p02_run=None, train_end_year=None,
              validation_end_year=None, test_end_year=None, fold_periods=None):
    """Xác thực rồi cập nhật cấu hình trong tiến trình hiện tại.

    Đường dẫn tương đối tính từ gốc repository. ``input_root`` là gốc các
    nguồn phụ, không tự thay đường dẫn P02/P03. Thay mốc train cần khai báo
    các fold mới để không vô tình tiếp tục đánh giá trên các năm cũ. Việc
    kiểm tra tệp, hợp đồng P02/P03 và số mẫu được thực hiện khi đọc dữ liệu.
    Không có thay đổi nào được áp dụng nếu cấu hình không hợp lệ.
    """
    global INPUT_ROOT, P03_PATH, P02_RUN, TRAIN_END_YEAR, VALIDATION_END_YEAR, TEST_END_YEAR, FOLD_PERIODS

    current = current_config()
    train = _year(current.train_end_year if train_end_year is None else train_end_year, "train_end_year")
    validation = _year(current.validation_end_year if validation_end_year is None else validation_end_year,
                       "validation_end_year")
    test = _year(current.test_end_year if test_end_year is None else test_end_year, "test_end_year")
    if not train < validation < test:
        raise ValueError("Can train_end_year < validation_end_year < test_end_year.")
    if train != current.train_end_year and fold_periods is None:
        raise ValueError("Thay train_end_year can cung cap fold_periods moi.")
    periods = _periods(current.fold_periods if fold_periods is None else fold_periods, train)
    result = RuntimeConfig(
        _path(current.input_root if input_root is None else input_root, "input_root"),
        _path(current.p03_path if p03_path is None else p03_path, "p03_path"),
        _path(current.p02_run if p02_run is None else p02_run, "p02_run"),
        train, validation, test, periods,
    )
    INPUT_ROOT, P03_PATH, P02_RUN = result.input_root, result.p03_path, result.p02_run
    TRAIN_END_YEAR, VALIDATION_END_YEAR, TEST_END_YEAR = train, validation, test
    FOLD_PERIODS = periods
    return result


# Bổ sung các cờ CLI chọn snapshot đầu vào, mốc năm và fold thời gian vào ArgumentParser.
def add_runtime_arguments(parser):
    """Khai báo lựa chọn snapshot và thời gian cho các CLI tạo báo cáo."""
    import argparse

    # Phân tích chuỗi định dạng FIT_END:CHECK_START:CHECK_END thành bộ ba số nguyên.
    def parse_fold(value):
        try:
            fields = value.split(":")
            if len(fields) != 3:
                raise ValueError
            return tuple(int(field) for field in fields)
        except ValueError as exc:
            raise argparse.ArgumentTypeError("Fold can dang FIT_END:CHECK_START:CHECK_END.") from exc

    parser.add_argument("--input-root", help="Thu muc goc nguon P01/P03 dong bo.")
    parser.add_argument("--p03-path", help="Duong dan parquet bang phan tich P03.")
    parser.add_argument("--p02-run", help="Thu muc ban ban giao P02 hop le.")
    parser.add_argument("--train-end-year", type=int)
    parser.add_argument("--validation-end-year", type=int)
    parser.add_argument("--test-end-year", type=int)
    parser.add_argument("--fold", type=parse_fold, action="append", dest="fold_periods",
                        help="Fold FIT_END:CHECK_START:CHECK_END; lap lai it nhat hai lan khi doi train.")


# Kiểm tra tính đồng bộ giữa các nguồn đầu vào từ tham số CLI và áp dụng vào cấu hình P04.
def configure_from_args(parser, args):
    """Xác thực các nguồn đồng bộ và áp dụng cấu hình CLI."""
    sources = (args.input_root, args.p03_path, args.p02_run)
    if any(sources) and not all(sources):
        parser.error("Can cung cap dong thoi --input-root, --p03-path va --p02-run de chon snapshot dong bo.")
    try:
        return configure(input_root=args.input_root, p03_path=args.p03_path, p02_run=args.p02_run,
                         train_end_year=args.train_end_year, validation_end_year=args.validation_end_year,
                         test_end_year=args.test_end_year, fold_periods=args.fold_periods)
    except ValueError as exc:
        parser.error(str(exc))
