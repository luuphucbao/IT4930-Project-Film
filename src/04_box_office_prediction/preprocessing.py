"""Tiền xử lý đặc trưng cho mô hình hồi quy P04."""

from sklearn.impute import SimpleImputer


def create_imputer():
    """Tạo bộ điền trung vị và đánh dấu các giá trị thiếu."""
    return SimpleImputer(
        strategy="median",
        add_indicator=True,
    )