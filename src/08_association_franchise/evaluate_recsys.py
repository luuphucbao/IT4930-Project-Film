# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/evaluate_recsys.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Đánh giá khả năng gợi ý của luật kết hợp FP-Growth (độc lập và kết hợp RRF với SVD) trên đúng giao thức chia theo thời gian của P07.
# ==============================================================================
"""Đánh giá luật kết hợp như một bộ gợi ý, trên đúng giao thức và đúng tập ứng viên của P07.

Chạy từ thư mục gốc repo (cần src/07_collaborative_svd/artifacts/svd_model.npz của P07):
    python -m src.08_association_franchise.evaluate_recsys

Giao thức chép từ src/07_collaborative_svd/evaluate_sampled_ranking.py:
  - chia theo thời gian tại mốc `temporal_cutoff_timestamp` của mô hình P07 (khoảng 90% train / 10% test);
  - user có hash(user_id) % 20 = 0 và có trong train của mô hình;
  - mỗi user 1 phim liên quan (rating giữ lại mới nhất >= 4, chưa xem ở train) + 100 phim âm lấy ngẫu nhiên
    từ danh mục phim của mô hình (seed 42 + user_id); HR@10, NDCG@10, Precision@10.
Khác P07 đúng một điểm: khi nhiều phim liên quan cùng timestamp mới nhất, P07 lấy phim DuckDB trả về trước
(phụ thuộc số luồng), ở đây cố định phim có id nhỏ nhất.
Luật được khai phá lại CHỈ trên ratings ở train để không rò rỉ thông tin của tập kiểm tra.
Kiểm tra cổng: đúng số user của P07, và HR@10 P07 công bố nằm trong khoảng HR@10 mà SVD đạt được
khi đổi phim liên quan ở các user bị hòa timestamp.

Kết quả: src/08_association_franchise/artifacts/recsys_eval/recsys_eval.json
"""
import argparse
import importlib
import json
import sys
import time
from collections import defaultdict

import numpy as np

from .config import ARTIFACTS_DIR, MAX_LEN, MIN_CONFIDENCE, MIN_LIFT, MIN_SUPPORT, REPO_ROOT, SEED
from .miner import build_rules, mine_itemsets
from .data_loader import basket_from_pairs

K = 10
N_NEGATIVES = 100
USER_HASH_MOD = 20
RRF_K = 60            # hằng số thường dùng của reciprocal rank fusion
N_BOOT = 2000
OUT_DIR = ARTIFACTS_DIR / "recsys_eval"
P07_DIR = REPO_ROOT / "src" / "07_collaborative_svd"
P07_MODEL_PATH = P07_DIR / "artifacts" / "svd_model.npz"
P07_RANKING_JSON = P07_DIR / "artifacts" / "ranking_sampled_negatives.json"
P07_SOURCE = REPO_ROOT / "data" / "01_bronze" / "bronze_raw_movielens_ratings.parquet"

# Cùng ngưỡng với transactions.SQL (phim >= 1000 lượt chấm >= 4, user >= 5 phim như vậy), nhưng chỉ trên train
# và đọc qua nguồn ratings của P07 để user_id/movie_id cùng hệ với tập ứng viên.
TRAIN_PAIRS_SQL = """
WITH high AS (SELECT user_id, movie_id FROM ({base}) r WHERE ({train}) AND rating >= 4.0),
items AS (SELECT movie_id FROM high GROUP BY 1 HAVING count(*) >= 1000),
h2 AS (SELECT h.* FROM high h JOIN items USING (movie_id)),
users AS (SELECT user_id FROM h2 GROUP BY 1 HAVING count(*) >= 5)
SELECT user_id, movie_id FROM h2 JOIN users USING (user_id)
"""


# ---------------------------------------------------------------------------
# Hàm thuần (có test trong tests/test_08_association_franchise/test_recsys_eval.py)
# ---------------------------------------------------------------------------

# Lập chỉ mục ánh xạ mỗi phim vế phải Y sang danh sách (tập phim vế trái X, lift) xếp theo lift giảm dần cho luật 1 phim vế phải.
def rule_index(rules):
    """{phim Y: [(tập phim X, lift), ...] xếp lift giảm dần}, chỉ lấy luật có vế phải đúng 1 phim."""
    index = defaultdict(list)
    single = rules[rules["consequent_keys"].apply(len) == 1]
    for x, y, lift in zip(single["antecedent_keys"], single["consequent_keys"], single["lift"]):
        index[int(y[0])].append((frozenset(int(k) for k in x), float(lift)))
    for entries in index.values():
        entries.sort(key=lambda e: -e[1])
    return dict(index)


# Chấm điểm từng phim ứng viên bằng giá trị Lift lớn nhất của luật áp dụng được từ tập phim người dùng đã thích.
def rule_scores(index, liked, candidates):
    """Điểm mỗi ứng viên = lift lớn nhất của luật X => {ứng viên} có X nằm trọn trong `liked`; 0 nếu không có."""
    scores = np.zeros(len(candidates))
    for i, movie in enumerate(candidates):
        for antecedent, lift in index.get(int(movie), ()):
            if antecedent <= liked:
                scores[i] = lift
                break
    return scores


# Chọn phim dương tính giữ lại có timestamp mới nhất (phá hòa theo movie_id nhỏ nhất) và trả về danh sách các phim đồng hạng.
def pick_positive(eligible):
    """(phim liên quan, các phim cùng timestamp mới nhất) từ danh sách (movie_id, timestamp); hòa thì lấy id nhỏ nhất."""
    latest = max(ts for _, ts in eligible)
    tied = sorted({mid for mid, ts in eligible if ts == latest})
    return tied[0], tied


# Trả về chỉ số sắp xếp giảm dần theo nhiều khóa ưu tiên bằng np.lexsort.
def rank_order(*keys):
    """Thứ tự giảm dần theo nhiều khóa: khóa đầu quan trọng nhất, khóa sau dùng để phá hòa."""
    return np.lexsort(keys[::-1])[::-1]


# Tính bộ chỉ số đánh giá xếp hạng (Hit@k, NDCG@k, Precision@k) theo công thức đồng nhất với P07.
def rank_metrics(order, labels, k=K):
    """(hit, NDCG, precision) của k vị trí đầu theo `order`, cùng công thức P07."""
    top = labels[order[:k]]
    discounts = 1.0 / np.log2(np.arange(2, len(top) + 2))
    dcg = float(np.sum(top.astype(float) * discounts))
    ideal_n = min(int(labels.sum()), k)
    idcg = float(np.sum(1.0 / np.log2(np.arange(2, ideal_n + 2))))
    return bool(top.any()), (dcg / idcg if idcg else 0.0), float(top.sum()) / max(1, len(top))


# Hợp nhất nhiều bảng xếp hạng ứng viên bằng công thức Reciprocal Rank Fusion 1 / (k + hạng).
def rrf_scores(orders, n, k=RRF_K):
    """Reciprocal rank fusion: cộng 1 / (k + hạng) của mỗi ứng viên qua các bảng xếp hạng."""
    total = np.zeros(n)
    for order in orders:
        ranks = np.empty(n)
        ranks[order] = np.arange(1, n + 1)
        total += 1.0 / (k + ranks)
    return total


# Tính giá trị trung bình và khoảng tin cậy bootstrap 95% qua n_boot lần lấy mẫu lại có hoàn lại theo người dùng.
def bootstrap_mean(values, n_boot=N_BOOT, seed=SEED):
    """(trung bình, cận dưới, cận trên) khoảng tin cậy 95% bootstrap theo user."""
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    means = values[rng.integers(0, len(values), size=(n_boot, len(values)))].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(values.mean()), float(lo), float(hi)


# ---------------------------------------------------------------------------
# Dữ liệu
# ---------------------------------------------------------------------------

# Nạp động lớp SVDMovieRecommender và hàm open_rating_source từ phân hệ P07.
def load_p07():
    """Nạp module của P07 theo tên gói (cách P07 README hướng dẫn)."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    model_mod = importlib.import_module("src.07_collaborative_svd.model")
    data_mod = importlib.import_module("src.07_collaborative_svd.data")
    return model_mod.SVDMovieRecommender, data_mod.open_rating_source


# Tái dựng tập người dùng kiểm thử, 101 phim ứng viên (1 dương tính + 100 âm tính) và lịch sử thích ở train theo giao thức P07.
def build_candidates(model, source):
    """Tập ứng viên giống hệt evaluate_sampled_ranking.py của P07, kèm phim user thích ở train."""
    cfg = model.config
    cutoff = model.training_summary["temporal_cutoff_timestamp"]
    train_filter = source.train_filter(cfg.test_percent, cfg.split_strategy, cutoff)
    test_filter = source.test_filter(cfg.test_percent, cfg.split_strategy, cutoff)
    sampled = f"hash(user_id) % {USER_HASH_MOD} = 0"

    test_by_user = defaultdict(list)
    for rows in source.iter_batches(f"""
            SELECT user_id, movie_id, rating, rating_timestamp FROM ({source.base_query}) ratings
            WHERE ({test_filter}) AND ({sampled}) ORDER BY user_id, rating_timestamp""", cfg.batch_size):
        for uid, mid, rating, timestamp in rows:
            test_by_user[int(uid)].append((int(mid), float(rating), int(timestamp)))

    seen_by_user, liked_by_user = defaultdict(set), defaultdict(set)
    for rows in source.iter_batches(f"""
            SELECT user_id, movie_id, rating FROM ({source.base_query}) ratings
            WHERE ({train_filter}) AND ({sampled}) ORDER BY user_id""", cfg.batch_size):
        for uid, mid, rating in rows:
            seen_by_user[int(uid)].add(int(mid))
            if rating >= cfg.relevant_threshold:
                liked_by_user[int(uid)].add(int(mid))

    catalog = model.movie_ids.astype(np.int64, copy=False)
    catalog_set = set(map(int, catalog.tolist()))
    known_users = set(map(int, model.user_ids.tolist()))
    users = []
    for uid, heldout in test_by_user.items():
        if uid not in known_users:
            continue
        heldout_ids = {mid for mid, _, _ in heldout}
        seen = seen_by_user.get(uid, set())
        eligible = [(mid, ts) for mid, rating, ts in heldout
                    if rating >= cfg.relevant_threshold and mid in catalog_set and mid not in seen]
        if not eligible:
            continue
        positive, tied = pick_positive(eligible)
        excluded = seen | heldout_ids
        available = np.fromiter((mid for mid in catalog if int(mid) not in excluded), dtype=np.int64)
        if available.size == 0:
            continue
        rng = np.random.default_rng(cfg.seed + (uid % 2_147_483_647))
        negatives = rng.choice(available, size=min(N_NEGATIVES, int(available.size)), replace=False)
        candidates = np.concatenate((np.asarray([positive], dtype=np.int64), negatives))
        users.append({"uid": uid, "candidates": candidates, "labels": candidates == positive, "tied": tied,
                      "liked": frozenset(liked_by_user.get(uid, set()))})
    return users, train_filter, cutoff


# Đếm số lượt chấm >= 4.0 trong tập train cho từng phim để làm baseline xếp hạng theo độ phổ biến.
def train_popularity(source, train_filter):
    rows = source.connection.execute(f"""
        SELECT movie_id, count(*) FROM ({source.base_query}) r
        WHERE ({train_filter}) AND rating >= 4.0 GROUP BY 1""").fetchall()
    return {int(m): int(c) for m, c in rows}


# Khai phá lại luật kết hợp FP-Growth chỉ trên dữ liệu train trước mốc cutoff để đảm bảo không rò rỉ dữ liệu kiểm thử.
def mine_train_rules(source, train_filter, cutoff):
    """Khai phá luật chỉ trên train; kiểm tra không có rating nào sau mốc cắt lọt vào."""
    latest = source.connection.execute(
        f"SELECT max(rating_timestamp) FROM ({source.base_query}) r WHERE ({train_filter})").fetchone()[0]
    assert latest <= cutoff, "dữ liệu train có rating sau mốc cắt"
    pairs = source.connection.execute(TRAIN_PAIRS_SQL.format(base=source.base_query, train=train_filter)).df()
    basket, _ = basket_from_pairs(pairs, "user_id", "movie_id")
    itemsets, seconds = mine_itemsets(basket, MIN_SUPPORT)
    rules = build_rules(basket, itemsets)
    info = {"n_transactions": int(basket.shape[0]), "n_items": int(basket.shape[1]),
            "n_itemsets": len(itemsets), "n_rules": len(rules), "fpgrowth_seconds": round(seconds, 1),
            "latest_train_timestamp": int(latest)}
    return rules, info


# ---------------------------------------------------------------------------
# Đánh giá
# ---------------------------------------------------------------------------

METHODS = ["Random", "Popularity", "SVD (P07)", "Luật kết hợp", "Luật + Popularity",
           "SVD + Popularity (RRF)", "SVD + Luật (RRF)"]
# Phần đóng góp riêng của luật: cùng phương pháp, có luật trừ không có luật (chênh lệch cặp theo user).
MARGINALS = {"Luật + Popularity - Popularity": ("Luật + Popularity", "Popularity"),
             "SVD + Luật - SVD + Popularity": ("SVD + Luật (RRF)", "SVD + Popularity (RRF)")}


# Xếp hạng danh sách phim ứng viên giảm dần theo điểm dự đoán từ mô hình SVD của P07.
def svd_order(model, uid, candidates):
    return np.argsort(model.predict_many(uid, candidates))[::-1]      # đúng cách P07 xếp hạng


# Tính khoảng giá trị HR@10 nhỏ nhất và lớn nhất của SVD khi thay đổi lựa chọn phim dương tính ở các user hòa timestamp.
def svd_hit_rate_range(users, model):
    """HR@10 nhỏ nhất / lớn nhất của SVD khi đổi phim liên quan ở các user có nhiều phim cùng timestamp mới nhất."""
    lo = hi = 0
    for user in users:
        hits = []
        for positive in user["tied"]:
            cand = user["candidates"].copy()
            cand[0] = positive
            hits.append(rank_metrics(svd_order(model, user["uid"], cand), cand == positive)[0])
        lo, hi = lo + min(hits), hi + max(hits)
    return lo / len(users), hi / len(users)


# [P08-RECSYS-RRF-EVAL] Tái khai phá luật chỉ trên 90% train P07 & đánh giá kết hợp SVD + Luật (RRF) bằng paired bootstrap CI
def evaluate(users, model, index, popularity):
    per_method = {m: [] for m in METHODS}
    fired, fired_positive, users_fired, n_candidates = 0, 0, 0, 0
    for user in users:
        cand, labels, uid = user["candidates"], user["labels"], user["uid"]
        n = len(cand)
        tiebreak = np.random.default_rng(SEED + 1 + (uid % 2_147_483_647)).random(n)
        pop = np.array([popularity.get(int(m), 0) for m in cand], dtype=float)
        rules = rule_scores(index, user["liked"], cand)
        fired += int((rules > 0).sum())
        fired_positive += int((rules[labels] > 0).sum())
        users_fired += int((rules > 0).any())
        n_candidates += n

        svd = svd_order(model, uid, cand)
        pop_order = rank_order(pop, tiebreak)
        rules_pop = rank_order(rules, pop, tiebreak)
        orders = {
            "Random": rank_order(tiebreak),
            "Popularity": pop_order,
            "SVD (P07)": svd,
            "Luật kết hợp": rank_order(rules, tiebreak),
            "Luật + Popularity": rules_pop,
            "SVD + Popularity (RRF)": rank_order(rrf_scores([svd, pop_order], n), tiebreak),
            "SVD + Luật (RRF)": rank_order(rrf_scores([svd, rules_pop], n), tiebreak),
        }
        for method, order in orders.items():
            per_method[method].append(rank_metrics(order, labels))

    hits = {m: np.array([h for h, _, _ in rows], dtype=float) for m, rows in per_method.items()}
    results = {}
    for method, rows in per_method.items():
        _, ndcg, prec = (np.array(col, dtype=float) for col in zip(*rows))
        hr, hr_lo, hr_hi = bootstrap_mean(hits[method])
        nd, nd_lo, nd_hi = bootstrap_mean(ndcg)
        diff, diff_lo, diff_hi = bootstrap_mean(hits[method] - hits["SVD (P07)"])
        results[method] = {"hit_rate@10": hr, "hit_rate_ci95": [hr_lo, hr_hi],
                           "ndcg@10": nd, "ndcg_ci95": [nd_lo, nd_hi], "precision@10": float(prec.mean()),
                           "hit_rate_minus_svd": diff, "hit_rate_minus_svd_ci95": [diff_lo, diff_hi]}
    marginals = {}
    for name, (with_rules, without) in MARGINALS.items():
        diff, lo, hi = bootstrap_mean(hits[with_rules] - hits[without])
        marginals[name] = {"hit_rate_diff": diff, "ci95": [lo, hi],
                           "users_changed": int((hits[with_rules] != hits[without]).sum())}
    coverage = {"candidates_with_a_rule": fired, "share_candidates_with_a_rule": fired / n_candidates,
                "users_with_any_rule_candidate": users_fired,
                "users_whose_positive_has_a_rule": fired_positive,
                "share_users_positive_covered": fired_positive / len(users),
                "precision_when_rule_fires": fired_positive / fired if fired else 0.0}
    return results, marginals, coverage


# Điểm vào dòng lệnh chạy toàn bộ đánh giá gợi ý theo giao thức P07, kiểm tra cổng xác thực và lưu recsys_eval.json.
def main():
    argparse.ArgumentParser(description="Đánh giá luật kết hợp như bộ gợi ý (giao thức P07)").parse_args()
    if not P07_MODEL_PATH.exists():
        raise SystemExit(f"Thiếu {P07_MODEL_PATH}; tải svd_model.npz theo docs/07_p07/README.md.")
    t0 = time.perf_counter()
    SVDMovieRecommender, open_rating_source = load_p07()
    model = SVDMovieRecommender.load(P07_MODEL_PATH)
    p07 = json.loads(P07_RANKING_JSON.read_text(encoding="utf-8"))

    with open_rating_source(P07_SOURCE, project_root=REPO_ROOT, memory_limit="4GB", threads=4) as source:
        print("Dựng tập ứng viên theo giao thức P07...", flush=True)
        users, train_filter, cutoff = build_candidates(model, source)
        print(f"  {len(users)} user", flush=True)
        popularity = train_popularity(source, train_filter)
        print("Khai phá luật trên train (FP-Growth)...", flush=True)
        rules, rule_info = mine_train_rules(source, train_filter, cutoff)
        print(f"  {rule_info['n_rules']:,} luật, {rule_info['fpgrowth_seconds']} giây", flush=True)

    index = rule_index(rules)
    results, marginals, coverage = evaluate(users, model, index, popularity)
    lo, hi = svd_hit_rate_range(users, model)
    gate = {"users_expected": p07["users_scored"], "users_got": len(users),
            "users_with_tied_positive": sum(len(u["tied"]) > 1 for u in users),
            "svd_hit_rate_p07_reported": p07["hit_rate@10"],
            "svd_hit_rate_range_over_tied_positives": [lo, hi],
            "svd_hit_rate_this_run": results["SVD (P07)"]["hit_rate@10"]}
    gate["protocol_matches_p07"] = (len(users) == p07["users_scored"]
                                    and lo - 1e-9 <= p07["hit_rate@10"] <= hi + 1e-9)

    out = {
        "protocol": {**p07["protocol"], "k": K, "temporal_cutoff_timestamp": cutoff,
                     "positive_tie_break": "nhiều phim cùng timestamp mới nhất: lấy movie_id nhỏ nhất",
                     "tie_break": "SVD xếp hạng như P07 (argsort); phương pháp khác phá hòa ngẫu nhiên, seed 43 + user_id",
                     "rrf_k": RRF_K, "bootstrap": f"{N_BOOT} lần theo user, seed {SEED}"},
        "gate": gate,
        "train_rules": {**rule_info, "min_support": MIN_SUPPORT, "max_len": MAX_LEN,
                        "min_confidence": MIN_CONFIDENCE, "min_lift": MIN_LIFT,
                        "consequents_with_rules": len(index)},
        "coverage": coverage,
        "results": results,
        "rules_marginal": marginals,
        "seconds": round(time.perf_counter() - t0, 1),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / "recsys_eval.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nCổng kiểm tra giao thức: {gate}")
    for method, r in results.items():
        print(f"  {method:<24} HR@10 {r['hit_rate@10']:.4f} [{r['hit_rate_ci95'][0]:.3f}; {r['hit_rate_ci95'][1]:.3f}]"
              f"  NDCG@10 {r['ndcg@10']:.4f}  so với SVD {r['hit_rate_minus_svd']:+.4f}")
    for name, m in marginals.items():
        print(f"  Đóng góp riêng của luật ({name}): {m['hit_rate_diff']:+.4f} "
              f"[{m['ci95'][0]:+.3f}; {m['ci95'][1]:+.3f}], {m['users_changed']} user đổi kết quả")
    print(f"Độ phủ: {coverage}")
    print(f"Đã ghi {path}")
    return 0 if gate["protocol_matches_p07"] else 1


if __name__ == "__main__":
    sys.exit(main())
