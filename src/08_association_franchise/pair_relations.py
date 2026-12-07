# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/pair_relations.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Phân loại các cặp phim trong luật kết hợp 1-1 thành cùng loạt phim, cùng đạo diễn hoặc liên kết ẩn để đánh giá tính khám phá.
# ==============================================================================
"""Các cặp phim trong luật 1 phim => 1 phim có quan hệ gì với nhau: cùng loạt phim, cùng đạo diễn, hay "ẩn".

Mỗi cặp phim lấy một lần (chiều có confidence cao hơn, giống Hình 9.1). Phân loại theo thứ tự:
  - "same_series": hai phim cùng một collection của TMDB (dim_movie.collection_id);
  - "same_director": khác loạt nhưng có chung ít nhất một đạo diễn (silver_movie_person, job = Director);
  - "hidden": khác loạt và khác đạo diễn, chỉ nối với nhau qua việc cùng được một nhóm người xem yêu thích.
movie_key của P01 chính là mã phim TMDB nên nối thẳng được với silver_movie_person.tmdb_id.

Chạy từ thư mục gốc repo (không cần mạng, không ghi vào outputs/):
    python -m src.08_association_franchise.pair_relations
Kết quả: artifacts/pair_relations/pair_relations.json
"""
import json

import duckdb
import numpy as np
import pandas as pd

from .config import ARTIFACTS_DIR, DIM_MOVIE_PATH, OUTPUT_DIR, SILVER_DIR

OUT_DIR = ARTIFACTS_DIR / "pair_relations"
RULES_PATH = OUTPUT_DIR / "p08_rules_for_recsys.parquet"
PERSON_PATH = SILVER_DIR / "silver_movie_person.parquet"
CLASSES = ("same_series", "same_director", "hidden")
TOP_N = (12, 50, 100)


# Khử trùng hai chiều của mỗi cặp phim (giữ chiều có confidence cao hơn) và sắp xếp theo lift giảm dần.
def unique_pairs(rules):
    """Mỗi cặp phim một dòng (chiều có confidence cao hơn), xếp theo lift giảm dần."""
    rules = rules.assign(pair=[tuple(sorted(p)) for p in zip(rules["antecedent_key"], rules["consequent_key"])])
    return (rules.sort_values("confidence", ascending=False).drop_duplicates("pair")
                 .sort_values("lift", ascending=False).reset_index(drop=True))


# Gán nhãn quan hệ same_series, same_director hoặc hidden cho từng cặp phim dựa trên collection và đạo diễn.
def classify_pairs(pairs, collection_of, directors_of):
    """Gán nhãn same_series / same_director / hidden cho từng cặp.

    collection_of: dict movie_key -> collection_id (không có thì phim không thuộc collection nào);
    directors_of: dict movie_key -> tập mã đạo diễn.
    """
    labels = []
    for a, b in zip(pairs["antecedent_key"], pairs["consequent_key"]):
        ca, cb = collection_of.get(a), collection_of.get(b)
        if ca is not None and ca == cb:
            labels.append("same_series")
        elif directors_of.get(a, set()) & directors_of.get(b, set()):
            labels.append("same_director")
        else:
            labels.append("hidden")
    return pairs.assign(relation=labels)


# Đếm số lượng cặp phim thuộc từng nhóm quan hệ trong bảng đã phân loại.
def counts(frame):
    return {c: int((frame["relation"] == c).sum()) for c in CLASSES}


# Tải luật 1-1, ghép thông tin collection và đạo diễn từ dim_movie/silver_movie_person, thống kê phân bố và lưu JSON.
def run(out_dir=OUT_DIR):
    pairs = unique_pairs(pd.read_parquet(RULES_PATH))
    keys = sorted(set(pairs["antecedent_key"]) | set(pairs["consequent_key"]))
    dim = pd.read_parquet(DIM_MOVIE_PATH, columns=["movie_key", "title", "release_year", "collection_id"])
    dim = dim[dim["movie_key"].isin(keys)]
    collection_of = {k: c for k, c in zip(dim["movie_key"], dim["collection_id"]) if pd.notna(c)}
    directors = duckdb.sql(
        "SELECT tmdb_id, list(DISTINCT person_id) AS d FROM read_parquet(?) WHERE job = 'Director' GROUP BY 1",
        params=[str(PERSON_PATH)]).df()
    directors_of = {k: set(d) for k, d in zip(directors["tmdb_id"], directors["d"]) if k in set(keys)}
    pairs = classify_pairs(pairs, collection_of, directors_of)

    title = {k: f"{t} ({int(y)})" if pd.notna(y) else t for k, t, y in zip(dim["movie_key"], dim["title"],
                                                                          dim["release_year"])}
    examples = {c: [{"pair": [title.get(a), title.get(b)], "lift": float(l)}
                    for a, b, l in pairs.loc[pairs["relation"] == c,
                                             ["antecedent_key", "consequent_key", "lift"]].head(8).to_numpy()]
                for c in CLASSES}
    result = {
        "source": str(RULES_PATH.name),
        "n_pairs": int(len(pairs)),
        "n_movies": len(keys),
        "share_movies_with_collection": float(np.mean([k in collection_of for k in keys])),
        "share_movies_with_director": float(np.mean([k in directors_of for k in keys])),
        "counts_all": counts(pairs),
        "counts_top": {str(n): counts(pairs.head(n)) for n in TOP_N},
        "median_lift": {c: float(pairs.loc[pairs["relation"] == c, "lift"].median()) for c in CLASSES},
        "examples": examples,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "pair_relations.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


# Điểm vào dòng lệnh chạy phân tích quan hệ cặp phim và in thống kê tổng hợp ra màn hình.
def main():
    r = run()
    print(f"{r['n_pairs']} cặp phim, {r['n_movies']} phim "
          f"({r['share_movies_with_collection']:.0%} có collection, {r['share_movies_with_director']:.0%} có đạo diễn)")
    print("Toàn bộ:", r["counts_all"], "| lift trung vị:", {k: round(v, 2) for k, v in r["median_lift"].items()})
    for n, c in r["counts_top"].items():
        print(f"Top {n}:", c)
    print(f"-> {OUT_DIR / 'pair_relations.json'}")


if __name__ == "__main__":
    main()
