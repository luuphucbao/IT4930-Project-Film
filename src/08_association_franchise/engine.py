# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/engine.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Cung cấp giao diện CowatchFranchiseEngine đọc trực tiếp bảng đầu ra P08 để gợi ý đồng xem cho P09 và tổng hợp franchise cho P10.
# ==============================================================================
"""Lớp đọc kết quả P08 cho P09 (gợi ý) và P10 (web). Chỉ đọc các bảng trong outputs/, không chạy lại khai phá.

    import importlib
    engine_mod = importlib.import_module("src.08_association_franchise.engine")
    engine = engine_mod.CowatchFranchiseEngine.load()
    engine.recommend_cowatched([155], top_k=10)                    # phim hay được thích cùng phim 155
    engine.score_candidate_pairs_for_p09([155, 272], [49026, 671]) # điểm cho từng phim ứng viên
    engine.get_franchise_summary_for_p10()                         # bảng 20 franchise

Mọi khóa phim là movie_key. Một luật X => Y "áp dụng được" cho một người dùng khi mọi phim trong X đều nằm
trong các phim người đó đã thích; chỉ dùng luật có vế phải đúng 1 phim (giống evaluate_recsys.py).
"""
from collections import defaultdict
from functools import cached_property

import pandas as pd

from .config import OUTPUT_DIR
from .franchise_dynamics import common_franchises, franchise_sets

RECOMMEND_COLUMNS = ["movie_key", "title", "cowatch_score", "max_lift", "mean_confidence", "zhang_metric",
                     "is_same_franchise", "n_rules"]
P09_COLUMNS = ["movie_key", "cowatch_lift_max", "cowatch_conf_mean", "same_franchise_bonus", "p08_cowatch_score"]


class CowatchFranchiseEngine:
    # Khởi tạo engine từ bảng luật kết hợp, bảng chỉ số franchise và quỹ đạo phim; lập chỉ mục tra cứu theo vế phải.
    def __init__(self, rules, franchise_metrics, franchise_movies):
        """rules: bảng p08_association_rules; franchise_metrics: p08_franchise_metrics;
        franchise_movies: p08_sequel_trajectories (cần cột movie_key, franchise_name)."""
        self.rules_df = rules
        self.franchise_metrics_df = franchise_metrics
        matched = franchise_movies[franchise_movies["movie_key"].notna()]
        self._franchises_of = franchise_sets(matched)      # movie_key -> tập tên franchise
        self._titles = {}
        self._by_consequent = defaultdict(list)            # phim Y -> các luật X => Y
        single = rules[rules["consequent_keys"].apply(len) == 1]
        for row in single.itertuples():
            y = int(row.consequent_keys[0])
            self._by_consequent[y].append({
                "antecedent": frozenset(int(k) for k in row.antecedent_keys),
                "lift": float(row.lift), "confidence": float(row.confidence),
                "zhang_metric": float(row.zhang_metric),
            })
        if "antecedent_titles" in rules:
            for keys_col, titles_col in (("antecedent_keys", "antecedent_titles"),
                                         ("consequent_keys", "consequent_titles")):
                for keys, titles in zip(rules[keys_col], rules[titles_col]):
                    self._titles.update(zip((int(k) for k in keys), titles))

    # Nạp sẵn các bảng Parquet công bố trong thư mục outputs để tạo thực thể CowatchFranchiseEngine.
    @classmethod
    def load(cls, output_dir=OUTPUT_DIR):
        """Nạp từ src/08_association_franchise/outputs/ (có sẵn sau khi clone repo)."""
        return cls(pd.read_parquet(output_dir / "p08_association_rules.parquet"),
                   pd.read_parquet(output_dir / "p08_franchise_metrics.parquet"),
                   pd.read_parquet(output_dir / "p08_sequel_trajectories.parquet"))

    # --- tra cứu ---------------------------------------------------------

    # Trả về toàn bộ DataFrame luật kết hợp X => Y kèm 6 độ đo đã tính.
    def get_association_rules(self):
        """Toàn bộ luật X => Y kèm 6 độ đo (support, confidence, lift, leverage, conviction, zhang_metric)."""
        return self.rules_df

    # Tra cứu tên franchise tin cậy của một phim (nối bằng " / " nếu thuộc nhiều franchise, hoặc None nếu không có).
    def get_movie_franchise(self, movie_key):
        """Tên franchise của phim theo mapping tin cậy P02 (nhiều franchise thì nối bằng " / "); None nếu không có."""
        names = self._franchises_of.get(int(movie_key))
        return " / ".join(sorted(names)) if names else None

    # Kiểm tra xem movie_key có chung ít nhất một franchise với bất kỳ phim nào trong tập liked hay không.
    def _same_franchise(self, movie_key, liked):
        return any(common_franchises([movie_key, k], self._franchises_of) for k in liked)

    # Lọc các luật 1 phim vế phải có kết luận là movie_key và toàn bộ vế trái đều nằm trong tập liked.
    def _firing_rules(self, movie_key, liked):
        return [r for r in self._by_consequent.get(int(movie_key), ()) if r["antecedent"] <= liked]

    # --- cho P09 ---------------------------------------------------------

    # Gợi ý top_k phim hay được thích cùng danh sách seed_movie_keys, xếp hạng theo Lift lớn nhất và Confidence trung bình.
    def recommend_cowatched(self, seed_movie_keys, top_k=20, include_intra_franchise=True):
        """Các phim hay được thích cùng các phim trong `seed_movie_keys`, xếp theo cowatch_score giảm dần.

        cowatch_score = max_lift = Lift lớn nhất trong các luật áp dụng được cho phim đó (đúng điểm đã được
        đánh giá trong recsys_eval). mean_confidence là trung bình Confidence của các luật đó; zhang_metric
        lấy của luật có Lift lớn nhất. Phim không có luật nào thì không xuất hiện.
        """
        liked = frozenset(int(k) for k in seed_movie_keys)
        rows = []
        for movie in self._by_consequent:
            if movie in liked:
                continue
            fired = self._firing_rules(movie, liked)
            if not fired:
                continue
            same = self._same_franchise(movie, liked)
            if same and not include_intra_franchise:
                continue
            best = max(fired, key=lambda r: r["lift"])
            rows.append({
                "movie_key": movie, "title": self._titles.get(movie),
                "cowatch_score": best["lift"], "max_lift": best["lift"],
                "mean_confidence": sum(r["confidence"] for r in fired) / len(fired),
                "zhang_metric": best["zhang_metric"], "is_same_franchise": same, "n_rules": len(fired),
            })
        out = pd.DataFrame(rows, columns=RECOMMEND_COLUMNS)
        out = out.sort_values(["cowatch_score", "mean_confidence", "movie_key"], ascending=[False, False, True])
        return out.head(top_k).reset_index(drop=True)

    # Chấm điểm đặc trưng đồng xem (max Lift, mean Confidence, cờ cùng franchise, điểm P08) cho từng phim ứng viên của P09.
    def score_candidate_pairs_for_p09(self, user_history_keys, candidate_movie_keys):
        """Mỗi phim ứng viên một dòng, giữ đúng thứ tự đưa vào. Phim không có luật áp dụng được nhận 0.

        cowatch_lift_max     : Lift lớn nhất của các luật áp dụng được (0 nếu không có)
        cowatch_conf_mean    : trung bình Confidence của các luật đó (0 nếu không có)
        same_franchise_bonus : 1.0 nếu ứng viên cùng franchise với ít nhất một phim trong lịch sử, ngược lại 0.0
        p08_cowatch_score    : Confidence lớn nhất của các luật đó, nằm trong [0, 1]
        """
        liked = frozenset(int(k) for k in user_history_keys)
        rows = []
        for movie in candidate_movie_keys:
            movie = int(movie)
            fired = self._firing_rules(movie, liked)
            rows.append({
                "movie_key": movie,
                "cowatch_lift_max": max((r["lift"] for r in fired), default=0.0),
                "cowatch_conf_mean": sum(r["confidence"] for r in fired) / len(fired) if fired else 0.0,
                "same_franchise_bonus": 1.0 if self._same_franchise(movie, liked - {movie}) else 0.0,
                "p08_cowatch_score": max((r["confidence"] for r in fired), default=0.0),
            })
        return pd.DataFrame(rows, columns=P09_COLUMNS)

    # --- cho P10 ---------------------------------------------------------

    # Trả về bảng tổng hợp chỉ số của 20 franchise phục vụ hiển thị trên giao diện web P10.
    def get_franchise_summary_for_p10(self):
        """Bảng 20 franchise (p08_franchise_metrics): doanh thu, Sequel Decay, điểm MovieLens, luật nội bộ."""
        return self.franchise_metrics_df

    # --- tương thích với engine cũ -----------------------------------------
    # P09 trên main (corpus_bridge.build_cowatch_bridge) đọc thẳng hai thuộc tính này của engine cũ.
    # Chỉ dựng khi được đọc lần đầu.

    # Dựng lười chỉ mục ánh xạ mỗi movie_key ở vế trái sang danh sách luật tương ứng để tương thích với P09.
    @cached_property
    def _antecedent_index(self):
        """movie_key -> các luật có phim đó ở vế trái, mỗi luật là một dict như engine cũ."""
        index = defaultdict(list)
        for row in self.rules_df.itertuples(index=False):
            entry = {
                "antecedent_keys": [int(k) for k in row.antecedent_keys],
                "consequent_keys": [int(k) for k in row.consequent_keys],
                "support": float(row.support), "confidence": float(row.confidence),
                "lift": float(row.lift), "zhang_metric": float(row.zhang_metric),
                "is_same_franchise": bool(getattr(row, "same_franchise", False)),
            }
            for k in entry["antecedent_keys"]:
                index[k].append(entry)
        return dict(index)

    # Dựng lười từ điển siêu dữ liệu (tiêu đề và tên franchise) cho các phim có ánh xạ franchise.
    @cached_property
    def movie_metadata(self):
        """movie_key -> {"title", "franchise_name"} cho các phim đã ghép được franchise."""
        return {int(mk): {"title": self._titles.get(int(mk)), "franchise_name": self.get_movie_franchise(mk)}
                for mk in self._franchises_of}
