# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/shared/artifacts.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Cung cấp hàm ghi tệp JSON chuẩn UTF-8, thống kê kiểm kê SHA-256 artifact và đồng bộ manifest tổng của các nghiên cứu.
# ==============================================================================
"""UTF-8 JSON, SHA-256 inventory and aggregate study manifest updates."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path


# Ghi đối tượng Python ra tệp JSON mã hóa UTF-8 và cấm giá trị NaN/Infinity để đảm bảo hợp lệ.
def write_json(path: Path, value) -> None:
    """Ghi UTF-8 và từ chối NaN/Infinity để JSON luôn hợp lệ."""
    Path(path).write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )


# Lập danh mục toàn bộ tệp artifact (trừ manifest.json) kèm kích thước byte và mã băm SHA-256.
def artifact_inventory(output_dir: Path) -> dict:
    """Manifest không tự hash chính nó; các artifact còn lại có size và SHA-256."""
    return {
        path.relative_to(output_dir).as_posix(): {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in output_dir.rglob("*")
        if path.is_file() and path.name != "manifest.json"
    }


# Cập nhật mã băm SHA-256 và trạng thái của nghiên cứu con trong tệp studies_manifest.json sau khi dựng lại biểu đồ.
def refresh_studies_manifest(output_dir: Path) -> None:
    """Keep the runner's child-manifest hash valid after figure building."""
    output_dir = Path(output_dir)
    path = output_dir.parent / "studies_manifest.json"
    if not path.is_file():
        return
    summary = json.loads(path.read_text(encoding="utf-8"))
    child_path = output_dir / "manifest.json"
    relative = f"{output_dir.name}/manifest.json"
    child = json.loads(child_path.read_text(encoding="utf-8"))
    for entry in summary.get("studies", {}).values():
        if entry.get("manifest") == relative:
            entry["manifest_sha256"] = hashlib.sha256(child_path.read_bytes()).hexdigest()
            entry["status"] = child["status"]
            summary["child_manifest_refreshed_at_utc"] = datetime.now(timezone.utc).isoformat()
            write_json(path, summary)
            break


