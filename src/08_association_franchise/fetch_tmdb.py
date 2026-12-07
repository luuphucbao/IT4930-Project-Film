# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/fetch_tmdb.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Thu thập mẫu thử nghiệm phim hoạt hình và người đóng (1995–2025) cùng thông tin phát hành MPA/quốc gia từ TMDB API có checkpoint.
# ==============================================================================
"""THỬ NGHIỆM: lấy mẫu phim hoạt hình và phim người đóng 1995-2025 từ TMDB API.

Không thuộc bảng bàn giao cho P09/P10 và không ghi vào dữ liệu của P01 (data/01_bronze).
Cần tệp .env ở gốc repo chứa TMDB_API_TOKEN=<API Read Access Token v4> (cùng biến P01 dùng).

Chạy từ thư mục gốc repo:
    python -m src.08_association_franchise.fetch_tmdb            # chạy tiếp từ checkpoint nếu có
    python -m src.08_association_franchise.fetch_tmdb --fresh    # bỏ checkpoint, lấy lại từ đầu

Cách chọn mẫu, giống nhau cho mọi năm:
  - phim hoạt hình: /discover/movie, with_genres=16, sort_by=vote_count.desc, N_PER_YEAR phim đầu;
  - phim người đóng: cùng quy tắc với without_genres=16,99 (bỏ hoạt hình và phim tài liệu).
Mỗi phim gọi thêm /movie/{id} để lấy budget, revenue, hãng sản xuất, collection, imdb_id.

Kết quả: artifacts/tmdb_market/tmdb_films.parquet và fetch_meta.json.

Mẫu thứ hai (--theatrical), cùng tiêu chí cho hai nhóm: phim chiếu rạp (with_release_type=2|3) có doanh thu
>= MIN_REVENUE_THEATRICAL, tìm bằng /discover sắp theo doanh thu giảm dần. Hoạt hình lấy hết; người đóng có
200-400 phim mỗi năm nên chọn ngẫu nhiên N_LIVE_ACTION_THEATRICAL phim (seed SEED + năm).
Kết quả: artifacts/tmdb_market_theatrical/tmdb_films.parquet và fetch_meta.json.

Kiểm định H1 (--release-info, chạy sau --theatrical): với mỗi phim có kinh phí và doanh thu của mẫu chiếu rạp,
gọi /movie/{id}/release_dates để lấy chứng nhận độ tuổi MPA của Mỹ và số nước có ngày chiếu rạp (type 2|3).
Kết quả: artifacts/tmdb_market_theatrical/release_info.parquet và release_info_meta.json.
"""
import argparse
import json
import os
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .config import (MAX_YEAR_MARKET, MIN_MONEY_USD, MIN_REVENUE_THEATRICAL, MIN_YEAR_MARKET,
                     N_LIVE_ACTION_THEATRICAL, N_PER_YEAR, REPO_ROOT, SEED, TMDB_MARKET_DIR,
                     TMDB_THEATRICAL_DIR)

TMDB_BASE_URL = "https://api.themoviedb.org/3"
PAGE_SIZE = 20                      # TMDB trả 20 phim mỗi trang /discover
MAX_PAGE = 500                      # TMDB trả lỗi 400 nếu page > 500
REQUEST_SLEEP = 0.05                # giống P01 (src/01_data_pipeline/ingestion.py)
GROUPS = {
    "animation": {"with_genres": "16"},
    "live_action": {"without_genres": "16,99"},
}
DISCOVER_CHECKPOINT = "discover_checkpoint.json"
DETAILS_CHECKPOINT = "details_checkpoint.jsonl"
FILMS_FILE = "tmdb_films.parquet"
META_FILE = "fetch_meta.json"


# Đọc khóa TMDB_API_TOKEN từ biến môi trường hoặc tệp .env ở gốc repo và dừng chương trình nếu thiếu.
def read_token(env_path=REPO_ROOT / ".env"):
    """Đọc TMDB_API_TOKEN từ biến môi trường hoặc tệp .env. Không in token ra màn hình."""
    if env_path.exists():
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=env_path, override=False)
    token = (os.getenv("TMDB_API_TOKEN") or "").strip()
    if not token:
        raise SystemExit(f"Chưa có TMDB_API_TOKEN. Tạo {env_path} với dòng TMDB_API_TOKEN=<API Read Access Token v4>.")
    return token


# Tạo đối tượng requests.Session gắn sẵn tiêu đề xác thực Bearer token và định dạng JSON cho TMDB API.
def make_session(token):
    import requests
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {token}", "accept": "application/json"})
    return session


# Gửi yêu cầu GET tới TMDB API với cơ chế tự thử lại theo backoff khi gặp lỗi mạng hoặc giới hạn tần suất 429.
def tmdb_get(session, endpoint, params=None, retries=5):
    """GET TMDB, thử lại khi gặp 429 hoặc lỗi mạng (theo cách P01 làm). 404 trả về {}."""
    import requests
    url = f"{TMDB_BASE_URL}/{endpoint.lstrip('/')}"
    for attempt in range(retries):
        try:
            response = session.get(url, params=params or {}, timeout=30)
            if response.status_code == 404:
                return {}
            if response.status_code == 429:
                wait = float(response.headers.get("Retry-After") or 2.0) * (attempt + 1)
                print(f"  [TMDB] 429 -> chờ {wait:.1f}s")
                time.sleep(wait)
                continue
            if response.status_code == 401:
                raise SystemExit("TMDB trả 401: token không hợp lệ (cần API Read Access Token v4).")
            response.raise_for_status()
            time.sleep(REQUEST_SLEEP)
            return response.json()
        except requests.RequestException as exc:
            if attempt == retries - 1:
                raise
            wait = 2 ** attempt
            print(f"  [TMDB] lỗi ({endpoint}): {type(exc).__name__} -> thử lại sau {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"TMDB request failed: {endpoint}")


# Tạo bộ tham số truy vấn /discover/movie sắp xếp theo vote_count giảm dần cho một nhóm và năm cụ thể.
def discover_params(group, year, page):
    params = {"primary_release_year": year, "sort_by": "vote_count.desc", "include_adult": "false",
              "include_video": "false", "language": "en-US", "page": page}
    params.update(GROUPS[group])
    return params


# Chuẩn hóa phản hồi JSON của endpoint /movie/{id} thành một bản ghi phẳng kèm danh sách hãng và thể loại nối bằng '|'.
def detail_record(detail, group, year, rank):
    """Rút các trường cần dùng từ /movie/{id}. Danh sách (hãng, thể loại) nối bằng '|'."""
    collection = detail.get("belongs_to_collection") or {}
    return {
        "tmdb_id": detail.get("id"),
        "group": group,
        "discover_year": year,
        "discover_rank": rank,
        "title": detail.get("title"),
        "original_title": detail.get("original_title"),
        "original_language": detail.get("original_language"),
        "release_date": detail.get("release_date") or None,
        "budget": detail.get("budget") or 0,
        "revenue": detail.get("revenue") or 0,
        "imdb_id": detail.get("imdb_id") or None,
        "vote_count": detail.get("vote_count"),
        "vote_average": detail.get("vote_average"),
        "popularity": detail.get("popularity"),
        "runtime": detail.get("runtime"),
        "genres": "|".join(g["name"] for g in detail.get("genres") or []),
        "production_companies": "|".join(c["name"] for c in detail.get("production_companies") or []),
        "production_company_ids": "|".join(str(c["id"]) for c in detail.get("production_companies") or []),
        "origin_country": "|".join(detail.get("origin_country") or []),
        "collection_id": collection.get("id"),
        "collection_name": collection.get("name"),
    }


# Nạp lại dữ liệu checkpoint discover và details đã lưu từ các lần chạy trước để tiếp tục thu thập không trùng lặp.
def load_checkpoints(out_dir):
    discover_path = out_dir / DISCOVER_CHECKPOINT
    discovered = json.loads(discover_path.read_text(encoding="utf-8")) if discover_path.exists() else {}
    details = {}
    details_path = out_dir / DETAILS_CHECKPOINT
    if details_path.exists():
        for line in details_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                details[(rec["group"], rec["tmdb_id"])] = rec
    return discovered, details


# Thống kê số phim và tỷ lệ có đủ cả budget > 0 lẫn revenue > 0 theo từng nhóm và năm phát hành.
def coverage_by_year(films):
    """Số phim và tỉ lệ có cả budget > 0 và revenue > 0, theo nhóm và năm."""
    has_money = (films["budget"] > 0) & (films["revenue"] > 0)
    table = (films.assign(has_money=has_money)
             .groupby(["group", "discover_year"])
             .agg(n=("tmdb_id", "size"), n_budget_revenue=("has_money", "sum"))
             .reset_index())
    table["share_budget_revenue"] = table["n_budget_revenue"] / table["n"]
    return table


# Thu thập mẫu top N_PER_YEAR phim nhiều vote nhất mỗi năm cho cả hai nhóm, lưu tmdb_films.parquet và fetch_meta.json.
def fetch(out_dir=TMDB_MARKET_DIR, years=None, n_per_year=N_PER_YEAR, fresh=False):
    out_dir.mkdir(parents=True, exist_ok=True)
    if fresh:
        for name in (DISCOVER_CHECKPOINT, DETAILS_CHECKPOINT):
            (out_dir / name).unlink(missing_ok=True)
    years = years or list(range(MIN_YEAR_MARKET, MAX_YEAR_MARKET + 1))
    session = make_session(read_token())
    discovered, details = load_checkpoints(out_dir)
    n_pages = -(-n_per_year // PAGE_SIZE)
    started = time.time()
    n_calls = 0

    for year in years:
        for group in GROUPS:
            key = f"{group}-{year}"
            if key not in discovered:
                ids = []
                for page in range(1, n_pages + 1):
                    data = tmdb_get(session, "discover/movie", discover_params(group, year, page))
                    n_calls += 1
                    ids += [m["id"] for m in data.get("results", [])]
                discovered[key] = ids[:n_per_year]
                (out_dir / DISCOVER_CHECKPOINT).write_text(json.dumps(discovered), encoding="utf-8")
            new = [(rank, mid) for rank, mid in enumerate(discovered[key], start=1) if (group, mid) not in details]
            with open(out_dir / DETAILS_CHECKPOINT, "a", encoding="utf-8") as f:
                for rank, mid in new:
                    detail = tmdb_get(session, f"movie/{mid}", {"language": "en-US"})
                    n_calls += 1
                    if not detail:
                        continue
                    rec = detail_record(detail, group, year, rank)
                    details[(group, mid)] = rec
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"{year}: xong ({n_calls} lời gọi, {time.time() - started:.0f}s)")

    wanted = {(g, mid) for key, ids in discovered.items() for mid in ids
              for g in [key.rsplit("-", 1)[0]] if int(key.rsplit("-", 1)[1]) in years}
    films = pd.DataFrame([rec for k, rec in details.items() if k in wanted])
    films = films.sort_values(["group", "discover_year", "discover_rank"]).reset_index(drop=True)
    films.to_parquet(out_dir / FILMS_FILE, index=False)

    coverage = coverage_by_year(films)
    meta = {
        "experimental": True,
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "TMDB API v3 (/discover/movie + /movie/{id})",
        "params": {"years": [min(years), max(years)], "n_per_year": n_per_year,
                   "sort_by": "vote_count.desc", "groups": GROUPS},
        "n_films": int(len(films)),
        "n_api_calls_this_run": n_calls,
        "coverage_by_year": coverage.to_dict(orient="records"),
    }
    (out_dir / META_FILE).write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=int), encoding="utf-8")
    return films, coverage


# ---------------------------------------------------------------------------
# Mẫu thứ hai: phim chiếu rạp có doanh thu >= MIN_REVENUE_THEATRICAL
# ---------------------------------------------------------------------------

THEATRICAL_CANDIDATES = "candidates_checkpoint.json"
THEATRICAL_DETAILS = "details_cache.jsonl"


# Tạo bộ tham số /discover/movie lọc phim chiếu rạp (type 2|3) sắp xếp theo doanh thu giảm dần.
def theatrical_params(group, year, page):
    params = {"primary_release_year": year, "sort_by": "revenue.desc", "with_release_type": "2|3",
              "include_adult": "false", "include_video": "false", "language": "en-US", "page": page}
    params.update(GROUPS[group])
    return params


# Chọn ngẫu nhiên cố định theo seed + year tối đa n phim người đóng từ danh sách ứng viên mà vẫn giữ thứ tự doanh thu.
def select_live_action(candidates, year, n=N_LIVE_ACTION_THEATRICAL, seed=SEED):
    """Chọn ngẫu nhiên n phim (giữ thứ tự doanh thu) trong danh sách ứng viên; ít hơn n thì lấy hết."""
    if len(candidates) <= n:
        return list(candidates)
    idx = np.sort(np.random.default_rng(seed + year).choice(len(candidates), n, replace=False))
    return [candidates[i] for i in idx]


# Thu thập mẫu chiếu rạp doanh thu >= min_revenue (lấy hết hoạt hình, lấy mẫu ngẫu nhiên người đóng) và ghi Parquet/JSON.
def fetch_theatrical(out_dir=TMDB_THEATRICAL_DIR, years=None, min_revenue=MIN_REVENUE_THEATRICAL):
    """Ứng viên = mọi phim trên các trang /discover (sắp theo doanh thu) cho tới trang có phim cuối dưới
    `min_revenue`. Sau khi lấy chi tiết, chỉ giữ phim có doanh thu >= min_revenue."""
    out_dir.mkdir(parents=True, exist_ok=True)
    years = years or list(range(MIN_YEAR_MARKET, MAX_YEAR_MARKET + 1))
    session = make_session(read_token())
    cand_path, cache_path = out_dir / THEATRICAL_CANDIDATES, out_dir / THEATRICAL_DETAILS
    candidates = json.loads(cand_path.read_text(encoding="utf-8")) if cand_path.exists() else {}
    cache = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                cache[rec["tmdb_id"]] = rec
    started, n_calls = time.time(), 0
    cache_file = open(cache_path, "a", encoding="utf-8")

    # Lấy chi tiết một phim theo tmdb_id từ cache cục bộ hoặc gọi TMDB API rồi ghi bổ sung vào tệp cache JSONL.
    def detail(mid):
        nonlocal n_calls
        if mid not in cache:
            raw = tmdb_get(session, f"movie/{mid}", {"language": "en-US"})
            n_calls += 1
            cache[mid] = detail_record(raw, None, None, None) if raw else {"tmdb_id": mid, "revenue": 0}
            cache[mid]["tmdb_id"] = mid
            cache_file.write(json.dumps(cache[mid], ensure_ascii=False) + "\n")
        return cache[mid]

    rows, meta_years = [], []
    try:
        for year in years:
            for group in GROUPS:
                key = f"{group}-{year}"
                if key not in candidates:
                    ids, page = [], 1
                    while page <= MAX_PAGE:
                        data = tmdb_get(session, "discover/movie", theatrical_params(group, year, page))
                        n_calls += 1
                        results = data.get("results", [])
                        ids += [m["id"] for m in results]
                        if not results or page >= data.get("total_pages", 0):
                            break
                        if (detail(results[-1]["id"]).get("revenue") or 0) < min_revenue:
                            break
                        page += 1
                    candidates[key] = ids
                    cand_path.write_text(json.dumps(candidates), encoding="utf-8")
                chosen = candidates[key] if group == "animation" else select_live_action(candidates[key], year)
                n_ok = 0
                for rank, mid in enumerate(chosen, start=1):
                    rec = dict(detail(mid), group=group, discover_year=year, discover_rank=rank)
                    rec["in_sample"] = (rec.get("revenue") or 0) >= min_revenue
                    n_ok += rec["in_sample"]
                    rows.append(rec)
                meta_years.append({"group": group, "year": year, "n_candidates": len(candidates[key]),
                                   "n_selected": len(chosen), "n_revenue_ok": int(n_ok)})
            print(f"{year}: xong ({n_calls} lời gọi, {time.time() - started:.0f}s)")
    finally:
        cache_file.close()

    films = pd.DataFrame(rows)
    films = films[films["in_sample"]].drop(columns="in_sample")
    films = films.sort_values(["group", "discover_year", "discover_rank"]).reset_index(drop=True)
    films.to_parquet(out_dir / FILMS_FILE, index=False)
    coverage = coverage_by_year(films)
    meta = {
        "experimental": True,
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "TMDB API v3 (/discover/movie sort_by=revenue.desc, with_release_type=2|3 + /movie/{id})",
        "params": {"years": [min(years), max(years)], "min_revenue_usd_nominal": min_revenue,
                   "n_live_action_per_year": N_LIVE_ACTION_THEATRICAL, "seed": SEED, "groups": GROUPS,
                   "animation": "tất cả ứng viên", "live_action": "chọn ngẫu nhiên"},
        "n_films": int(len(films)),
        "n_api_calls_this_run": n_calls,
        "candidates_by_year": meta_years,
        "coverage_by_year": coverage.to_dict(orient="records"),
    }
    (out_dir / META_FILE).write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=int), encoding="utf-8")
    return films, coverage


# ---------------------------------------------------------------------------
# Kiểm định H1: chứng nhận độ tuổi (Mỹ) và số nước chiếu rạp
# ---------------------------------------------------------------------------

MPA_RATINGS = ("G", "PG", "PG-13", "R", "NC-17")
THEATRICAL_TYPES = (2, 3)           # TMDB release type: 2 = chiếu rạp giới hạn, 3 = chiếu rạp
RELEASE_INFO_FILE = "release_info.parquet"
RELEASE_INFO_CACHE = "release_info_cache.jsonl"
RELEASE_INFO_META = "release_info_meta.json"


# Trích xuất chứng nhận độ tuổi MPA của Mỹ từ danh sách /release_dates, ưu tiên bản ghi chiếu rạp (type 2|3).
def us_certification(results):
    """Chứng nhận MPA của Mỹ từ kết quả /release_dates; ưu tiên bản ghi chiếu rạp; None nếu không có."""
    for country in results:
        if country.get("iso_3166_1") != "US":
            continue
        dates = country.get("release_dates", [])
        ordered = ([d for d in dates if d.get("type") in THEATRICAL_TYPES]
                   + [d for d in dates if d.get("type") not in THEATRICAL_TYPES])
        for d in ordered:
            cert = (d.get("certification") or "").strip().upper()
            if cert in MPA_RATINGS:
                return cert
    return None


# Lọc danh sách mã quốc gia có ít nhất một ngày phát hành chiếu rạp (type 2 hoặc 3) từ kết quả /release_dates.
def theatrical_countries(results):
    """Các nước có ít nhất một ngày chiếu rạp (type 2 hoặc 3)."""
    return sorted({c["iso_3166_1"] for c in results
                   if any(d.get("type") in THEATRICAL_TYPES for d in c.get("release_dates", []))})


# Gọi endpoint /release_dates cho các phim đủ dữ liệu tài chính trong mẫu chiếu rạp để phục vụ kiểm định giả thuyết H1.
def fetch_release_info(out_dir=TMDB_THEATRICAL_DIR):
    films = pd.read_parquet(out_dir / FILMS_FILE)
    money = (films["budget"] >= MIN_MONEY_USD) & (films["revenue"] >= MIN_MONEY_USD)
    ids = films.loc[money, "tmdb_id"].drop_duplicates().astype(int).tolist()
    cache_path = out_dir / RELEASE_INFO_CACHE
    cache = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                cache[rec["tmdb_id"]] = rec
    session = make_session(read_token())
    todo = [mid for mid in ids if mid not in cache]
    started = time.time()
    with open(cache_path, "a", encoding="utf-8") as f:
        for i, mid in enumerate(todo, start=1):
            results = tmdb_get(session, f"movie/{mid}/release_dates").get("results", [])
            rec = {"tmdb_id": mid, "us_certification": us_certification(results),
                   "n_theatrical_countries": len(theatrical_countries(results)),
                   "n_release_countries": len(results)}
            cache[mid] = rec
            f.write(json.dumps(rec) + "\n")
            if i % 200 == 0:
                print(f"  {i}/{len(todo)} phim ({time.time() - started:.0f}s)")
    info = pd.DataFrame([cache[mid] for mid in ids])
    info.to_parquet(out_dir / RELEASE_INFO_FILE, index=False)
    meta = {
        "experimental": True,
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "TMDB API v3 /movie/{id}/release_dates",
        "n_films": int(len(info)),
        "share_us_certification": float(info["us_certification"].notna().mean()),
        "share_theatrical_countries_gt0": float((info["n_theatrical_countries"] > 0).mean()),
        "n_api_calls_this_run": len(todo),
    }
    (out_dir / RELEASE_INFO_META).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return info, meta


# In bảng đối chiếu số phim và tỷ lệ có đủ kinh phí/doanh thu giữa hai nhóm hoạt hình và người đóng theo từng năm.
def print_coverage(coverage):
    wide = coverage.pivot(index="discover_year", columns="group", values=["n", "share_budget_revenue"])
    print("\nSố phim và tỉ lệ có cả kinh phí và doanh thu, theo năm:")
    print(f"{'năm':>5} | {'hoạt hình':>16} | {'người đóng':>16}")
    for year, row in wide.iterrows():
        cells = [f"{int(row[('n', g)]):>3} phim, {row[('share_budget_revenue', g)]:>5.0%}" for g in GROUPS]
        print(f"{year:>5} | {cells[0]:>16} | {cells[1]:>16}")


# Điểm vào dòng lệnh điều phối thu thập mẫu vote, mẫu chiếu rạp hoặc thông tin phát hành tùy theo cờ đầu vào.
def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fresh", action="store_true", help="bỏ checkpoint, lấy lại từ đầu")
    parser.add_argument("--theatrical", action="store_true",
                        help="mẫu thứ hai: phim chiếu rạp có doanh thu >= 1 triệu USD")
    parser.add_argument("--release-info", action="store_true",
                        help="kiểm định H1: chứng nhận độ tuổi và số nước chiếu rạp cho mẫu chiếu rạp")
    args = parser.parse_args()
    if args.release_info:
        info, meta = fetch_release_info()
        print(json.dumps(meta, ensure_ascii=False, indent=2))
        return
    if args.theatrical:
        films, coverage = fetch_theatrical()
        out = TMDB_THEATRICAL_DIR
    else:
        films, coverage = fetch(fresh=args.fresh)
        out = TMDB_MARKET_DIR
    print_coverage(coverage)
    print(f"\n{len(films)} phim -> {out / FILMS_FILE}")


if __name__ == "__main__":
    main()
