# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/verify_rules.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Kiểm toán độc lập chỉ số support, confidence và lift của các luật FP-Growth bằng truy vấn SQL trực tiếp trên DuckDB.
# ==============================================================================
"""Đối chiếu 5 luật ngẫu nhiên: tính lại support/confidence/lift bằng SQL trên DuckDB, so với mlxtend.

Chạy từ thư mục gốc repo:
    python -m src.08_association_franchise.verify_rules
Mất khoảng 1 phút (dựng bảng giao dịch, chạy FP-Growth ở support 0.10 rồi kiểm tra).

Ý tưởng: không dùng lại code mlxtend để kiểm chính nó. Ta đếm trực tiếp trên bảng (user, phim)
xem có bao nhiêu user thích TẤT CẢ các phim trong một tập phim, rồi tự tính ba chỉ số.
"""
import sys

import duckdb

from .config import FACT_MOVIE_RATINGS_PATH, QUICK_MIN_SUPPORT, SEED
from .miner import build_rules, mine_itemsets
from .data_loader import SQL, build_basket

N_RULES = 5
TOLERANCE = 1e-9    # sai số cho phép khi so hai số thực


# Khởi tạo kết nối DuckDB và tạo bảng pairs(user_key, movie_key) khớp hoàn toàn với bộ lọc giao dịch của data_loader.
def load_pairs():
    """Mở DuckDB và tạo bảng `pairs(user_key, movie_key)`: mỗi dòng là một user đã chấm phim >= 4.0.

    Dùng đúng câu SQL lọc của transactions.py (phim >= 1000 lượt chấm cao, user >= 5 phim) nên
    bảng này khớp từng dòng với ma trận basket mà mlxtend nhìn thấy.
    """
    con = duckdb.connect()
    con.execute("SET memory_limit = '4GB'")
    con.execute("CREATE TABLE pairs AS " + SQL, [str(FACT_MOVIE_RATINGS_PATH)])
    return con


# Lấy mẫu ngẫu nhiên n luật kết hợp với SEED cố định để kiểm chứng lặp lại được.
def sample_rules(rules, n=N_RULES):
    """Chọn n luật ngẫu nhiên (SEED cố định để lần nào chạy cũng chọn đúng các luật đó)."""
    return rules.sample(n=n, random_state=SEED)


# Đếm số người dùng đã chấm >= 4.0 đồng thời tất cả các phim trong danh sách movie_keys bằng SQL.
def count_users_with_all(con, movie_keys):
    """Số user đã chấm >= 4.0 TẤT CẢ các phim trong `movie_keys` (một list int, ví dụ [85, 1891])."""
    keys_str = ", ".join(str(k) for k in movie_keys)
    n = str(len(movie_keys))

    sql = f"""
        SELECT count(*) FROM (
            SELECT user_key FROM pairs
            WHERE movie_key IN ({keys_str})
            GROUP BY user_key
            HAVING count(DISTINCT movie_key) = cast({n} as INT)
        )
    """
    return con.execute(sql).fetchone()[0]


# Tính trực tiếp bộ ba chỉ số support, confidence và lift của luật X => Y từ các số đếm giao dịch.
def metrics_from_counts(n_xy, n_x, n_y, n_users):
    """Tính (support, confidence, lift) của luật X => Y từ các số đếm.

        n_xy    : số user thích cả X lẫn Y
        n_x     : số user thích X
        n_y     : số user thích Y
        n_users : tổng số user (số giao dịch)

    Công thức:
        support    = tỉ lệ user thích cả X lẫn Y
        confidence = trong số user thích X, tỉ lệ cũng thích Y
        lift       = confidence / (tỉ lệ user thích Y)
    """
    support = n_xy/n_users
    confidence = n_xy/n_x
    lift = confidence/(n_y/n_users)
    return support, confidence, lift


# [P08-SQL-RULE-VERIFY] Kiểm toán độc lập Support/Confidence/Lift bằng DuckDB SQL thuần đối chiếu mlxtend sai số < 1e-9
def check_rule(con, n_users, rule):
    x, y = list(rule["antecedent_keys"]), list(rule["consequent_keys"])
    n_x = count_users_with_all(con, x)
    n_y = count_users_with_all(con, y)
    n_xy = count_users_with_all(con, x + y)
    computed = metrics_from_counts(n_xy, n_x, n_y, n_users)
    expected = (rule["support"], rule["confidence"], rule["lift"])
    ok = all(abs(a - b) <= TOLERANCE for a, b in zip(computed, expected))
    print(f"[{'PASS' if ok else 'FAIL'}] rule_id={rule['rule_id']}  {x} => {y}")
    for name, sql_value, mlxtend_value in zip(("support", "confidence", "lift"), computed, expected):
        print(f"        {name:<10} SQL={sql_value:.6f}   mlxtend={mlxtend_value:.6f}")
    return ok


# Chạy kiểm toán đối chiếu 5 luật mẫu giữa kết quả mlxtend và SQL DuckDB, trả về mã thoát 0 nếu khớp toàn bộ.
def main():
    print("Đang dựng bảng giao dịch trong DuckDB...", flush=True)
    con = load_pairs()
    n_users = con.execute("SELECT count(DISTINCT user_key) FROM pairs").fetchone()[0]
    print(f"Số giao dịch (user): {n_users:,}", flush=True)

    print(f"Đang chạy FP-Growth để lấy luật (min_support={QUICK_MIN_SUPPORT})...", flush=True)
    basket, _ = build_basket(FACT_MOVIE_RATINGS_PATH)
    assert basket.shape[0] == n_users, "bảng pairs và basket lệch số user"
    itemsets, _ = mine_itemsets(basket, QUICK_MIN_SUPPORT)
    rules = build_rules(basket, itemsets)

    results = [check_rule(con, n_users, rule) for _, rule in sample_rules(rules).iterrows()]
    print(f"\nKết quả: {sum(results)}/{len(results)} luật khớp mlxtend")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
