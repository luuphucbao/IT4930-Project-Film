"""Kiểm tra phụ của Sequel Decay: kết quả chính nhạy thế nào với ba phim Batman chỉ chiếu giới hạn.

Kết quả chính (run_all) giữ đủ mọi phim. Ở đây chỉ tính lại khi không tính ba phim trong LIMITED_RELEASE_FILMS
và ghi cả hai để so. Ba phim được nhận ra nhờ doanh thu rất nhỏ, nên chỉ dùng để kiểm tra phụ: bỏ phim theo
doanh thu là lọc theo chính đại lượng đang đo. Đặc điểm không dựa vào doanh thu của chúng: TMDB chỉ ghi chiếu
giới hạn (release type 2) ở Mỹ và lên bản số ngay hôm sau (xem ngày 04/12/2026). Tiêu chí này chưa được áp cho
toàn bộ 217 phim franchise.

Chạy từ thư mục gốc repo (không cần mạng, không ghi vào outputs/):
    python -m src.08_association_franchise.decay_sensitivity
Kết quả: artifacts/decay_sensitivity/decay_sensitivity.json
"""
import json

import numpy as np

from .config import ARTIFACTS_DIR
from .franchise_dynamics import build_movie_table, decay_insight, load_trusted, movie_decay_table

OUT_DIR = ARTIFACTS_DIR / "decay_sensitivity"
MIN_FILMS = 5                      # cùng ngưỡng với decay_insight (franchise có hơn 5 phim)
SLOPE = "sequel_decay_slope_log_real"
LIMITED_RELEASE_FRANCHISE = "Batman"
LIMITED_RELEASE_FILMS = ("Return of the Caped Crusaders", "The Killing Joke", "Batman and Harley Quinn")


def drop_films(movies, franchise_name, titles):
    """Bảng phim không có các tên trong `titles` của một franchise. Báo lỗi nếu thiếu tên nào."""
    mask = (movies["franchise_name"] == franchise_name) & movies["title_source"].isin(titles)
    found = set(movies.loc[mask, "title_source"])
    if found != set(titles):
        raise ValueError(f"{franchise_name}: không thấy {sorted(set(titles) - found)}")
    return movies[~mask]


def summarize(decay):
    """Trung bình hệ số góc thực (kèm khoảng tin cậy) của các franchise có hơn MIN_FILMS phim."""
    used = decay.loc[decay["n_films_used"] > MIN_FILMS].set_index("franchise_name")[SLOPE]
    ins = decay_insight(decay)
    return {"n_franchise": int(ins["n_franchise"]), "mean": float(ins["mean"]),
            "ci95": [float(ins["ci_low"]), float(ins["ci_high"])],
            "pct_per_film": float(100 * (np.exp(ins["mean"]) - 1)),
            "n_negative": int((used < 0).sum()),
            LIMITED_RELEASE_FRANCHISE: float(used[LIMITED_RELEASE_FRANCHISE])}


def largest_step(movies, franchise_name):
    """Bước nhảy danh nghĩa lớn nhất giữa hai phần liền nhau: phim trước, phim sau, đóng góp vào trung bình %."""
    g = movies[(movies["franchise_name"] == franchise_name) & movies["is_final"]
               & movies["worldwide_gross_usd"].notna()].sort_values("installment_order")
    gross = g["worldwide_gross_usd"].to_numpy(float)
    change = gross[1:] / gross[:-1] - 1
    i = int(change.argmax())
    titles = g["title_source"].tolist()
    return {"from": titles[i], "to": titles[i + 1], "change_ratio": float(change[i]),
            "mean_change_ratio": float(change.mean()),
            "contribution_to_mean": float(change[i] / len(change))}


def run(out_dir=OUT_DIR):
    trusted, _ = load_trusted()
    movies = build_movie_table(trusted)
    without = drop_films(movies, LIMITED_RELEASE_FRANCHISE, LIMITED_RELEASE_FILMS)
    result = {
        "note": "Kiểm tra phụ; kết quả chính giữ đủ mọi phim.",
        "films_left_out": list(LIMITED_RELEASE_FILMS),
        "all_films": summarize(movie_decay_table(movies)),
        "without_limited_release": summarize(movie_decay_table(without)),
        "batman_largest_step": largest_step(movies, LIMITED_RELEASE_FRANCHISE),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "decay_sensitivity.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                                    encoding="utf-8")
    return result


def main():
    result = run()
    for key in ("all_films", "without_limited_release"):
        v = result[key]
        print(f"{key:<24} TB {v['mean']:+.4f} [{v['ci95'][0]:+.4f}; {v['ci95'][1]:+.4f}] = "
              f"{v['pct_per_film']:+.1f}%/phần, âm {v['n_negative']}/{v['n_franchise']}, "
              f"Batman {v[LIMITED_RELEASE_FRANCHISE]:+.3f}")
    s = result["batman_largest_step"]
    print(f"Batman, trung bình % = {s['mean_change_ratio']:.0f}; bước {s['from']} -> {s['to']} đóng góp "
          f"{s['contribution_to_mean']:.0f}")
    print(f"-> {OUT_DIR / 'decay_sensitivity.json'}")


if __name__ == "__main__":
    main()
