# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/miner.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Khai phá tập phổ biến và luật kết hợp bằng FP-Growth trên ma trận thưa, gán nhãn cùng franchise và đo tốc độ đối chiếu với Apriori.
# ==============================================================================
import argparse
import json
import platform
import statistics
import time

import mlxtend
import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules, fpgrowth

from .config import (BENCHMARK_OUT_DIR, BENCHMARK_REPEATS, FACT_MOVIE_RATINGS_PATH, MAX_LEN, MIN_CONFIDENCE, MIN_LIFT,
                    MIN_SUPPORT, QUICK_MIN_SUPPORT, TRUSTED_MAPPING_PATH)
from .franchise_dynamics import common_franchises, franchise_sets
from .data_loader import build_basket


# [P08-FPGROWTH-MINER] Khai phá luật kết hợp FP-Growth trên ma trận thưa, lọc Confidence/Lift & benchmark tốc độ với Apriori
def mine_itemsets(basket, min_support, max_len=MAX_LEN):
    """FP-Growth trên ma trận thưa. Itemset là chỉ số cột; đổi sang movie_key bằng basket.columns."""
    t0 = time.perf_counter()
    itemsets = fpgrowth(basket, min_support=min_support, max_len=max_len)
    seconds = time.perf_counter() - t0
    itemsets["length"] = itemsets["itemsets"].apply(len)
    return itemsets, seconds


# Chuyển một tập chỉ số cột itemset của mlxtend sang danh sách movie_key kiểu nguyên đã sắp xếp.
def to_movie_keys(basket, itemset):
    return sorted(int(basket.columns[i]) for i in itemset)


# Sinh bảng luật kết hợp từ các tập phổ biến, lọc theo ngưỡng confidence và lift, rồi sắp xếp và đánh rule_id.
def build_rules(basket, itemsets, min_confidence=MIN_CONFIDENCE, min_lift=MIN_LIFT):
    rules = association_rules(itemsets, num_itemsets=len(basket), metric="confidence",
                              min_threshold=min_confidence)
    rules = rules[rules["lift"] > min_lift].copy()
    rules["antecedent_keys"] = rules["antecedents"].apply(lambda s: to_movie_keys(basket, s))
    rules["consequent_keys"] = rules["consequents"].apply(lambda s: to_movie_keys(basket, s))
    rules["rule_len"] = rules["antecedent_keys"].apply(len) + rules["consequent_keys"].apply(len)
    rules = rules.sort_values(["lift", "confidence"], ascending=False).reset_index(drop=True)
    rules["rule_id"] = rules.index + 1
    return rules


# Bổ sung cột boolean same_franchise cho biết toàn bộ phim ở hai vế luật có chung ít nhất một franchise tin cậy hay không.
def add_same_franchise(rules, mapping_path=TRUSTED_MAPPING_PATH):
    """same_franchise = mọi phim ở X và Y cùng thuộc ít nhất một franchise chung trong mapping tin cậy P02."""
    if not mapping_path.exists():
        print(f"[WARN] chưa có {mapping_path}; bỏ qua cột same_franchise "
              "(giải nén gói bàn giao của P02, xem docs/08_p08/README.md)")
        return rules
    franchises_of = franchise_sets(pd.read_parquet(mapping_path))

    # Kiểm tra một dòng luật có tất cả phim ở vế trái và vế phải thuộc cùng ít nhất một franchise hay không.
    def same(row):
        keys = list(row["antecedent_keys"]) + list(row["consequent_keys"])
        return bool(common_franchises(keys, franchises_of))

    rules["same_franchise"] = rules.apply(same, axis=1)
    return rules


# Lọc các luật 1 phim => 1 phim cho hệ gợi ý, sắp xếp theo Lift/Confidence và đánh thứ hạng trong từng phim vế trái.
def rules_for_recsys(rules):
    """Chỉ giữ luật 1 phim => 1 phim, xếp theo Lift rồi Confidence, đánh rank trong từng X."""
    one = rules[(rules["antecedent_keys"].apply(len) == 1) & (rules["consequent_keys"].apply(len) == 1)].copy()
    one["antecedent_key"] = one["antecedent_keys"].apply(lambda k: k[0])
    one["consequent_key"] = one["consequent_keys"].apply(lambda k: k[0])
    one = one.sort_values(["lift", "confidence"], ascending=False)
    one["rank_within_x"] = one.groupby("antecedent_key").cumcount() + 1
    return one.reset_index(drop=True)


# Kiểm tra ràng buộc hợp lệ của bảng luật: vế trái và vế phải rời nhau, đồng thời mọi luật đều có Lift > MIN_LIFT.
def check_rules(rules):
    """Kiểm tra không luật nào có X giao Y và mọi luật có Lift > MIN_LIFT."""
    overlap = rules.apply(lambda r: bool(set(r["antecedent_keys"]) & set(r["consequent_keys"])), axis=1).sum()
    assert overlap == 0, f"{overlap} luật có X giao Y"
    assert (rules["lift"] > MIN_LIFT).all(), "có luật Lift <= MIN_LIFT"


# Chạy lặp lại một hàm callable `repeats` lần và trả về kết quả lần cuối cùng danh sách thời gian đo theo giây.
def timed(run, repeats):
    """Chạy `run` `repeats` lần; trả về (kết quả lần cuối, list thời gian giây)."""
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        result = run()
        times.append(time.perf_counter() - t0)
    return result, times


# Tạo một dòng tóm tắt kết quả benchmark gồm trung vị và danh sách thời gian đo, đồng thời in ra màn hình.
def timing_row(name, n_itemsets, times):
    row = {"cấu hình": name, "số tập phổ biến": n_itemsets,
           "trung vị (giây)": round(statistics.median(times), 2),
           "các lần đo (giây)": [round(t, 2) for t in times]}
    print(f"  {name}: trung vị {row['trung vị (giây)']} giây {row['các lần đo (giây)']}", flush=True)
    return row


# So sánh thời gian chạy giữa FP-Growth và Apriori trên cả dữ liệu thưa lẫn đặc và lưu kết quả sau từng cấu hình.
def benchmark(basket, min_support=QUICK_MIN_SUPPORT, repeats=BENCHMARK_REPEATS, save=True, dense=None):
    """FP-Growth vs Apriori trên ma trận thưa và bảng bool đặc; báo trung vị của `repeats` lần đo."""
    dense = basket.sparse.to_dense() if dense is None else dense
    configs = {
        "FP-Growth / thưa": lambda: fpgrowth(basket, min_support=min_support, max_len=MAX_LEN),
        "Apriori / thưa": lambda: apriori(basket, min_support=min_support, max_len=MAX_LEN, low_memory=True),
        "FP-Growth / đặc": lambda: fpgrowth(dense, min_support=min_support, max_len=MAX_LEN),
        "Apriori / đặc": lambda: apriori(dense, min_support=min_support, max_len=MAX_LEN, low_memory=True),
    }
    rows = []
    for name, run in configs.items():
        result, times = timed(run, repeats)
        rows.append(timing_row(name, len(result), times))
        if save:
            save_benchmark(rows, basket, min_support, repeats)   # ghi sau mỗi cấu hình, lỡ dừng giữa chừng vẫn còn
    return pd.DataFrame(rows)


GRID_SUPPORTS = (0.20, 0.15, 0.10, 0.075)


# Chạy lưới benchmark ở nhiều mức min_support, đo tách biệt thêm bước dựng FP-Tree của mlxtend và FPTree tự cài.
def benchmark_grid(basket, supports=GRID_SUPPORTS, repeats=BENCHMARK_REPEATS):
    """Benchmark ở nhiều mức support, kèm thời gian riêng của bước dựng cây.

    Hai dòng thêm ở mỗi mức: bước dựng FP-Tree bên trong FP-Growth của mlxtend (`fpcommon.setup_fptree`,
    vòng lặp Python qua từng giao dịch) và FP-Tree tự cài của P08 (`fptree.FPTree`). Mức support nhỏ hơn
    QUICK_MIN_SUPPORT chỉ đo 1 lần để giới hạn thời gian chạy.
    """
    from mlxtend.frequent_patterns import fpcommon

    from .fptree import FPTree
    from .data_loader import basket_to_transactions

    dense = basket.sparse.to_dense()
    transactions = basket_to_transactions(basket)
    rows = []
    for support in supports:
        reps = repeats if support >= QUICK_MIN_SUPPORT else 1
        print(f"\nmin_support = {support} ({reps} lần đo)", flush=True)
        for row in benchmark(basket, support, reps, save=False, dense=dense).to_dict("records"):
            rows.append({"min_support": support, **row})
        _, times = timed(lambda: fpcommon.setup_fptree(basket, support), reps)
        rows.append({"min_support": support, **timing_row("FP-Growth / thưa: riêng bước dựng cây", None, times)})
        tree, times = timed(lambda: FPTree(transactions, support), reps)
        rows.append({"min_support": support, **timing_row("FP-Tree tự cài: dựng cây", None, times),
                     "số node": tree.stats()["n_nodes"]})
        save_benchmark_grid(rows, basket, supports, repeats)
    return pd.DataFrame(rows)


# Ghi bảng kết quả lưới benchmark ra tệp CSV và JSON kèm thông số môi trường vào thư mục artifacts/benchmark.
def save_benchmark_grid(rows, basket, supports, repeats):
    BENCHMARK_OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(BENCHMARK_OUT_DIR / "benchmark_grid.csv", index=False, encoding="utf-8-sig")
    meta = {
        "supports": list(supports), "max_len": MAX_LEN, "repeats": repeats,
        "repeats_note": f"support < {QUICK_MIN_SUPPORT} chỉ đo 1 lần",
        "n_transactions": int(basket.shape[0]), "n_items": int(basket.shape[1]),
        "mlxtend": mlxtend.__version__, "python": platform.python_version(), "machine": platform.platform(),
        "results": rows,
    }
    (BENCHMARK_OUT_DIR / "benchmark_grid.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2,
                                                                      default=str), encoding="utf-8")


# Ghi bảng kết quả benchmark đơn lẻ ra tệp CSV và JSON kèm cấu hình chạy vào thư mục artifacts/benchmark.
def save_benchmark(rows, basket, min_support, repeats):
    """Ghi kết quả benchmark ra artifacts/benchmark/ (CSV để xem nhanh, JSON kèm tham số và môi trường)."""
    BENCHMARK_OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(BENCHMARK_OUT_DIR / "benchmark.csv", index=False, encoding="utf-8-sig")
    meta = {
        "min_support": min_support, "max_len": MAX_LEN, "repeats": repeats,
        "n_transactions": int(basket.shape[0]), "n_items": int(basket.shape[1]),
        "mlxtend": mlxtend.__version__, "python": platform.python_version(), "machine": platform.platform(),
        "results": rows,
    }
    (BENCHMARK_OUT_DIR / "benchmark.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


# Điểm vào dòng lệnh chạy khai phá FP-Growth hoặc thực hiện benchmark tốc độ theo các cờ đầu vào.
def main():
    parser = argparse.ArgumentParser(description="P08: FP-Growth và luật kết hợp")
    parser.add_argument("--quick", action="store_true", help=f"dùng min_support={QUICK_MIN_SUPPORT} để kiểm tra nhanh")
    parser.add_argument("--benchmark", action="store_true", help="đo FP-Growth vs Apriori (chậm)")
    parser.add_argument("--benchmark-only", action="store_true", help="chỉ chạy benchmark, bỏ qua bước luật")
    parser.add_argument("--benchmark-grid", action="store_true",
                        help=f"benchmark ở các mức support {GRID_SUPPORTS} (rất chậm), bỏ qua bước luật")
    args = parser.parse_args()
    min_support = QUICK_MIN_SUPPORT if args.quick else MIN_SUPPORT

    print("Đang dựng basket từ ratings...", flush=True)
    t0 = time.perf_counter()
    basket, users = build_basket(FACT_MOVIE_RATINGS_PATH)
    print(f"Basket: {basket.shape[0]:,} user x {basket.shape[1]:,} phim "
          f"({time.perf_counter() - t0:.1f} giây)", flush=True)

    if args.benchmark_grid:
        print(benchmark_grid(basket).to_string(index=False))
        print(f"Đã lưu vào {BENCHMARK_OUT_DIR}")
        return

    if args.benchmark_only:
        print(f"\nBenchmark ở min_support={QUICK_MIN_SUPPORT} (mỗi cấu hình {BENCHMARK_REPEATS} lần):", flush=True)
        print(benchmark(basket))
        print(f"Đã lưu vào {BENCHMARK_OUT_DIR}")
        return

    print(f"Đang chạy FP-Growth (min_support={min_support}, max_len={MAX_LEN})...", flush=True)
    itemsets, fp_seconds = mine_itemsets(basket, min_support)
    print(f"FP-Growth chạy {fp_seconds:.1f} giây, tìm được {len(itemsets):,} tập phổ biến")
    print("Số tập phổ biến theo độ dài:")
    print(itemsets["length"].value_counts().sort_index())
    top = itemsets.sort_values("support", ascending=False).head(10).copy()
    top["movie_keys"] = top["itemsets"].apply(lambda s: to_movie_keys(basket, s))
    print(top[["support", "movie_keys"]])

    rules = add_same_franchise(build_rules(basket, itemsets))
    check_rules(rules)
    recsys = rules_for_recsys(rules)
    print(f"Tổng số luật (Lift > {MIN_LIFT}): {len(rules):,}")
    print(f"Số luật Lift > 2.0: {(rules['lift'] > 2.0).sum():,} (mục tiêu kế hoạch: > 250)")
    print(f"rules_for_recsys (1 phim => 1 phim): {len(recsys):,} luật")
    print(rules[["rule_id", "antecedent_keys", "consequent_keys", "support", "confidence", "lift",
                 "conviction"]].head(10))

    if args.benchmark:
        print(f"\nBenchmark ở min_support={QUICK_MIN_SUPPORT} (mỗi cấu hình {BENCHMARK_REPEATS} lần):", flush=True)
        print(benchmark(basket))
    return basket, users, itemsets, rules, recsys


if __name__ == "__main__":
    main()
