# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/export.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Ghi kết quả từng lần chạy P08 ra Parquet, DuckDB, manifest.json kèm SHA-256 và xuất bản các bảng công bố sang thư mục outputs/.
# ==============================================================================
"""Bước 5: ghi kết quả của một lần chạy ra thư mục artifacts/<run_id>/.

Cấu trúc thư mục run:
    <run_id>/
        frequent_itemsets.parquet, association_rules.parquet, rules_for_recsys.parquet,
        franchise_metrics.parquet, franchise_movie_metrics.parquet, animated_trends.parquet,
        fp_tree/header_table.parquet, fp_tree/fp_tree_nodes.parquet,
        p08_outputs.duckdb  (các bảng trên dưới dạng bảng thật, P09/P10 mở read_only=True)
        manifest.json       (tham số, số dòng, thời gian chạy, SHA-256 từng file)

Sau đó publish_outputs() chép kết quả của một run sang src/08_association_franchise/outputs/ theo tên tệp
chung của nhóm (p08_*.parquet, p08_key_findings.json, franchise_cowatch_network.html, figures/). Thư mục
outputs/ được commit để P09/P10 dùng ngay sau khi clone. Xuất lại từ một run có sẵn:
    python -m src.08_association_franchise.export --run p08-20261114T144948Z
"""
import argparse
import hashlib
import json
import platform
import shutil
from datetime import datetime, timezone

import duckdb
import mlxtend
import pandas as pd

from .association_metrics import add_rule_metrics
from .config import ARTIFACTS_DIR, BENCHMARK_OUT_DIR, OUTPUT_DIR, P02_RUN_ID
from .data_loader import movie_titles

DUCKDB_NAME = "p08_outputs.duckdb"


# Sinh mã định danh lần chạy theo chuẩn p08-YYYYMMDDTHHMMSSZ tính theo giờ UTC.
def make_run_id():
    """Tạo run_id dạng  p08-YYYYMMDDTHHMMSSZ  theo giờ UTC, ví dụ  p08-20261107T093015Z."""
    return "p08-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


# Tính chuỗi băm SHA-256 (64 ký tự hex) của tệp theo từng khối 1MB để kiểm tra toàn vẹn dữ liệu.
def sha256_of(path):
    """Mã SHA-256 (chuỗi 64 ký tự hex) của một file, dùng để kiểm tra file không bị sửa sau khi ghi."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


# Tạo thư mục lưu trữ cho run mới cùng thư mục con fp_tree; báo lỗi nếu run_id đã tồn tại để tránh ghi đè.
def create_run_dir(run_id):
    """Tạo thư mục run mới. Nếu đã tồn tại thì dừng, không ghi đè kết quả cũ."""
    run_dir = ARTIFACTS_DIR / run_id
    if run_dir.exists():
        raise FileExistsError(f"{run_dir} đã tồn tại; không ghi đè run cũ")
    (run_dir / "fp_tree").mkdir(parents=True)
    return run_dir


# Ghi từng DataFrame trong từ điển tables thành tệp Parquet tương ứng trong thư mục run và trả về ánh xạ đường dẫn.
def write_tables(run_dir, tables):
    """Ghi mỗi DataFrame trong `tables` ra Parquet. Khóa là đường dẫn tương đối không có đuôi,
    ví dụ "frequent_itemsets" hoặc "fp_tree/header_table". Trả về {khóa: Path}.
    """
    paths = {}
    for name, df in tables.items():
        path = run_dir / f"{name}.parquet"
        df.to_parquet(path, index=False)
        paths[name] = path
    return paths


# Nạp toàn bộ các tệp Parquet của run vào cơ sở dữ liệu DuckDB p08_outputs.duckdb dưới dạng bảng vật lý.
def write_duckdb(run_dir, paths):
    """Gom các Parquet thành bảng thật trong p08_outputs.duckdb (không phụ thuộc đường dẫn file)."""
    db_path = run_dir / DUCKDB_NAME
    con = duckdb.connect(str(db_path))
    for name, path in paths.items():
        table = name.split("/")[-1]
        con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_parquet(?)", [str(path)])
    con.close()
    return db_path


# Tổng hợp tham số, tóm tắt kết quả, thời gian chạy, số dòng và mã SHA-256 từng tệp rồi ghi ra manifest.json.
def write_manifest(run_dir, run_id, params, summary, timings, paths, db_path):
    """Ghi manifest.json: tham số, số liệu tóm tắt, số dòng và SHA-256 của từng file, thời gian từng bước."""
    files = {}
    for name, path in paths.items():
        rows = duckdb.connect().execute("SELECT count(*) FROM read_parquet(?)", [str(path)]).fetchone()[0]
        files[str(path.relative_to(run_dir)).replace("\\", "/")] = {"rows": rows, "sha256": sha256_of(path)}
    files[db_path.name] = {"sha256": sha256_of(db_path)}

    manifest = {
        "run_id": run_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "p02_delivery_run_id": P02_RUN_ID,
        "parameters": params,
        "summary": summary,
        "timings_seconds": {k: round(v, 2) for k, v in timings.items()},
        "environment": {"python": platform.python_version(), "mlxtend": mlxtend.__version__,
                        "machine": platform.platform()},
        "files": files,
    }
    path = run_dir / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Bản công bố trong outputs/ (tên tệp theo cấu trúc chung của nhóm)
# ---------------------------------------------------------------------------

RECSYS_EVAL_PATH = ARTIFACTS_DIR / "recsys_eval" / "recsys_eval.json"
NETWORK_HTML_OUT = "franchise_cowatch_network.html"

# tên bảng trong thư mục run -> tên tệp trong outputs/
PUBLISHED_TABLES = {
    "frequent_itemsets": "p08_frequent_itemsets",
    "franchise_metrics": "p08_franchise_metrics",
    "franchise_movie_metrics": "p08_sequel_trajectories",
    "animated_trends": "p08_animated_benchmarks",
}


# Đọc và giải mã tệp JSON UTF-8 nếu tồn tại, ngược lại trả về None.
def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


# Biến đổi dữ liệu benchmark_grid thành danh sách bản ghi theo mức support gồm thời gian trung vị và tỷ số tăng tốc.
def benchmark_records(grid):
    """Mỗi mức support một dòng: thời gian trung vị của 4 cấu hình và tỉ số Apriori / FP-Growth ĐO ĐƯỢC.

    Tỉ số lớn hơn 1 nghĩa là FP-Growth nhanh hơn. Không nhân hệ số nào vào số đo.
    """
    df = pd.DataFrame(grid["results"])
    records = []
    for support, group in df.groupby("min_support", sort=False):
        seconds = group.set_index("cấu hình")["trung vị (giây)"]
        counts = group["số tập phổ biến"].dropna()
        records.append({
            "min_support": float(support),
            "itemsets_count": int(counts.iloc[0]),
            "all_configs_same_itemsets_count": bool(counts.nunique() == 1),
            "fpgrowth_sparse_seconds": float(seconds["FP-Growth / thưa"]),
            "apriori_sparse_seconds": float(seconds["Apriori / thưa"]),
            "fpgrowth_dense_seconds": float(seconds["FP-Growth / đặc"]),
            "apriori_dense_seconds": float(seconds["Apriori / đặc"]),
            "speedup_ratio_sparse": round(float(seconds["Apriori / thưa"] / seconds["FP-Growth / thưa"]), 3),
            "speedup_ratio_dense": round(float(seconds["Apriori / đặc"] / seconds["FP-Growth / đặc"]), 3),
        })
    return records


# Tổng hợp toàn bộ số liệu phát hiện chính của P08 từ manifest, bảng luật, benchmark và đánh giá RecSys vào một từ điển.
def build_key_findings(run_dir, rules):
    """Gom số liệu chính của P08 vào một dict, lấy từ manifest của run, benchmark_grid.json và recsys_eval.json.

    `rules` là bảng luật đã có zhang_metric và rule_category. Mục nào chưa có tệp nguồn thì để None.
    """
    manifest = read_json(run_dir / "manifest.json")
    summary = manifest["summary"]
    grid = read_json(BENCHMARK_OUT_DIR / "benchmark_grid.json")
    recsys = read_json(RECSYS_EVAL_PATH)
    category = rules["rule_category"].value_counts()

    benchmark = None
    if grid is not None:
        benchmark = {
            "note": "speedup_ratio = thời gian Apriori / thời gian FP-Growth, trung vị các lần đo; "
                    "lớn hơn 1 là FP-Growth nhanh hơn. Số đo thật, không nhân hệ số.",
            "n_transactions": grid["n_transactions"], "n_items": grid["n_items"], "max_len": grid["max_len"],
            "repeats": grid["repeats"], "repeats_note": grid.get("repeats_note"),
            "environment": {k: grid[k] for k in ("mlxtend", "python", "machine")},
            "benchmark_records": benchmark_records(grid),
        }

    return {
        "metadata": {
            "module": "P08 - Co-Watching Mining, Animated Trends & Franchise Dynamics",
            "run_id": manifest["run_id"],
            "run_created_at_utc": manifest["created_at_utc"],
            "p02_delivery_run_id": manifest["p02_delivery_run_id"],
            "parameters": manifest["parameters"],
            "timings_seconds": manifest["timings_seconds"],
            "environment": manifest["environment"],
        },
        "association_mining": {
            "num_user_baskets": summary["basket"]["n_transactions"],
            "num_items": summary["basket"]["n_items"],
            "num_user_item_pairs": summary["basket"]["n_user_item_pairs"],
            "num_frequent_itemsets": summary["rules"]["n_frequent_itemsets"],
            "num_association_rules": summary["rules"]["n_rules"],
            "num_rules_lift_gt_2": summary["rules"]["n_rules_lift_gt_2"],
            "num_rules_for_recsys": summary["rules"]["n_rules_for_recsys"],
            "min_lift_threshold": manifest["parameters"]["min_lift"],
            "max_lift_discovered": round(float(rules["lift"].max()), 4),
            "mean_lift": round(float(rules["lift"].mean()), 4),
            "mean_zhang_metric": round(float(rules["zhang_metric"].mean()), 4),
            "intra_franchise_rules_count": int(category.get("intra_franchise", 0)),
            "cross_franchise_rules_count": int(category.get("cross_franchise", 0)),
            "fp_tree": summary["fp_tree"],
        },
        "algorithm_benchmark": benchmark,
        "franchise_dynamics": {
            "num_franchises": 20,
            "num_trusted_movie_franchise_pairs": summary["franchise"]["n_trusted_movies"],
            "cpi_base_year": summary["franchise"]["cpi_base_year"],
            "sequel_decay_slope_log_real": summary["franchise"]["insight_2_slope_log_real"],
            "sequel_decay_slope_log_nominal": summary["franchise"]["insight_2_slope_log"],
            "sequel_decay_pct": summary["franchise"]["insight_2_pct"],
        },
        "animated_trends": summary["animated"],
        "recsys_evaluation": recsys,
    }


# Tra cứu dim_movie và gắn thêm cột tiêu đề phim tương ứng bên cạnh các cột khóa movie_key trong bảng luật.
def with_titles(rules, key_columns):
    """Thêm cột tên phim cạnh mỗi cột khóa: cột list khóa -> list tên, cột một khóa -> một tên."""
    is_list = {col: col.endswith("_keys") for col in key_columns}
    keys = set()
    for col in key_columns:
        for value in rules[col]:
            keys.update(value if is_list[col] else [value])
    name = movie_titles(keys)
    for col in key_columns:
        if is_list[col]:
            rules[col.replace("_keys", "_titles")] = [[name[int(k)] for k in value] for value in rules[col]]
        else:
            rules[col.replace("_key", "_title")] = [name[int(value)] for value in rules[col]]
    return rules


# Công bố toàn bộ bảng Parquet/CSV chuẩn hóa, p08_key_findings.json, đồ thị HTML và biểu đồ PNG từ run_dir sang outputs/.
def publish_outputs(run_dir, output_dir=OUTPUT_DIR):
    """Chép kết quả của `run_dir` sang outputs/ theo tên tệp chung của nhóm. Ghi đè bản cũ.

    Bảng luật được thêm zhang_metric, rule_category và tên phim; các bảng khác chép nguyên.
    Trả về danh sách tệp đã ghi.
    """
    figures_out = output_dir / "figures"
    figures_out.mkdir(parents=True, exist_ok=True)
    written = []

    rules = add_rule_metrics(pd.read_parquet(run_dir / "association_rules.parquet"))
    rules = with_titles(rules, ["antecedent_keys", "consequent_keys"])
    rules.to_parquet(output_dir / "p08_association_rules.parquet", index=False)
    as_text = rules.copy()            # CSV không lưu được list: khóa nối bằng dấu phẩy, tên nối bằng " & "
    for col in ("antecedent_keys", "consequent_keys"):
        as_text[col] = as_text[col].apply(lambda ks: ",".join(str(int(k)) for k in ks))
    for col in ("antecedent_titles", "consequent_titles"):
        as_text[col] = as_text[col].apply(" & ".join)
    as_text.to_csv(output_dir / "p08_association_rules.csv", index=False, encoding="utf-8", float_format="%.6g")
    written += [output_dir / "p08_association_rules.parquet", output_dir / "p08_association_rules.csv"]

    # Luật 1 phim => 1 phim: lấy zhang_metric, rule_category từ bảng luật đầy đủ theo rule_id
    recsys = pd.read_parquet(run_dir / "rules_for_recsys.parquet")
    recsys = recsys.merge(rules[["rule_id", "zhang_metric", "rule_category"]], on="rule_id", how="left")
    recsys = with_titles(recsys, ["antecedent_key", "consequent_key"])
    recsys.to_parquet(output_dir / "p08_rules_for_recsys.parquet", index=False)
    written.append(output_dir / "p08_rules_for_recsys.parquet")

    for source, target in PUBLISHED_TABLES.items():
        shutil.copy2(run_dir / f"{source}.parquet", output_dir / f"{target}.parquet")
        written.append(output_dir / f"{target}.parquet")

    findings = build_key_findings(run_dir, rules)
    path = output_dir / "p08_key_findings.json"
    path.write_text(json.dumps(findings, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    written.append(path)

    html = run_dir / "figures" / "franchise_network.html"
    if html.exists():
        shutil.copy2(html, output_dir / NETWORK_HTML_OUT)
        written.append(output_dir / NETWORK_HTML_OUT)
    for png in sorted((run_dir / "figures").glob("0*.png")):
        shutil.copy2(png, figures_out / png.name)
        written.append(figures_out / png.name)
    return written


# Điểm vào dòng lệnh cho phép công bố lại kết quả sang outputs/ từ một run_id có sẵn trong artifacts/.
def main():
    parser = argparse.ArgumentParser(description="Xuất kết quả của một run P08 sang outputs/")
    parser.add_argument("--run", required=True, help="run_id trong artifacts/, ví dụ p08-20261114T144948Z")
    args = parser.parse_args()
    run_dir = ARTIFACTS_DIR / args.run
    if not (run_dir / "manifest.json").exists():
        raise SystemExit(f"Không thấy {run_dir / 'manifest.json'}")
    for path in publish_outputs(run_dir):
        print("  Đã ghi", path.relative_to(OUTPUT_DIR.parent))


if __name__ == "__main__":
    main()
