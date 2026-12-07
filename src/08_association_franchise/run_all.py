# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/run_all.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Điều phối toàn bộ quy trình P08 từ dựng giỏ giao dịch, khai phá FP-Growth, phân tích franchise, phim hoạt hình đến vẽ hình và công bố outputs.
# ==============================================================================
"""Chạy toàn bộ P08: khai phá, franchise, phim hoạt hình, hình vẽ, rồi xuất bản công bố.

Chạy từ thư mục gốc repo:
    python -m src.08_association_franchise.run_all            # support 0.05, mất khoảng 6-7 phút
    python -m src.08_association_franchise.run_all --quick    # support 0.10, kiểm tra nhanh (khoảng 2 phút)

Mỗi lần chạy ghi một thư mục mới src/08_association_franchise/artifacts/<run_id>/ (không commit).
Bản chính thức (không --quick) còn được chép sang src/08_association_franchise/outputs/ theo tên tệp chung
của nhóm. Bản --quick không ghi đè outputs/, trừ khi thêm --publish.
"""
import argparse
import time

import numpy as np

from . import animated_trends as animated
from . import franchise_dynamics as franchise
from . import miner as mining
from .config import (CPI_BASE_YEAR, FACT_MOVIE_RATINGS_PATH, MAX_LEN, MAX_RELEASE_YEAR, MIN_CONFIDENCE, MIN_LIFT, MIN_SUPPORT,
                    QUICK_MIN_SUPPORT, SEED)
from .export import create_run_dir, make_run_id, publish_outputs, write_duckdb, write_manifest, write_tables
from .fptree import FPTree
from .data_loader import basket_to_transactions, build_basket
from .visualizations import render_all

TREE_EXPORT_DEPTH = 4    # P10 chỉ vẽ 3-4 tầng đầu, nên không ghi hàng triệu node của cả cây

RULE_COLUMNS = ["rule_id", "antecedent_keys", "consequent_keys", "antecedent_support", "consequent_support",
                "support", "confidence", "lift", "leverage", "conviction", "rule_len", "same_franchise"]

RECSYS_COLUMNS = ["rule_id", "antecedent_key", "consequent_key", "rank_within_x", "support", "confidence",
                  "lift", "leverage", "conviction", "same_franchise"]


# Chuẩn hóa tên cột hỗ trợ và loại bỏ cột frozenset không tương thích Parquet trước khi ghi bảng luật.
def tidy_rules(rules, columns=RULE_COLUMNS):
    """Bỏ cột frozenset (Parquet không lưu được), đổi tên cột có dấu cách, giữ các cột cần dùng."""
    out = rules.rename(columns={"antecedent support": "antecedent_support",
                                "consequent support": "consequent_support"})
    return out[[c for c in columns if c in out.columns]]


# Tính thống kê mô tả của ma trận giỏ giao dịch (số giao dịch, số phim, số cặp và độ dài trung bình/trung vị).
def basket_stats(basket):
    """Số liệu về tập giao dịch (đi thẳng vào manifest)."""
    csr = basket.sparse.to_coo().tocsr()
    lengths = np.diff(csr.indptr)
    return {"n_transactions": int(basket.shape[0]), "n_items": int(basket.shape[1]),
            "n_user_item_pairs": int(csr.nnz), "mean_transaction_length": round(float(lengths.mean()), 2),
            "median_transaction_length": float(np.median(lengths))}


# Điểm vào chính điều phối đầy đủ 6 bước của phân hệ P08 theo cờ dòng lệnh (--quick, --publish, --no-figures).
def main():
    parser = argparse.ArgumentParser(description="Chạy toàn bộ P08")
    parser.add_argument("--quick", action="store_true", help=f"dùng min_support={QUICK_MIN_SUPPORT}")
    parser.add_argument("--publish", action="store_true", help="chép kết quả sang outputs/ cả khi chạy --quick")
    parser.add_argument("--no-figures", action="store_true", help="bỏ qua bước vẽ hình")
    args = parser.parse_args()
    min_support = QUICK_MIN_SUPPORT if args.quick else MIN_SUPPORT

    run_id = make_run_id()
    print(f"Run: {run_id}  (min_support={min_support})", flush=True)

    timings = {}

    # Bọc lời gọi hàm để đo thời gian thực thi từng bước và lưu vào từ điển timings.
    def step(name, func, *args, **kwargs):
        t0 = time.perf_counter()
        result = func(*args, **kwargs)
        timings[name] = time.perf_counter() - t0
        print(f"  [{timings[name]:7.1f}s] {name}", flush=True)
        return result

    # --- Bước 1: giao dịch ---
    basket, _ = step("1. dựng basket", build_basket, FACT_MOVIE_RATINGS_PATH)
    summary = {"basket": basket_stats(basket)}

    # --- Bước 2: FP-Growth, luật, FP-Tree ---
    itemsets, _ = step("2. FP-Growth", mining.mine_itemsets, basket, min_support)
    rules = step("2. sinh luật", mining.build_rules, basket, itemsets)
    rules = mining.add_same_franchise(rules)
    mining.check_rules(rules)
    recsys = step("2. rules_for_recsys", mining.rules_for_recsys, rules)

    itemsets["itemset_keys"] = itemsets["itemsets"].apply(lambda s: mining.to_movie_keys(basket, s))
    itemsets_out = itemsets[["itemset_keys", "length", "support"]]

    transactions = step("2. chuyển basket -> giao dịch", basket_to_transactions, basket)
    tree = step("2. dựng FP-Tree", FPTree, transactions, min_support)
    summary["fp_tree"] = tree.stats()
    summary["rules"] = {"n_rules": len(rules), "n_rules_lift_gt_2": int((rules["lift"] > 2.0).sum()),
                        "n_rules_for_recsys": len(recsys), "n_frequent_itemsets": len(itemsets)}

    # --- Bước 3: franchise ---
    trusted, n_excluded = franchise.load_trusted()
    movies = step("3. bảng phim franchise", franchise.build_movie_table, trusted)
    franchise_metrics = step("3. franchise_metrics", franchise.build_franchise_metrics, movies, trusted, rules)
    decay = franchise.movie_decay_table(movies)
    summary["franchise"] = {
        "n_trusted_movies": len(trusted), "n_er_suspects_excluded": n_excluded,
        "cpi_base_year": CPI_BASE_YEAR,
        "insight_2_slope_log_real": franchise.decay_insight(decay, "sequel_decay_slope_log_real"),
        "insight_2_slope_log": franchise.decay_insight(decay, "sequel_decay_slope_log"),
        "insight_2_pct": franchise.decay_insight(decay, "sequel_decay_pct"),
    }

    # --- Bước 4: phim hoạt hình ---
    trends = step("4. animated_trends", animated.load_animated)
    trends = animated.add_decade(trends)
    summary["animated"] = {"n_films": len(trends), "n_with_month": int(trends["release_month"].notna().sum()),
                           "season_share": animated.season_share(trends)}

    # --- Bước 5: ghi kết quả ---
    tables = {
        "frequent_itemsets": itemsets_out,
        "association_rules": tidy_rules(rules),
        "rules_for_recsys": tidy_rules(recsys, RECSYS_COLUMNS),
        "franchise_metrics": franchise_metrics,
        "franchise_movie_metrics": movies,
        "animated_trends": trends,
        "fp_tree/header_table": tree.header,
        "fp_tree/fp_tree_nodes": tree.nodes_table(max_depth=TREE_EXPORT_DEPTH),
    }
    params = {"min_support": min_support, "max_len": MAX_LEN, "min_confidence": MIN_CONFIDENCE,
              "min_lift": MIN_LIFT, "seed": SEED, "max_release_year": MAX_RELEASE_YEAR,
              "fp_tree_export_depth": TREE_EXPORT_DEPTH}

    run_dir = create_run_dir(run_id)
    paths = step("5. ghi Parquet", write_tables, run_dir, tables)
    db_path = step("5. ghi DuckDB", write_duckdb, run_dir, paths)
    manifest = step("5. ghi manifest", write_manifest, run_dir, run_id, params, summary, timings, paths, db_path)

    # --- Bước 6: hình vẽ và bản công bố ---
    if not args.no_figures:
        step("6. đồ thị mạng và biểu đồ", render_all, run_dir)
    if args.publish or not args.quick:
        step("6. xuất outputs/", publish_outputs, run_dir)
    else:
        print("  (bản --quick: không ghi đè outputs/)")

    print(f"\nXong. Kết quả: {run_dir}")
    print(f"  {len(rules):,} luật (Lift > {MIN_LIFT}), {summary['rules']['n_rules_lift_gt_2']:,} luật Lift > 2.0, "
          f"{summary['fp_tree']['n_nodes']:,} node FP-Tree")
    print(f"  Manifest: {manifest}")
    return run_id


if __name__ == "__main__":
    main()
