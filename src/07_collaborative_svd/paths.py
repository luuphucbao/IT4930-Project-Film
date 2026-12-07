# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/paths.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Cung cấp hàm chuẩn hóa đường dẫn tương đối theo chuẩn POSIX cho các tệp kết quả và nhật ký của P07.
# ==============================================================================

"""Portable path labels for P07-generated artifacts and logs."""
from __future__ import annotations

from pathlib import Path


# Chuyển đường dẫn tệp sang dạng POSIX tương đối so với thư mục gốc dự án (hoặc gắn nhãn external/ nếu nằm ngoài).
def project_relative_path(path: str | Path, project_root: str | Path) -> str:
    """Return a POSIX path relative to the repository, never a machine-specific absolute path.

    Files outside the project are labelled as ``external/<basename>`` in metadata;
    this is a display label, not a substitute for sharing external source files.
    """
    resolved = Path(path).expanduser().resolve()
    root = Path(project_root).expanduser().resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        return f"external/{resolved.name}"
