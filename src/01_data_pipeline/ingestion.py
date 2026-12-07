# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/ingestion.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Thu nạp dữ liệu phim đa nguồn (TMDB, OMDb, MovieLens 32M, Wikipedia, Kaggle) vào tầng Bronze dạng Parquet kèm cơ chế kiểm tra trước, resume và checkpoint.
# ==============================================================================

"""
Movie Lakehouse - Bronze Ingestion

Nguon du lieu:
1. TMDB API:
   - movie list / discover
   - movie details
   - credits (dien vien, dao dien, doan lam phim)
   - external IDs (IMDb, Wikidata, Facebook, Instagram, Twitter)
   - genres
2. OMDb API (bo sung):
   - IMDb rating / votes, Metascore
   - awards, director, actors, box office...
3. MovieLens 32M:
   - movies, ratings, tags, links (MovieLens <-> IMDb/TMDB)
4. Wikipedia Curated Datasets (4 danh muc / 5 bang):
   - Highest-grossing films, Most expensive films, AFI 100, Franchises
5. Kaggle Movies Dataset:
   - ashishkumarjayswal/movies-updated-data (tu dong tai CSV & chuyen Parquet)
6. IMDb Non-Commercial Datasets:
   - title.basics, title.ratings (bo sung metadata & diem IMDb cho kho archive)

Lenh chay tieu bieu:
- Test nhanh:
    python ingestion.py --pages 5 --details-limit 100 --omdb-limit 20
- Ban chinh:
    python ingestion.py --pages 500 --details-limit 50000 --omdb-limit 1000
- Chi tai Kaggle dataset ve Parquet:
    python ingestion.py --only-kaggle
- Kiem tra dieu kien (Dry Run):
    python ingestion.py --dry-run
"""

import argparse
import json
import os
import random
import re
import shutil
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Optional, Set

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import pandas as pd
import requests
from bs4 import BeautifulSoup

# Tự động tìm và nạp các biến môi trường từ tệp .env ở thư mục gốc dự án (có cơ chế đọc thủ công dự phòng).
def load_env_file():
    """Tu dong tim va doc file .env tai thu muc goc cua du an."""
    root_dir = Path(__file__).resolve().parents[2]
    env_path = root_dir / ".env"
    if not env_path.exists():
        env_path = Path.cwd() / ".env"

    if env_path.exists():
        try:
            from dotenv import load_dotenv
            load_dotenv(dotenv_path=env_path)
        except ImportError:
            pass

        # Fallback doc thu cong neu bien chua vao os.environ
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip("'\"")
                        if k and k not in os.environ:
                            os.environ[k] = v
        except Exception:
            pass

load_env_file()

try:
    from .config import BRONZE_DIR, ensure_directories
except ImportError:
    from config import BRONZE_DIR, ensure_directories


class MovieDataIngestionPipeline:
    """Ingest real movie data into the Bronze layer with safeguards and checkpointing."""

    TMDB_BASE_URL = "https://api.themoviedb.org/3"
    OMDB_BASE_URL = "https://www.omdbapi.com/"
    MOVIELENS_32M_URL = (
        "https://files.grouplens.org/datasets/movielens/ml-32m.zip"
    )
    WIKIPEDIA_USER_AGENT = "MovieLakehouse-IT4930/1.0 (student.project@hust.edu.vn)"
    WIKI_HIGHEST_GROSSING_URL = (
        "https://en.wikipedia.org/wiki/List_of_highest-grossing_films"
    )
    WIKI_MOST_EXPENSIVE_URL = (
        "https://en.wikipedia.org/wiki/List_of_most_expensive_films"
    )
    WIKI_AFI_100_URL = (
        "https://en.wikipedia.org/wiki/AFI%27s_100_Years...100_Movies_(10th_Anniversary_Edition)"
    )
    WIKI_FRANCHISES_URL = (
        "https://en.wikipedia.org/wiki/List_of_highest-grossing_franchises_and_film_series"
    )
    WIKI_OSCARS_URL = (
        "https://en.wikipedia.org/wiki/List_of_Academy_Award-winning_films"
    )
    WIKI_ANIMATED_URL = (
        "https://en.wikipedia.org/wiki/List_of_highest-grossing_animated_films"
    )
    KAGGLE_DATASET_HANDLE = "ashishkumarjayswal/movies-updated-data"
    KAGGLE_BRONZE_TABLE = "bronze_raw_kaggle_movies_dataset"
    # Khởi tạo đường ống thu nạp Bronze với khóa API TMDB/OMDb, phiên HTTP và cấu hình resume/checkpoint.
    def __init__(
        self,
        bronze_dir: Path = BRONZE_DIR,
        tmdb_token: Optional[str] = None,
        omdb_api_key: Optional[str] = None,
        request_sleep: float = 0.05,
        resume: bool = True,
        checkpoint_interval: int = 500,
    ):
        ensure_directories()

        self.bronze_dir = Path(bronze_dir)
        self.bronze_dir.mkdir(parents=True, exist_ok=True)

        self.tmdb_token = tmdb_token or os.getenv("TMDB_API_TOKEN")
        self.omdb_api_key = omdb_api_key or os.getenv("OMDB_API_KEY")
        self.request_sleep = max(0.0, request_sleep)
        self.resume = resume
        self.checkpoint_interval = max(50, checkpoint_interval)

        self.session = requests.Session()
        if self.tmdb_token:
            self.session.headers.update(
                {
                    "Authorization": f"Bearer {self.tmdb_token}",
                    "Accept": "application/json",
                    "User-Agent": "MovieLakehouse-IT4930/1.0",
                }
            )

    # ------------------------------------------------------------------
    # Pre-flight Checks (Kiem tra dieu kien truoc khi chay)
    # ------------------------------------------------------------------

    # Kiểm tra quyền ghi thư mục Bronze, dung lượng đĩa, khóa API TMDB/OMDb, cache MovieLens, Wikipedia và kagglehub trước khi chạy.
    def preflight_check(
        self,
        use_omdb: bool = True,
        use_movielens: bool = True,
        use_wikipedia: bool = True,
        use_kaggle: bool = True,
    ) -> bool:
        """
        Kiem tra toan bo dieu kien tien quyet truoc khi bat dau:
        1. Thu muc Bronze va dung luong dia trong
        2. TMDB API Token (cu phap & ket noi thuc te toi TMDB)
        3. OMDB API Key (tuy chon, kiem tra han muc / key hop le)
        4. MovieLens 32M Cache
        5. Ket noi toi Wikipedia
        6. Kaggle Dataset (kagglehub)
        """
        print("=" * 78)
        print("PRE-FLIGHT CHECK: KIEM TRA DIEU KIEN TRUOC KHI CHAY INGESTION")
        print("=" * 78)

        all_ok = True

        # 1. Kiem tra thu muc luu tru
        try:
            self.bronze_dir.mkdir(parents=True, exist_ok=True)
            test_file = self.bronze_dir / ".write_test.tmp"
            test_file.write_text("ok", encoding="utf-8")
            test_file.unlink()

            disk_usage = shutil.disk_usage(self.bronze_dir)
            free_gb = disk_usage.free / (1024 ** 3)
            print(f"[1/6] Thu muc Bronze:      {self.bronze_dir}")
            print(f"      Dung luong dia trong: {free_gb:.2f} GB")
            if free_gb < 3.0:
                print("      [CANH BAO] Dung luong trong < 3GB. MovieLens 32M can khoang 2-3GB de giai nen va luu Parquet.")
        except Exception as exc:
            print(f"[1/6] [LOI] Khong the ghi vao thu muc Bronze: {exc}")
            all_ok = False

        # 2. Kiem tra TMDB Token
        print("[2/6] TMDB API Token:")
        if not self.tmdb_token:
            print("      [LOI] Chua co TMDB_API_TOKEN!")
            print("      -> Hay tao file .env va dat: TMDB_API_TOKEN=<v4_read_access_token>")
            print("      -> Hoac truyen doi so: python ingestion.py --tmdb-token <token>")
            all_ok = False
        else:
            try:
                resp = self.session.get(
                    f"{self.TMDB_BASE_URL}/configuration",
                    timeout=15,
                )
                if resp.status_code == 200:
                    print("      [OK] Ket noi TMDB API thanh cong! Token hop le.")
                elif resp.status_code == 401:
                    print("      [LOI] Token TMDB khong hop le (401 Unauthorized).")
                    print("      Vui long kiem tra token Read Access Token (v4 auth Bearer).")
                    all_ok = False
                else:
                    print(f"      [CANH BAO] TMDB tra ve status code {resp.status_code}: {resp.text[:100]}")
            except requests.RequestException as exc:
                print(f"      [LOI] Khong the ket noi toi TMDB API: {exc}")
                all_ok = False

        # 3. Kiem tra OMDb API Key
        print("[3/6] OMDb API Key:")
        if not use_omdb:
            print("      [BO QUA] Tinh nang OMDb dang tat (--no-omdb).")
        elif not self.omdb_api_key:
            print("      [CHU Y] Chua co OMDB_API_KEY. OMDb se bi bo qua (TMDB van hoat dong bth).")
            print("      -> Neu can OMDb, hay them vao .env: OMDB_API_KEY=<key>")
        else:
            try:
                test_url = f"{self.OMDB_BASE_URL}?apikey={self.omdb_api_key}&i=tt0111161"
                resp = requests.get(test_url, timeout=15)
                data = resp.json() if resp.status_code == 200 else {}
                if data.get("Response") == "True":
                    print("      [OK] OMDB API Key hop le! San sang lam giau du lieu IMDb.")
                else:
                    err = data.get("Error", "Loi khong xac dinh")
                    print(f"      [CANH BAO] OMDb API: {err}")
                    if "limit reached" in err.lower():
                        print("      -> Ban da het han muc 1,000 calls/ngay cua OMDb free tier.")
            except Exception as exc:
                print(f"      [CANH BAO] Khong the kiem tra OMDb API: {exc}")

        # 4. Kiem tra MovieLens 32M Cache
        print("[4/6] MovieLens 32M Dataset:")
        if not use_movielens:
            print("      [BO QUA] MovieLens 32M dang tat (--no-movielens).")
        else:
            cache_file = self.bronze_dir.parent / "ml-32m.zip"
            if not cache_file.exists():
                cache_file = self.bronze_dir / "ml-32m.zip"

            if cache_file.exists():
                size_mb = cache_file.stat().st_size / (1024 * 1024)
                print(f"      [OK] Phat hien file cache san co: {cache_file.name} ({size_mb:.1f} MB)")
            else:
                print("      [THONG TIN] Chua co cache zip local. Pipeline se tu dong tai stream ~280MB.")

        # 5. Kiem tra Wikipedia
        print("[5/6] Wikipedia Sources:")
        if not use_wikipedia:
            print("      [BO QUA] Wikipedia dang tat (--no-wikipedia).")
        else:
            try:
                headers = {"User-Agent": self.WIKIPEDIA_USER_AGENT}
                w_resp = requests.get(self.WIKI_HIGHEST_GROSSING_URL, headers=headers, timeout=12)
                if w_resp.status_code == 200:
                    print("      [OK] Ket noi Wikipedia thanh cong! San sang cao 4 danh muc.")
                else:
                    print(f"      [CANH BAO] Wikipedia tra ve status code {w_resp.status_code}")
            except Exception as exc:
                print(f"      [CANH BAO] Khong the ket noi Wikipedia: {exc}")

        # 6. Kiem tra Kaggle
        print("[6/6] Kaggle Movies Dataset:")
        if not use_kaggle:
            print("      [BO QUA] Kaggle dataset dang tat (--no-kaggle).")
        else:
            try:
                import kagglehub
                print(f"      [OK] Thu vien kagglehub da san sang (dataset: {self.KAGGLE_DATASET_HANDLE}).")
            except ImportError:
                print("      [CANH BAO] Chua cai dat kagglehub. Se tu dong cai dat khi chay pipeline.")

        # Kiem tra checkpoint hien co
        if self.resume:
            details_path = self.bronze_dir / "bronze_raw_tmdb_details.parquet"
            if details_path.exists():
                try:
                    existing_df = pd.read_parquet(details_path, columns=["tmdb_id"])
                    print(f"[*] Che do Resume: Tim thay {len(existing_df):,} phim da co trong Bronze details.")
                    print("    Nhung phim nay se duoc tu dong bo qua, khong phai cao lai!")
                except Exception:
                    pass

        print("=" * 78)
        return all_ok

    # ------------------------------------------------------------------
    # HTTP Helper
    # ------------------------------------------------------------------

    # Gửi yêu cầu GET tới TMDB API có xử lý 404, tự động chờ khi gặp giới hạn tốc độ 429 và thử lại khi lỗi mạng.
    def _tmdb_get(
        self,
        endpoint: str,
        params: Optional[dict] = None,
        retries: int = 4,
    ) -> dict:
        """GET TMDB voi retry khi gap rate limit (429) hoac loi mang tam thoi."""
        url = f"{self.TMDB_BASE_URL}/{endpoint.lstrip('/')}"

        for attempt in range(retries):
            try:
                response = self.session.get(
                    url,
                    params=params or {},
                    timeout=30,
                )

                # TMDB tra ve 404 cho phim bi go / hop nhat -> bo qua, khong retry
                if response.status_code == 404:
                    return {}

                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After")
                    wait = float(retry_after) if retry_after else 2.0
                    wait *= attempt + 1
                    print(f"[TMDB] 429 rate limit -> cho {wait:.1f}s")
                    time.sleep(wait)
                    continue

                response.raise_for_status()
                time.sleep(self.request_sleep)
                return response.json()

            except requests.RequestException as exc:
                if attempt == retries - 1:
                    raise
                wait = 2 ** attempt
                print(f"[TMDB] Request error ({endpoint}): {exc} -> retry sau {wait}s")
                time.sleep(wait)

        raise RuntimeError(f"TMDB request failed: {endpoint}")

    # ------------------------------------------------------------------
    # TMDB - genres
    # ------------------------------------------------------------------

    # Lấy danh mục thể loại phim chính thức từ TMDB API dưới dạng DataFrame.
    def fetch_tmdb_genres(self) -> pd.DataFrame:
        data = self._tmdb_get(
            "/genre/movie/list",
            {"language": "en-US"},
        )

        return pd.DataFrame(
            [
                {
                    "genre_id": item.get("id"),
                    "genre_name": item.get("name"),
                }
                for item in data.get("genres", [])
            ]
        )

    # ------------------------------------------------------------------
    # TMDB - discover
    # ------------------------------------------------------------------

    # Thu thập danh sách phim từ TMDB Discover phân đoạn theo từng năm phát hành và hợp nhất với dữ liệu Bronze cũ khi resume.
    def fetch_tmdb_movies(
        self,
        max_pages: int = 500,
        language: str = "en-US",
        region: Optional[str] = None,
        sort_by: str = "popularity.desc",
        target_movies: Optional[int] = None,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
        pages_per_year: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        Lay danh sach phim tu /discover/movie.

        1 page TMDB tra ve toi da 20 ket qua.
        Tu dong phan doan (segments) theo nam phat hanh de thu thap tap du lieu lon.
        Ho tro phan bo deu so trang theo cac nam [start_year, end_year] de lap khoang trong du lieu (Goi 1).
        """
        if max_pages < 1:
            raise ValueError("max_pages phai >= 1")

        segment_page_limit = 500
        rows: List[dict] = []
        seen_ids: Set[int] = set()

        # Load existing movies neu dang chay resume
        existing_movies_path = self.bronze_dir / "bronze_raw_tmdb_movies.parquet"
        if self.resume and existing_movies_path.exists():
            try:
                prev_movies = pd.read_parquet(existing_movies_path)
                if not prev_movies.empty and "tmdb_id" in prev_movies.columns:
                    for prev_id in prev_movies["tmdb_id"]:
                        seen_ids.add(int(prev_id))
                    print(f"[TMDB Discover] Phat hien {len(seen_ids):,} phim co san trong Bronze.")
            except Exception as exc:
                print(f"[TMDB Discover] Khong doc duoc file cu: {exc}")

        current_year = datetime.now().year
        if start_year is not None and end_year is not None:
            years = list(range(max(start_year, end_year), min(start_year, end_year) - 1, -1))
        elif start_year is not None:
            years = list(range(start_year, 1920, -1))
        elif end_year is not None:
            years = list(range(current_year, end_year - 1, -1))
        else:
            years = list(range(current_year, 1920, -1))

        if pages_per_year is not None and pages_per_year > 0:
            effective_limit_per_year = pages_per_year
        elif len(years) > 1 and max_pages > 0 and (start_year is not None or end_year is not None):
            effective_limit_per_year = max(1, min(segment_page_limit, max_pages // len(years)))
        else:
            effective_limit_per_year = segment_page_limit

        pages_left = max_pages
        total_requested_pages = 0

        for year in years:
            if pages_left <= 0:
                break
            if target_movies and len(rows) >= target_movies:
                break

            pages_this_year = min(pages_left, effective_limit_per_year)
            pages_fetched_this_year = 0

            for page in range(1, pages_this_year + 1):
                params = {
                    "language": language,
                    "sort_by": sort_by,
                    "page": page,
                    "include_adult": "false",
                    "include_video": "false",
                    "primary_release_year": year,
                }
                if region:
                    params["region"] = region

                try:
                    data = self._tmdb_get("/discover/movie", params)
                except Exception as exc:
                    print(f"[WARN] TMDB Discover loi nam {year} page {page}: {exc}")
                    break

                results = data.get("results", [])
                pages_fetched_this_year += 1
                total_requested_pages += 1

                for movie in results:
                    tmdb_id = movie.get("id")
                    if tmdb_id is None or tmdb_id in seen_ids:
                        continue

                    seen_ids.add(tmdb_id)
                    rows.append(
                        {
                            "tmdb_id": tmdb_id,
                            "title": movie.get("title"),
                            "original_title": movie.get("original_title"),
                            "overview": movie.get("overview"),
                            "release_date": movie.get("release_date") or None,
                            "popularity": movie.get("popularity"),
                            "vote_average": movie.get("vote_average"),
                            "vote_count": movie.get("vote_count"),
                            "adult": movie.get("adult"),
                            "video": movie.get("video"),
                            "original_language": movie.get("original_language"),
                            "genre_ids": movie.get("genre_ids"),
                            "poster_path": movie.get("poster_path"),
                            "backdrop_path": movie.get("backdrop_path"),
                            "_query_release_year": year,
                        }
                    )

                if total_requested_pages % 20 == 0:
                    print(
                        f"[TMDB Discover] Tong pages={total_requested_pages:,} | "
                        f"Phim moi={len(rows):,} | Tong phim={len(seen_ids):,}"
                    )

                if not results or page >= data.get("total_pages", page):
                    break

                if target_movies and len(rows) >= target_movies:
                    break

            pages_left -= pages_fetched_this_year

            print(
                f"[TMDB Discover] Nam {year}: da cao {pages_fetched_this_year} trang, "
                f"hien co {len(rows):,} phim moi."
            )

        df_movies = pd.DataFrame(rows)
        # Merge voi du lieu cu neu resume
        if self.resume and existing_movies_path.exists():
            try:
                prev_movies = pd.read_parquet(existing_movies_path)
                df_movies = pd.concat([prev_movies, df_movies], ignore_index=True)
                df_movies = df_movies.drop_duplicates(subset=["tmdb_id"], keep="last")
            except Exception:
                pass

        return df_movies

    # ------------------------------------------------------------------
    # TMDB - details / credits / external IDs (TOI UU append_to_response + CHECKPOINT)
    # ------------------------------------------------------------------

    # Làm giàu chi tiết phim, credits và external IDs qua append_to_response của TMDB có hỗ trợ resume và lưu checkpoint định kỳ.
    def enrich_tmdb_details(
        self,
        movies: pd.DataFrame,
        details_limit: Optional[int] = 50000,
    ) -> Dict[str, pd.DataFrame]:
        """
        Lay details, credits va external IDs su dung append_to_response de giam 3 lan API calls.
        Ho tro Checkpoint va Resume tu dong de khong bao gio mat du lieu khi chay lau.
        """
        if details_limit is not None:
            movies = movies.head(details_limit).copy()

        detail_rows: List[dict] = []
        credit_rows: List[dict] = []
        external_rows: List[dict] = []

        existing_ids: Set[int] = set()
        details_file = self.bronze_dir / "bronze_raw_tmdb_details.parquet"
        credits_file = self.bronze_dir / "bronze_raw_tmdb_credits.parquet"
        external_file = self.bronze_dir / "bronze_raw_tmdb_external_ids.parquet"

        # 1. Kiem tra xem da co du lieu tu truoc (Resume)
        if self.resume and details_file.exists():
            try:
                existing_details = pd.read_parquet(details_file)
                if not existing_details.empty and "tmdb_id" in existing_details.columns:
                    existing_ids = set(existing_details["tmdb_id"].dropna().astype(int).tolist())
                    print(f"[TMDB Details RESUME] Phat hien {len(existing_ids):,} phim da cao tu truoc.")
                    detail_rows = existing_details.to_dict(orient="records")

                if credits_file.exists():
                    existing_credits = pd.read_parquet(credits_file)
                    credit_rows = existing_credits.to_dict(orient="records")

                if external_file.exists():
                    existing_external = pd.read_parquet(external_file)
                    external_rows = existing_external.to_dict(orient="records")
            except Exception as exc:
                print(f"[WARN] Khong the tai checkpoint cu: {exc}")

        # Loc danh sach phim can cao
        pending_movies = [m for m in movies.itertuples(index=False) if int(m.tmdb_id) not in existing_ids]
        total_pending = len(pending_movies)
        print(f"[TMDB Details] Tong phim can cao them: {total_pending:,} (da co: {len(existing_ids):,})")

        if total_pending == 0:
            print("[TMDB Details] Tat ca cac phim da duoc lam giau day du. Bo qua enrichment.")
            return {
                "bronze_raw_tmdb_details": pd.DataFrame(detail_rows),
                "bronze_raw_tmdb_credits": pd.DataFrame(credit_rows),
                "bronze_raw_tmdb_external_ids": pd.DataFrame(external_rows),
            }

        # Lưu dữ liệu details, credits và external_ids tích lũy hiện tại xuống các tệp Parquet tầng Bronze.
        def _save_checkpoint():
            """Luu checkpoint trung gian vao tang Bronze."""
            try:
                now_iso = datetime.now(timezone.utc).isoformat()
                for tname, rlist in [
                    ("bronze_raw_tmdb_details", detail_rows),
                    ("bronze_raw_tmdb_credits", credit_rows),
                    ("bronze_raw_tmdb_external_ids", external_rows),
                ]:
                    if rlist:
                        df_chk = pd.DataFrame(rlist)
                        df_chk["_ingested_at"] = now_iso
                        df_chk["_source_file"] = f"{tname}.parquet"
                        target = self.bronze_dir / f"{tname}.parquet"
                        df_chk.to_parquet(target, engine="pyarrow", compression="snappy", index=False)
                print(f"[CHECKPOINT] Da luu an toan {len(detail_rows):,} phim vao Bronze!")
            except Exception as chk_exc:
                print(f"[WARN] Loi luu checkpoint: {chk_exc}")

        processed_count = 0
        try:
            for index, row in enumerate(pending_movies, start=1):
                tmdb_id = row.tmdb_id

                try:
                    # Toi uu: Su dung append_to_response=credits,external_ids -> 1 call thay vi 3 calls!
                    data = self._tmdb_get(
                        f"/movie/{tmdb_id}",
                        {
                            "language": "en-US",
                            "append_to_response": "credits,external_ids",
                        },
                    )

                    if not data:
                        continue

                    # 1. Details
                    detail_rows.append(
                        {
                            "tmdb_id": tmdb_id,
                            "status": data.get("status"),
                            "runtime": data.get("runtime"),
                            "budget": data.get("budget"),
                            "revenue": data.get("revenue"),
                            "homepage": data.get("homepage"),
                            "tagline": data.get("tagline"),
                            "imdb_id": data.get("imdb_id"),
                            "original_language": data.get("original_language"),
                            "production_countries": data.get("production_countries"),
                            "production_companies": data.get("production_companies"),
                            "spoken_languages": data.get("spoken_languages"),
                            "belongs_to_collection": data.get("belongs_to_collection"),
                        }
                    )

                    # 2. Credits (Cast & Crew)
                    credits_data = data.get("credits", {})
                    for person in credits_data.get("cast", []):
                        credit_rows.append(
                            {
                                "tmdb_id": tmdb_id,
                                "person_id": person.get("id"),
                                "person_name": person.get("name"),
                                "credit_type": "cast",
                                "character": person.get("character"),
                                "job": None,
                                "department": person.get("known_for_department"),
                                "credit_order": person.get("order"),
                            }
                        )

                    for person in credits_data.get("crew", []):
                        credit_rows.append(
                            {
                                "tmdb_id": tmdb_id,
                                "person_id": person.get("id"),
                                "person_name": person.get("name"),
                                "credit_type": "crew",
                                "character": None,
                                "job": person.get("job"),
                                "department": person.get("department"),
                                "credit_order": None,
                            }
                        )

                    # 3. External IDs
                    ext_data = data.get("external_ids", {})
                    external_rows.append(
                        {
                            "tmdb_id": tmdb_id,
                            "imdb_id": ext_data.get("imdb_id") or data.get("imdb_id"),
                            "wikidata_id": ext_data.get("wikidata_id"),
                            "facebook_id": ext_data.get("facebook_id"),
                            "instagram_id": ext_data.get("instagram_id"),
                            "twitter_id": ext_data.get("twitter_id"),
                        }
                    )

                    processed_count += 1

                except Exception as exc:
                    # Bat toan bo cac ngoai le de tranh viec 1 phim bi loi lam crash pipeline
                    print(f"[WARN] TMDB movie {tmdb_id}: {exc}")

                # Bao cao tien do
                if index % 100 == 0 or index == total_pending:
                    print(
                        f"[TMDB details] {index:,}/{total_pending:,} "
                        f"({index / max(total_pending, 1) * 100:.1f}%) | "
                        f"Tong tich luy: {len(detail_rows):,} phim"
                    )

                # Tu dong luu checkpoint dinh ky
                if processed_count > 0 and processed_count % self.checkpoint_interval == 0:
                    _save_checkpoint()

        except KeyboardInterrupt:
            print("\n[INTERRUPT] Nhan tin hieu dung tu ban phim (Ctrl+C)!")
            print("[INTERRUPT] Dang luu tien do vao Bronze de ban co the tiep tuc sau...")
            _save_checkpoint()
            print("[INTERRUPT] Da luu thanh cong. Pipeline tam dung an toan.")
            sys.exit(0)

        # Luu lan cuoi
        _save_checkpoint()

        return {
            "bronze_raw_tmdb_details": pd.DataFrame(detail_rows),
            "bronze_raw_tmdb_credits": pd.DataFrame(credit_rows),
            "bronze_raw_tmdb_external_ids": pd.DataFrame(external_rows),
        }

    # ------------------------------------------------------------------
    # Gói 1: Thu thập metadata TMDB cho MovieLens Cohort (Lấp hố đen 1995-2023)
    # ------------------------------------------------------------------

    # Thu thập metadata TMDB cho nhóm phim MovieLens có nhiều lượt đánh giá nhằm lấp khoảng trống dữ liệu giai đoạn lịch sử.
    def crawl_tmdb_for_movielens_cohort(
        self,
        top_n: int = 5000,
        min_ratings: int = 50,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
    ) -> Dict[str, pd.DataFrame]:
        """
        [GOI 1 - UU TIEN SO 1] Thu thap du lieu TMDB cho danh muc phim MovieLens.
        Lap khoang trong thoi gian 1995-2023, cuu van 32 trieu ratings MovieLens
        bang cach cao chi tiet metadata (details, credits, external_ids, movies)
        cho cac phim co luot danh gia cao trong MovieLens thong qua movielens_links.
        """
        import duckdb

        links_file = self.bronze_dir / "bronze_raw_movielens_links.parquet"
        ratings_file = self.bronze_dir / "bronze_raw_movielens_ratings.parquet"

        if not links_file.exists():
            raise FileNotFoundError(
                f"Khong tim thay tep links: {links_file}. Vui long kiem tra hoac tai MovieLens truoc."
            )

        print("\n" + "=" * 78)
        print("[GOI 1] BAT DAU CAO TMDB CHO MOVIELENS COHORT (LAP HO DEN 1995-2023)")
        print("=" * 78)

        # 1. Truy van cac ung vien tiem nang nhat tu MovieLens bang DuckDB
        con = duckdb.connect()
        links_p = links_file.as_posix()
        ratings_p = ratings_file.as_posix() if ratings_file.exists() else None

        if ratings_p:
            print(f"[Goi 1] Quet 32M ratings tim top {top_n:,} phim MovieLens co >= {min_ratings} ratings...")
            query = f"""
                SELECT 
                    l.movielens_movie_id,
                    CAST(l.tmdb_id AS BIGINT) as tmdb_id,
                    l.imdb_id,
                    count(r.rating) as num_ratings
                FROM read_parquet('{links_p}') l
                JOIN read_parquet('{ratings_p}') r ON l.movielens_movie_id = r.movielens_movie_id
                WHERE l.tmdb_id IS NOT NULL AND l.tmdb_id > 0
                GROUP BY l.movielens_movie_id, l.tmdb_id, l.imdb_id
                HAVING count(r.rating) >= {min_ratings}
                ORDER BY num_ratings DESC
                LIMIT {top_n}
            """
        else:
            print(f"[Goi 1] Khong thay file ratings, lay top {top_n:,} phim tu links...")
            query = f"""
                SELECT 
                    movielens_movie_id,
                    CAST(tmdb_id AS BIGINT) as tmdb_id,
                    imdb_id,
                    100 as num_ratings
                FROM read_parquet('{links_p}')
                WHERE tmdb_id IS NOT NULL AND tmdb_id > 0
                LIMIT {top_n}
            """

        df_candidates = con.execute(query).df()
        con.close()

        total_candidates = len(df_candidates)
        print(f"[Goi 1] Tim thay {total_candidates:,} phim MovieLens hop le co tmdb_id.")

        # 2. Kiem tra Resume: loc cac tmdb_id da co trong Bronze TMDB
        existing_ids: Set[int] = set()
        details_file = self.bronze_dir / "bronze_raw_tmdb_details.parquet"
        movies_file_p = self.bronze_dir / "bronze_raw_tmdb_movies.parquet"
        credits_file = self.bronze_dir / "bronze_raw_tmdb_credits.parquet"
        external_file = self.bronze_dir / "bronze_raw_tmdb_external_ids.parquet"

        if self.resume and details_file.exists():
            try:
                prev_details = pd.read_parquet(details_file, columns=["tmdb_id"])
                existing_ids = set(prev_details["tmdb_id"].dropna().astype(int).tolist())
                print(f"[Goi 1 RESUME] Da co san {len(existing_ids):,} phim trong bronze_raw_tmdb_details.")
            except Exception as e:
                print(f"[WARN] Khong the doc details cu: {e}")

        pending_df = df_candidates[~df_candidates["tmdb_id"].isin(existing_ids)]
        total_pending = len(pending_df)
        print(f"[Goi 1] So phim can cao moi tu TMDB API: {total_pending:,} (Da co: {len(existing_ids):,})")

        if total_pending == 0:
            print("[Goi 1] Toan bo ung vien da duoc nap day du trong Bronze. Hoan tat!")
            return {}

        # 3. Bat dau cao tung phim qua TMDB API
        movie_rows: List[dict] = []
        detail_rows: List[dict] = []
        credit_rows: List[dict] = []
        external_rows: List[dict] = []

        now_iso = datetime.now(timezone.utc).isoformat()

        # Hợp nhất và ghi tích lũy 4 bảng TMDB (movies, details, credits, external_ids) vào tầng Bronze theo từng checkpoint.
        def _flush_checkpoint():
            """Ghi tich luy du lieu cao duoc vao Bronze Parquet."""
            if not detail_rows:
                return
            try:
                # 1. movies
                if movie_rows:
                    df_m_new = pd.DataFrame(movie_rows)
                    df_m_new["_ingested_at"] = now_iso
                    df_m_new["_source_file"] = "bronze_raw_tmdb_movies.parquet"
                    if movies_file_p.exists():
                        df_m_old = pd.read_parquet(movies_file_p)
                        new_m_ids = set(df_m_new["tmdb_id"].unique())
                        df_m_old = df_m_old[~df_m_old["tmdb_id"].isin(new_m_ids)]
                        df_m_all = pd.concat([df_m_old, df_m_new], ignore_index=True)
                    else:
                        df_m_all = df_m_new
                    df_m_all = df_m_all.drop_duplicates(subset=["tmdb_id"], keep="last")
                    df_m_all.to_parquet(movies_file_p, engine="pyarrow", compression="snappy", index=False)

                # 2. details
                if detail_rows:
                    df_d_new = pd.DataFrame(detail_rows)
                    df_d_new["_ingested_at"] = now_iso
                    df_d_new["_source_file"] = "bronze_raw_tmdb_details.parquet"
                    if details_file.exists():
                        df_d_old = pd.read_parquet(details_file)
                        new_d_ids = set(df_d_new["tmdb_id"].unique())
                        df_d_old = df_d_old[~df_d_old["tmdb_id"].isin(new_d_ids)]
                        df_d_all = pd.concat([df_d_old, df_d_new], ignore_index=True)
                    else:
                        df_d_all = df_d_new
                    df_d_all = df_d_all.drop_duplicates(subset=["tmdb_id"], keep="last")
                    df_d_all.to_parquet(details_file, engine="pyarrow", compression="snappy", index=False)

                # 3. credits
                if credit_rows:
                    df_c_new = pd.DataFrame(credit_rows)
                    df_c_new["_ingested_at"] = now_iso
                    df_c_new["_source_file"] = "bronze_raw_tmdb_credits.parquet"
                    if credits_file.exists():
                        df_c_old = pd.read_parquet(credits_file)
                        new_c_ids = set(df_c_new["tmdb_id"].unique())
                        df_c_old = df_c_old[~df_c_old["tmdb_id"].isin(new_c_ids)]
                        df_c_all = pd.concat([df_c_old, df_c_new], ignore_index=True)
                    else:
                        df_c_all = df_c_new
                    df_c_all = df_c_all.drop_duplicates(
                        subset=["tmdb_id", "person_id", "credit_type", "department", "job", "character"],
                        keep="last"
                    )
                    df_c_all.to_parquet(credits_file, engine="pyarrow", compression="snappy", index=False)

                # 4. external_ids
                if external_rows:
                    df_e_new = pd.DataFrame(external_rows)
                    df_e_new["_ingested_at"] = now_iso
                    df_e_new["_source_file"] = "bronze_raw_tmdb_external_ids.parquet"
                    if external_file.exists():
                        df_e_old = pd.read_parquet(external_file)
                        new_e_ids = set(df_e_new["tmdb_id"].unique())
                        df_e_old = df_e_old[~df_e_old["tmdb_id"].isin(new_e_ids)]
                        df_e_all = pd.concat([df_e_old, df_e_new], ignore_index=True)
                    else:
                        df_e_all = df_e_new
                    df_e_all = df_e_all.drop_duplicates(subset=["tmdb_id"], keep="last")
                    df_e_all.to_parquet(external_file, engine="pyarrow", compression="snappy", index=False)

                print(f"[Goi 1 CHECKPOINT] Da luu thanh cong {len(detail_rows):,} phim vao Bronze Parquet!")
            except Exception as e_chk:
                print(f"[WARN] Loi ghi checkpoint Goi 1: {e_chk}")

        try:
            for idx, row in enumerate(pending_df.itertuples(index=False), start=1):
                tmdb_id = int(row.tmdb_id)
                try:
                    data = self._tmdb_get(
                        f"/movie/{tmdb_id}",
                        {
                            "language": "en-US",
                            "append_to_response": "credits,external_ids",
                        },
                    )
                    if not data:
                        continue

                    # Parse release year
                    rel_date = data.get("release_date") or ""
                    query_year = int(rel_date[:4]) if len(rel_date) >= 4 and rel_date[:4].isdigit() else None

                    # Filter year if specified
                    if start_year and end_year and query_year:
                        min_y = min(start_year, end_year)
                        max_y = max(start_year, end_year)
                        if not (min_y <= query_year <= max_y):
                            continue

                    # genres
                    genre_ids = [g.get("id") for g in data.get("genres", []) if g.get("id") is not None]

                    # Movie row
                    movie_rows.append({
                        "tmdb_id": tmdb_id,
                        "title": data.get("title"),
                        "original_title": data.get("original_title"),
                        "overview": data.get("overview"),
                        "release_date": rel_date or None,
                        "popularity": data.get("popularity"),
                        "vote_average": data.get("vote_average"),
                        "vote_count": data.get("vote_count"),
                        "adult": data.get("adult", False),
                        "video": data.get("video", False),
                        "original_language": data.get("original_language"),
                        "genre_ids": genre_ids,
                        "poster_path": data.get("poster_path"),
                        "backdrop_path": data.get("backdrop_path"),
                        "_query_release_year": query_year,
                    })

                    # Details row
                    detail_rows.append({
                        "tmdb_id": tmdb_id,
                        "status": data.get("status"),
                        "runtime": data.get("runtime"),
                        "budget": data.get("budget"),
                        "revenue": data.get("revenue"),
                        "homepage": data.get("homepage"),
                        "tagline": data.get("tagline"),
                        "imdb_id": data.get("imdb_id"),
                        "original_language": data.get("original_language"),
                        "production_countries": data.get("production_countries"),
                        "production_companies": data.get("production_companies"),
                        "spoken_languages": data.get("spoken_languages"),
                        "belongs_to_collection": data.get("belongs_to_collection"),
                    })

                    # Credits
                    credits_data = data.get("credits") or {}
                    for c in credits_data.get("cast", []):
                        credit_rows.append({
                            "tmdb_id": tmdb_id,
                            "person_id": c.get("id"),
                            "person_name": c.get("name"),
                            "credit_type": "cast",
                            "character": c.get("character"),
                            "job": None,
                            "department": "Acting",
                            "credit_order": c.get("order"),
                        })
                    for c in credits_data.get("crew", []):
                        credit_rows.append({
                            "tmdb_id": tmdb_id,
                            "person_id": c.get("id"),
                            "person_name": c.get("name"),
                            "credit_type": "crew",
                            "character": None,
                            "job": c.get("job"),
                            "department": c.get("department"),
                            "credit_order": None,
                        })

                    # External IDs
                    ext_data = data.get("external_ids") or {}
                    external_rows.append({
                        "tmdb_id": tmdb_id,
                        "imdb_id": ext_data.get("imdb_id") or data.get("imdb_id"),
                        "wikidata_id": ext_data.get("wikidata_id"),
                        "facebook_id": ext_data.get("facebook_id"),
                        "instagram_id": ext_data.get("instagram_id"),
                        "twitter_id": ext_data.get("twitter_id"),
                    })

                except Exception as e_movie:
                    print(f"[WARN] Loi cao tmdb_id={tmdb_id}: {e_movie}")

                if idx % self.checkpoint_interval == 0:
                    print(f"[Goi 1 Tien do] Da xu ly {idx:,}/{total_pending:,} phim MovieLens...")
                    _flush_checkpoint()

        except KeyboardInterrupt:
            print("\n[INTERRUPT] Nhan tin hieu dung tu ban phim (Ctrl+C)!")
            print("[INTERRUPT] Dang luu checkpoint an toan truoc khi thoat...")
            _flush_checkpoint()
            print("[INTERRUPT] Da luu checkpoint thanh cong.")
            sys.exit(0)

        # Final flush
        _flush_checkpoint()
        print(f"[OK] Hoan tat cao Goi 1: Da lam giau them {len(detail_rows):,} phim lich su vao Bronze!")
        return {
            "bronze_raw_tmdb_movies": pd.DataFrame(movie_rows),
            "bronze_raw_tmdb_details": pd.DataFrame(detail_rows),
            "bronze_raw_tmdb_credits": pd.DataFrame(credit_rows),
            "bronze_raw_tmdb_external_ids": pd.DataFrame(external_rows),
        }

    # ------------------------------------------------------------------
    # OMDb - optional (QUOTA SAFEGUARD)
    # ------------------------------------------------------------------

    # Gọi OMDb API bổ sung thông tin theo mã IMDb ưu tiên phim phổ biến, lưu cache phim không tồn tại và tự dừng khi hết quota.
    def fetch_omdb_data(
        self,
        movies: pd.DataFrame,
        external_ids: Optional[pd.DataFrame] = None,
        omdb_limit: int = 1000,
    ) -> pd.DataFrame:
        """
        Lay OMDb bo sung theo IMDb ID.
        Tu dong phat hien het han muc (1,000 request/ngay) de dung lai an toan.
        Tu dong luu cache cac phim khong ton tai tren OMDb va uu tien phim pho bien.
        """
        if not self.omdb_api_key:
            print("[OMDb] Bo qua: chua co OMDB_API_KEY.")
            return pd.DataFrame()

        if external_ids is None or external_ids.empty:
            print("[OMDb] Bo qua: khong co TMDB external IDs.")
            return pd.DataFrame()

        cols_to_use = [
            c for c in ["tmdb_id", "title", "release_date", "vote_count", "popularity"]
            if c in movies.columns
        ]
        merged = movies[cols_to_use].merge(
            external_ids[["tmdb_id", "imdb_id"]],
            on="tmdb_id",
            how="inner",
        )

        merged = merged[
            merged["imdb_id"].notna()
            & merged["imdb_id"].astype(str).str.startswith("tt")
        ]

        # Resume OMDb: Doc cac phim da co trong Bronze
        existing_omdb_path = self.bronze_dir / "bronze_raw_omdb_movies.parquet"
        existing_imdb_ids: Set[str] = set()
        rows: List[dict] = []

        if self.resume and existing_omdb_path.exists():
            try:
                prev_omdb = pd.read_parquet(existing_omdb_path)
                if not prev_omdb.empty and "imdb_id" in prev_omdb.columns:
                    existing_imdb_ids = set(prev_omdb["imdb_id"].dropna().astype(str).tolist())
                    rows = prev_omdb.to_dict(orient="records")
                    print(f"[OMDb Resume] Phat hien {len(existing_imdb_ids):,} phim OMDb da co tu truoc.")
            except Exception:
                pass

        # Doc danh sach cache cac IMDb IDs khong ton tai tren OMDb
        unfound_cache_path = self.bronze_dir / ".omdb_not_found.json"
        unfound_imdb_ids: Set[str] = set()
        if self.resume and unfound_cache_path.exists():
            try:
                with open(unfound_cache_path, "r", encoding="utf-8") as f:
                    unfound_imdb_ids = set(json.load(f))
                if unfound_imdb_ids:
                    print(f"[OMDb Resume] Phat hien {len(unfound_imdb_ids):,} phim khong co tren OMDb duoc bo qua tu truoc.")
            except Exception:
                pass

        # Loc cac phim chua lay va chua bi danh dau la khong ton tai
        pending = merged[
            ~merged["imdb_id"].isin(existing_imdb_ids)
            & ~merged["imdb_id"].isin(unfound_imdb_ids)
        ].copy()

        # Uu tien theo so luong vote va do pho bien de toi da hoa ty le thanh cong
        sort_cols = []
        asc_flags = []
        if "vote_count" in pending.columns:
            pending["_vc"] = pd.to_numeric(pending["vote_count"], errors="coerce").fillna(0)
            sort_cols.append("_vc")
            asc_flags.append(False)
        if "popularity" in pending.columns:
            pending["_pop"] = pd.to_numeric(pending["popularity"], errors="coerce").fillna(0)
            sort_cols.append("_pop")
            asc_flags.append(False)

        if sort_cols:
            pending = pending.sort_values(by=sort_cols, ascending=asc_flags)
            pending = pending.drop(columns=[c for c in ["_vc", "_pop"] if c in pending.columns])

        to_query = pending.head(omdb_limit)
        print(f"[OMDb] So phim se goi OMDb: {len(to_query):,} (trong tong so {len(pending):,} phim con lai)")

        if to_query.empty:
            print("[OMDb] Khong con phim nao can goi OMDb.")
            return pd.DataFrame(rows)

        # Ghi danh sách các mã IMDb không tìm thấy trên OMDb ra tệp JSON cache để bỏ qua ở các lần chạy sau.
        def _save_unfound_cache():
            try:
                with open(unfound_cache_path, "w", encoding="utf-8") as f:
                    json.dump(sorted(list(unfound_imdb_ids)), f)
            except Exception:
                pass

        new_fetched = 0
        new_unfound = 0
        consecutive_network_errors = 0

        try:
            for index, row in enumerate(to_query.itertuples(index=False), start=1):
                params = {
                    "apikey": self.omdb_api_key,
                    "i": row.imdb_id,
                    "type": "movie",
                }

                try:
                    response = requests.get(
                        self.OMDB_BASE_URL,
                        params=params,
                        timeout=20,
                    )
                    response.raise_for_status()
                    data = response.json()
                    consecutive_network_errors = 0

                    if data.get("Response") == "True":
                        rows.append(
                            {
                                "tmdb_id": row.tmdb_id,
                                "imdb_id": data.get("imdbID"),
                                "omdb_title": data.get("Title"),
                                "year": data.get("Year"),
                                "rated": data.get("Rated"),
                                "released": data.get("Released"),
                                "runtime": data.get("Runtime"),
                                "genre": data.get("Genre"),
                                "director": data.get("Director"),
                                "writer": data.get("Writer"),
                                "actors": data.get("Actors"),
                                "plot": data.get("Plot"),
                                "language": data.get("Language"),
                                "country": data.get("Country"),
                                "awards": data.get("Awards"),
                                "poster": data.get("Poster"),
                                "imdb_rating": data.get("imdbRating"),
                                "imdb_votes": data.get("imdbVotes"),
                                "metascore": data.get("Metascore"),
                                "box_office": data.get("BoxOffice"),
                            }
                        )
                        new_fetched += 1
                    else:
                        err_msg = str(data.get("Error", ""))
                        if "limit reached" in err_msg.lower() or "invalid api key" in err_msg.lower():
                            print(f"\n[OMDb DUNG] Dung goi OMDb do loi he thong/han muc: '{err_msg}'.")
                            break
                        # Phim khong co du lieu tren OMDb ("Error getting data." / "Movie not found!")
                        unfound_imdb_ids.add(row.imdb_id)
                        new_unfound += 1

                except requests.RequestException as exc:
                    consecutive_network_errors += 1
                    print(f"[WARN] OMDb '{row.imdb_id}' loi mang ({consecutive_network_errors}/10): {exc}")
                    if consecutive_network_errors >= 10:
                        print(f"\n[OMDb DUNG] Gap {consecutive_network_errors} loi ket noi mang lien tiep. Tam dung goi OMDb.")
                        break

                if index % 50 == 0 or index == len(to_query):
                    print(
                        f"[OMDb] Tien do: {index:,}/{len(to_query):,} "
                        f"(Thanh cong: +{new_fetched:,} | Khong co: +{new_unfound:,})"
                    )

                # Checkpoint dinh ky
                if new_fetched > 0 and new_fetched % self.checkpoint_interval == 0:
                    _save_unfound_cache()
                    self.save_to_bronze({"bronze_raw_omdb_movies": pd.DataFrame(rows)})

                time.sleep(self.request_sleep if hasattr(self, "request_sleep") and self.request_sleep > 0 else 0.15)

        except KeyboardInterrupt:
            print("\n[INTERRUPT] Nhan tin hieu dung tu ban phim (Ctrl+C). Dang luu tien do...")
        finally:
            _save_unfound_cache()

        print(f"[OMDb] Tong ket phien: Lay thanh cong {new_fetched:,} phim, ghi nhan {new_unfound:,} phim khong ton tai tren OMDb.")
        return pd.DataFrame(rows)

    # ------------------------------------------------------------------
    # MovieLens 32M (CACHE + STREAM + MEMORY EFFICIENT)
    # ------------------------------------------------------------------

    # Tải và cache gói nén MovieLens 32M rồi đọc 4 tệp CSV (movies, ratings, tags, links) với kiểu dữ liệu tiết kiệm RAM.
    def fetch_movielens_32m(
        self,
        ratings_limit: Optional[int] = None,
        download_timeout: int = 600,
        skip_if_exists: bool = False,
    ) -> Dict[str, pd.DataFrame]:
        """
        Download MovieLens 32M voi cache local, stream progress va doc DataFrame tiet kiem RAM.
        """
        required_tables = [
            "bronze_raw_movielens_movies",
            "bronze_raw_movielens_ratings",
            "bronze_raw_movielens_tags",
            "bronze_raw_movielens_links",
        ]

        if skip_if_exists and all((self.bronze_dir / f"{t}.parquet").exists() for t in required_tables):
            print("[MovieLens] Tat ca cac file Parquet MovieLens da ton tai trong Bronze. Bo qua.")
            return {
                t: pd.read_parquet(self.bronze_dir / f"{t}.parquet")
                for t in required_tables
            }

        # Tim file cache zip
        cache_zip = self.bronze_dir.parent / "ml-32m.zip"
        if not cache_zip.exists():
            cache_zip = self.bronze_dir / "ml-32m.zip"

        if not cache_zip.exists():
            print(f"[MovieLens] Downloading MovieLens 32M tu {self.MOVIELENS_32M_URL}...")
            cache_zip.parent.mkdir(parents=True, exist_ok=True)

            with requests.get(self.MOVIELENS_32M_URL, stream=True, timeout=download_timeout) as resp:
                resp.raise_for_status()
                total_len = int(resp.headers.get("content-length", 0))
                downloaded = 0
                last_print = 0

                with open(cache_zip, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if downloaded - last_print >= 25 * 1024 * 1024 or (total_len and downloaded == total_len):
                                pct = f"({downloaded / total_len * 100:.1f}%)" if total_len else ""
                                print(f"[MovieLens Download] {downloaded / (1024 * 1024):.1f} MB {pct}")
                                last_print = downloaded

            print(f"[MovieLens] Da tai xong va cache tai: {cache_zip}")
        else:
            print(f"[MovieLens] Su dung file cache zip co san: {cache_zip}")

        # Doc file zip
        with zipfile.ZipFile(cache_zip) as zf:
            files = set(zf.namelist())
            required = {
                "ml-32m/movies.csv",
                "ml-32m/ratings.csv",
                "ml-32m/tags.csv",
                "ml-32m/links.csv",
            }
            missing = required - files
            if missing:
                raise RuntimeError(f"MovieLens ZIP thieu file: {sorted(missing)}")

            print("[MovieLens] Dang doc movies.csv...")
            movies = pd.read_csv(zf.open("ml-32m/movies.csv"))

            print("[MovieLens] Dang doc tags.csv...")
            tags = pd.read_csv(zf.open("ml-32m/tags.csv"))

            print("[MovieLens] Dang doc links.csv...")
            links = pd.read_csv(zf.open("ml-32m/links.csv"))

            print(f"[MovieLens] Dang doc ratings.csv (limit={ratings_limit})...")
            # Toi uu hoa RAM: Chi doc nrows can thiet neu co ratings_limit
            ratings_dtypes = {
                "userId": "int32",
                "movieId": "int32",
                "rating": "float32",
                "timestamp": "int64",
            }
            if ratings_limit is not None and ratings_limit > 0:
                ratings = pd.read_csv(
                    zf.open("ml-32m/ratings.csv"),
                    nrows=ratings_limit,
                    dtype=ratings_dtypes,
                )
            else:
                ratings = pd.read_csv(
                    zf.open("ml-32m/ratings.csv"),
                    dtype=ratings_dtypes,
                )

        movies = movies.rename(
            columns={
                "movieId": "movielens_movie_id",
                "title": "movielens_title",
                "genres": "movielens_genres",
            }
        )

        ratings = ratings.rename(
            columns={
                "userId": "movielens_user_id",
                "movieId": "movielens_movie_id",
                "rating": "rating",
                "timestamp": "rating_timestamp",
            }
        )

        tags = tags.rename(
            columns={
                "userId": "movielens_user_id",
                "movieId": "movielens_movie_id",
                "tag": "tag",
                "timestamp": "tag_timestamp",
            }
        )

        links = links.rename(
            columns={
                "movieId": "movielens_movie_id",
                "imdbId": "imdb_id",
                "tmdbId": "tmdb_id",
            }
        )

        print(
            f"[MovieLens] Doc thanh cong: movies={len(movies):,}, "
            f"ratings={len(ratings):,}, tags={len(tags):,}, links={len(links):,}"
        )

        return {
            "bronze_raw_movielens_movies": movies,
            "bronze_raw_movielens_ratings": ratings,
            "bronze_raw_movielens_tags": tags,
            "bronze_raw_movielens_links": links,
        }

    # ------------------------------------------------------------------
    # Wikipedia - Benchmarks, Curated Lists & Franchises
    # ------------------------------------------------------------------

    # Loại bỏ chú thích chân trang dạng ngoặc vuông, ký hiệu đặc biệt và khoảng trắng thừa trong văn bản Wikipedia.
    @staticmethod
    def _clean_wiki_text(text) -> str:
        """Lam sach ky tu footnote, chu thich va ky hieu dac biet tu Wikipedia."""
        if text is None or pd.isna(text):
            return ""
        t = re.sub(r"\[.*?\]", "", str(text))
        t = re.sub(r"[\$§\*†‡]", "", t)
        return re.sub(r"\s+", " ", t).strip()

    # Trích xuất và chuyển đổi chuỗi tiền tệ USD từ bảng Wikipedia thành giá trị số thực float.
    @staticmethod
    def _parse_currency(val) -> Optional[float]:
        """Chuyen doi chuoi tien te ($2,923,710,708 hoac F8$1,238,764,765) thanh so thuc float."""
        if not val or pd.isna(val):
            return None
        text = str(val)
        dollar_match = re.search(r"\$\s*([\d,]+(?:\.\d+)?)", text)
        if dollar_match:
            cleaned = dollar_match.group(1).replace(",", "")
        else:
            cleaned = re.sub(r"[^\d.]", "", text)
        try:
            return float(cleaned) if cleaned else None
        except ValueError:
            return None

    # Thu thập bảng danh sách phim có doanh thu toàn cầu cao nhất mọi thời đại từ Wikipedia.
    def fetch_wikipedia_highest_grossing(self) -> pd.DataFrame:
        """
        1. Danh sach phim co doanh thu cao nhat moi thoi dai (Top 50 Highest-grossing films).
        Nguon: https://en.wikipedia.org/wiki/List_of_highest-grossing_films
        """
        print("[Wikipedia] Thu thap Danh sach phim co doanh thu cao nhat moi thoi dai...")
        headers = {"User-Agent": self.WIKIPEDIA_USER_AGENT}
        resp = requests.get(self.WIKI_HIGHEST_GROSSING_URL, headers=headers, timeout=25)
        resp.raise_for_status()

        tables = pd.read_html(BytesIO(resp.content))
        df_raw = tables[0].copy()

        rank_s = pd.to_numeric(df_raw["Rank"].astype(str).str.extract(r"(\d+)")[0], errors="coerce")
        title_s = df_raw["Title"].apply(self._clean_wiki_text)
        year_s = pd.to_numeric(df_raw["Year"].astype(str).str.extract(r"(\d{4})")[0], errors="coerce")
        gross_raw = df_raw["Worldwide gross"].astype(str)
        gross_usd = df_raw["Worldwide gross"].apply(self._parse_currency)
        peak_s = df_raw["Peak"].astype(str) if "Peak" in df_raw.columns else None

        df = pd.DataFrame({
            "rank": rank_s,
            "peak_rank": peak_s,
            "title": title_s,
            "release_year": year_s,
            "worldwide_gross": gross_raw,
            "worldwide_gross_usd": gross_usd,
        }).dropna(subset=["title"])

        print(f"[Wikipedia] Da thu thap {len(df):,} phim doanh thu cao nhat moi thoi dai.")
        return df

    # Thu thập bảng danh sách các bộ phim có kinh phí sản xuất đắt đỏ nhất từ Wikipedia.
    def fetch_wikipedia_most_expensive(self) -> pd.DataFrame:
        """
        2. Danh sach phim co kinh phi san xuat dat do nhat (Most expensive films).
        Nguon: https://en.wikipedia.org/wiki/List_of_most_expensive_films
        """
        print("[Wikipedia] Thu thap Danh sach phim co kinh phi san xuat dat do nhat...")
        headers = {"User-Agent": self.WIKIPEDIA_USER_AGENT}
        resp = requests.get(self.WIKI_MOST_EXPENSIVE_URL, headers=headers, timeout=25)
        resp.raise_for_status()

        tables = pd.read_html(BytesIO(resp.content))
        df_raw = tables[0].copy()

        cost_col = [c for c in df_raw.columns if "cost" in str(c).lower()][0]
        rank_s = pd.to_numeric(df_raw["Rank"].astype(str).str.extract(r"(\d+)")[0], errors="coerce")
        title_s = df_raw["Title"].apply(self._clean_wiki_text)
        year_s = pd.to_numeric(df_raw["Year"].astype(str).str.extract(r"(\d{4})")[0], errors="coerce")
        cost_raw = df_raw[cost_col].astype(str)
        cost_usd = df_raw[cost_col].apply(self._parse_currency)

        df = pd.DataFrame({
            "rank": rank_s,
            "title": title_s,
            "release_year": year_s,
            "cost_est_millions_raw": cost_raw,
            "cost_est_millions_usd": cost_usd,
        }).dropna(subset=["title"])

        print(f"[Wikipedia] Da thu thap {len(df):,} phim kinh phi dat do nhat.")
        return df

    # Thu thập bảng xếp hạng 100 phim vĩ đại nhất của Viện Phim Mỹ (AFI 100) từ Wikipedia.
    def fetch_wikipedia_afi_100(self) -> pd.DataFrame:
        """
        3. Danh sach 100 phim vi dai nhat cua Vien Phim My (AFI's 100 Years...100 Movies).
        Nguon: https://en.wikipedia.org/wiki/AFI%27s_100_Years...100_Movies_(10th_Anniversary_Edition)
        """
        print("[Wikipedia] Thu thap Danh sach 100 phim vi dai nhat Vien Phim My (AFI)...")
        headers = {"User-Agent": self.WIKIPEDIA_USER_AGENT}
        resp = requests.get(self.WIKI_AFI_100_URL, headers=headers, timeout=25)
        resp.raise_for_status()

        tables = pd.read_html(BytesIO(resp.content))
        df_raw = tables[1].copy()

        title_col = [c for c in df_raw.columns if "10th" in str(c).lower() or "film" in str(c).lower() or "title" in str(c).lower()][0]
        rank_s = pd.to_numeric(df_raw["Rank"].astype(str).str.extract(r"(\d+)")[0], errors="coerce")
        title_s = df_raw[title_col].apply(self._clean_wiki_text)
        director_s = df_raw["Director"].apply(self._clean_wiki_text) if "Director" in df_raw.columns else None
        year_s = pd.to_numeric(df_raw["Year"].astype(str).str.extract(r"(\d{4})")[0], errors="coerce")
        prod_s = df_raw["Production companies"].apply(self._clean_wiki_text) if "Production companies" in df_raw.columns else None
        change_s = df_raw["Change from 1998"].astype(str) if "Change from 1998" in df_raw.columns else None

        df = pd.DataFrame({
            "rank": rank_s,
            "title": title_s,
            "director": director_s,
            "release_year": year_s,
            "production_companies": prod_s,
            "change_from_1998": change_s,
        }).dropna(subset=["title"])

        print(f"[Wikipedia] Da thu thap {len(df):,} phim vi dai nhat AFI.")
        return df

    # Phân tích cấu trúc HTML bảng lồng nhau trên Wikipedia để trích xuất danh sách thương hiệu điện ảnh và từng phim trực thuộc.
    def fetch_wikipedia_franchises(self) -> Dict[str, pd.DataFrame]:
        """
        4. Danh sach cac thuong hieu phim lon va danh sach phim theo tung thuong hieu.
        Nguon: https://en.wikipedia.org/wiki/List_of_highest-grossing_franchises_and_film_series
        """
        print("[Wikipedia] Thu thap Danh sach thuong hieu phim lon (Franchises & Film Series)...")
        headers = {"User-Agent": self.WIKIPEDIA_USER_AGENT}
        resp = requests.get(self.WIKI_FRANCHISES_URL, headers=headers, timeout=25)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        wikitables = soup.find_all("table", {"class": "wikitable"})
        if len(wikitables) < 5:
            print("[WARN] Khong tim thay bang franchises tren Wikipedia.")
            return {
                "bronze_raw_wikipedia_franchises": pd.DataFrame(),
                "bronze_raw_wikipedia_franchise_movies": pd.DataFrame(),
            }

        outer = wikitables[4].find_parent("table")
        tbody = outer.find("tbody") if outer else None
        trs = tbody.find_all("tr", recursive=False) if tbody else []

        franchises = []
        franchise_movies = []

        for idx, tr in enumerate(trs[1:], start=1):
            sub_tables = tr.find_all("table")
            if not sub_tables:
                continue
            summary_cells = [c.get_text(strip=True) for c in sub_tables[0].find_all(["th", "td"])]
            if len(summary_cells) >= 5:
                rank_m = re.search(r"\d+", summary_cells[0])
                f_rank = int(rank_m.group()) if rank_m else idx
                f_name = self._clean_wiki_text(summary_cells[1])
                if f_name.endswith("S") and not f_name.endswith("US"):
                    f_name = f_name[:-1].strip()

                f_total_gross = summary_cells[2]
                num_m = re.search(r"\d+", summary_cells[3])
                f_num_films = int(num_m.group()) if num_m else None
                f_avg_gross = summary_cells[4]
                f_top_film = self._clean_wiki_text(summary_cells[5]) if len(summary_cells) > 5 else ""

                franchises.append({
                    "franchise_rank": f_rank,
                    "franchise_name": f_name,
                    "total_worldwide_gross": f_total_gross,
                    "total_worldwide_gross_usd": self._parse_currency(f_total_gross),
                    "num_films": f_num_films,
                    "average_film_gross": f_avg_gross,
                    "highest_grossing_film": f_top_film,
                })

                for sub_tr in tr.find_all("tr"):
                    cells = [c.get_text(strip=True) for c in sub_tr.find_all(["td", "th"])]
                    if len(cells) >= 3 and cells[0].isdigit() and "$" in cells[2]:
                        m = re.search(r"^(.*?)\s*\((\d{4})\)", cells[1])
                        if m:
                            m_title = self._clean_wiki_text(m.group(1))
                            m_year = int(m.group(2))
                            m_gross = cells[2]
                            franchise_movies.append({
                                "franchise_name": f_name,
                                "movie_rank_in_franchise": int(cells[0]),
                                "title": m_title,
                                "release_year": m_year,
                                "worldwide_gross": m_gross,
                                "worldwide_gross_usd": self._parse_currency(m_gross),
                            })

        df_f = pd.DataFrame(franchises)
        df_fm = pd.DataFrame(franchise_movies)
        print(f"[Wikipedia] Da thu thap {len(df_f):,} thuong hieu lon va {len(df_fm):,} phim thuoc cac thuong hieu.")

        return {
            "bronze_raw_wikipedia_franchises": df_f,
            "bronze_raw_wikipedia_franchise_movies": df_fm,
        }

    # Thu thập danh sách các bộ phim đoạt giải Oscar cùng số giải thắng và đề cử từ Wikipedia.
    def fetch_wikipedia_oscars(self) -> pd.DataFrame:
        """
        5. Danh sach phim doat giai Oscar (List of Academy Award-winning films).
        Nguon: https://en.wikipedia.org/wiki/List_of_Academy_Award-winning_films
        """
        print("[Wikipedia] Thu thap Danh sach phim doat giai Oscar (Academy Awards)...")
        headers = {"User-Agent": self.WIKIPEDIA_USER_AGENT}
        resp = requests.get(self.WIKI_OSCARS_URL, headers=headers, timeout=25)
        resp.raise_for_status()

        tables = pd.read_html(BytesIO(resp.content))
        df_raw = tables[0].copy()

        title_s = df_raw["Film"].apply(self._clean_wiki_text)
        year_s = pd.to_numeric(
            df_raw["Year"].astype(str).str.extract(r"(\d{4})")[0],
            errors="coerce",
        )
        awards_s = pd.to_numeric(
            df_raw["Awards"].astype(str).str.extract(r"(\d+)")[0],
            errors="coerce",
        )
        noms_s = pd.to_numeric(
            df_raw["Nominations"].astype(str).str.extract(r"(\d+)")[0],
            errors="coerce",
        )

        df = pd.DataFrame({
            "title": title_s,
            "release_year": year_s,
            "awards": awards_s,
            "nominations": noms_s,
        }).dropna(subset=["title"])

        print(f"[Wikipedia] Da thu thap {len(df):,} phim doat giai Oscar.")
        return df

    # Thu thập bảng xếp hạng các phim hoạt hình có doanh thu cao nhất mọi thời đại từ Wikipedia.
    def fetch_wikipedia_animated(self) -> pd.DataFrame:
        """
        6. Danh sach phim hoat hinh co doanh thu cao nhat moi thoi dai (Top Highest-grossing animated films).
        Nguon: https://en.wikipedia.org/wiki/List_of_highest-grossing_animated_films
        """
        print("[Wikipedia] Thu thap Danh sach phim hoat hinh co doanh thu cao nhat...")
        headers = {"User-Agent": self.WIKIPEDIA_USER_AGENT}
        resp = requests.get(self.WIKI_ANIMATED_URL, headers=headers, timeout=25)
        resp.raise_for_status()

        tables = pd.read_html(BytesIO(resp.content))
        df_raw = tables[0].copy()

        rank_s = pd.to_numeric(
            df_raw["Rank"].astype(str).str.extract(r"(\d+)")[0],
            errors="coerce",
        )
        peak_s = (
            df_raw["Peak"].apply(self._clean_wiki_text)
            if "Peak" in df_raw.columns
            else None
        )
        title_s = df_raw["Title"].apply(self._clean_wiki_text)
        year_s = pd.to_numeric(
            df_raw["Year"].astype(str).str.extract(r"(\d{4})")[0],
            errors="coerce",
        )
        gross_raw = df_raw["Worldwide gross"].astype(str)
        gross_usd = gross_raw.apply(self._parse_currency)

        df = pd.DataFrame({
            "rank": rank_s,
            "peak": peak_s,
            "title": title_s,
            "worldwide_gross": gross_raw,
            "worldwide_gross_usd": gross_usd,
            "release_year": year_s,
        }).dropna(subset=["title"])

        print(f"[Wikipedia] Da thu thap {len(df):,} phim hoat hinh doanh thu cao nhat.")
        return df

    # Gom kết quả thu thập từ tất cả 6 nguồn Wikipedia (7 bảng Bronze) với cơ chế bắt lỗi độc lập từng nguồn.
    def fetch_all_wikipedia_data(self) -> Dict[str, pd.DataFrame]:
        """Gom toan bo 6 danh muc (7 bang) Wikipedia thanh cac bang Bronze."""
        tables: Dict[str, pd.DataFrame] = {}
        try:
            tables["bronze_raw_wikipedia_highest_grossing"] = self.fetch_wikipedia_highest_grossing()
        except Exception as exc:
            print(f"[WARN] Loi lay Wikipedia Highest-grossing: {exc}")
            tables["bronze_raw_wikipedia_highest_grossing"] = pd.DataFrame()

        try:
            tables["bronze_raw_wikipedia_most_expensive"] = self.fetch_wikipedia_most_expensive()
        except Exception as exc:
            print(f"[WARN] Loi lay Wikipedia Most-expensive: {exc}")
            tables["bronze_raw_wikipedia_most_expensive"] = pd.DataFrame()

        try:
            tables["bronze_raw_wikipedia_afi_100"] = self.fetch_wikipedia_afi_100()
        except Exception as exc:
            print(f"[WARN] Loi lay Wikipedia AFI 100: {exc}")
            tables["bronze_raw_wikipedia_afi_100"] = pd.DataFrame()

        try:
            franchise_tables = self.fetch_wikipedia_franchises()
            tables.update(franchise_tables)
        except Exception as exc:
            print(f"[WARN] Loi lay Wikipedia Franchises: {exc}")
            tables["bronze_raw_wikipedia_franchises"] = pd.DataFrame()
            tables["bronze_raw_wikipedia_franchise_movies"] = pd.DataFrame()

        try:
            tables["bronze_raw_wikipedia_oscars"] = self.fetch_wikipedia_oscars()
        except Exception as exc:
            print(f"[WARN] Loi lay Wikipedia Oscars: {exc}")
            tables["bronze_raw_wikipedia_oscars"] = pd.DataFrame()

        try:
            tables["bronze_raw_wikipedia_animated"] = self.fetch_wikipedia_animated()
        except Exception as exc:
            print(f"[WARN] Loi lay Wikipedia Animated: {exc}")
            tables["bronze_raw_wikipedia_animated"] = pd.DataFrame()

        return tables

    # ------------------------------------------------------------------
    # 5. Kaggle Movies Dataset Ingestion (ashishkumarjayswal/movies-updated-data)
    # ------------------------------------------------------------------

    # Tải bộ dữ liệu phim Kaggle qua kagglehub (tự cài đặt nếu thiếu) và đọc tệp CSV sang DataFrame.
    def fetch_kaggle_movies_dataset(
        self,
        skip_if_exists: bool = False,
    ) -> pd.DataFrame:
        """
        Tu dong tai tap du lieu Movies tu Kaggle:
        Dataset: https://www.kaggle.com/datasets/ashishkumarjayswal/movies-updated-data
        Su dung kagglehub download dataset (khong can API key voi public dataset),
        doc file CSV va chuyen doi ve DataFrame san sang luu Parquet trong Bronze.
        """
        target_parquet = self.bronze_dir / f"{self.KAGGLE_BRONZE_TABLE}.parquet"
        if skip_if_exists and target_parquet.exists():
            print(f"[Kaggle] Phat hien file Parquet san co tai {target_parquet.name}. Bo qua download.")
            try:
                return pd.read_parquet(target_parquet)
            except Exception as exc:
                print(f"[Kaggle] Khong the doc file parquet san co ({exc}). Se tien hanh tai lai.")

        print(f"[Kaggle] Dang tai dataset '{self.KAGGLE_DATASET_HANDLE}' qua kagglehub...")
        try:
            import kagglehub
        except ImportError:
            print("[Kaggle] [CANH BAO] Thu vien 'kagglehub' chua duoc cai dat. Dang thu tu dong cai dat...")
            import subprocess
            try:
                subprocess.run([sys.executable, "-m", "pip", "install", "kagglehub"], check=True)
                import kagglehub
            except Exception as pip_err:
                print(f"[Kaggle] [LOI] Khong the cai dat kagglehub: {pip_err}")
                if target_parquet.exists():
                    print(f"[Kaggle] Su dung lai file parquet hien co tai {target_parquet.name}.")
                    return pd.read_parquet(target_parquet)
                return pd.DataFrame()

        try:
            dataset_dir = kagglehub.dataset_download(self.KAGGLE_DATASET_HANDLE)
            dataset_path = Path(dataset_dir)
            print(f"[Kaggle] Thu muc tai ve: {dataset_path}")

            csv_files = list(dataset_path.glob("*.csv"))
            if not csv_files:
                csv_files = list(dataset_path.rglob("*.csv"))

            if not csv_files:
                raise FileNotFoundError(f"Khong tim thay file .csv nao trong thu muc {dataset_path}")

            csv_file = csv_files[0]
            print(f"[Kaggle] Dang doc file CSV: {csv_file.name} ({csv_file.stat().st_size:,} bytes)...")

            try:
                df = pd.read_csv(csv_file, encoding="utf-8")
            except UnicodeDecodeError:
                df = pd.read_csv(csv_file, encoding="latin-1")

            print(f"[Kaggle] Da doc thanh cong {len(df):,} dong va {len(df.columns)} cot tu CSV.")
            return df
        except Exception as exc:
            print(f"[Kaggle] [LOI] Khong the tai dataset tu Kaggle: {exc}")
            if target_parquet.exists():
                print(f"[Kaggle] Su dung lai file parquet hien co tai {target_parquet.name}.")
                try:
                    return pd.read_parquet(target_parquet)
                except Exception:
                    pass
            return pd.DataFrame()

    # ------------------------------------------------------------------
    # Save
    # ------------------------------------------------------------------

    # Gắn siêu dữ liệu _ingested_at, _source_file và ghi từng DataFrame xuống tầng Bronze dạng Parquet nén Snappy.
    def save_to_bronze(
        self,
        tables: Dict[str, pd.DataFrame],
    ) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()

        for table_name, df in tables.items():
            if df is None or df.empty:
                print(f"[SKIP] {table_name}: khong co du lieu")
                continue

            df_to_save = df.copy()
            df_to_save["_ingested_at"] = now_iso
            df_to_save["_source_file"] = f"{table_name}.parquet"

            target_path = self.bronze_dir / f"{table_name}.parquet"

            df_to_save.to_parquet(
                target_path,
                engine="pyarrow",
                compression="snappy",
                index=False,
            )

            print(
                f"[OK] Bronze: {target_path.name} "
                f"({len(df_to_save):,} records)"
            )

    # ------------------------------------------------------------------
    # Full pipeline
    # ------------------------------------------------------------------

    # [P01-INGESTION-BRONZE] Điều phối thu nạp 6 nguồn thực tế (TMDB, OMDb, MovieLens 32M, Wikipedia, Kaggle) vào 20 bảng Bronze Parquet
    # Chạy kiểm tra điều kiện tiên quyết và thực thi lần lượt toàn bộ 7 bước thu nạp dữ liệu vào tầng Bronze.
    def run_full_bronze_ingestion(
        self,
        max_pages: int = 500,
        details_limit: Optional[int] = 50000,
        use_omdb: bool = True,
        omdb_limit: int = 1000,
        use_movielens: bool = True,
        ratings_limit: Optional[int] = None,
        use_wikipedia: bool = True,
        use_kaggle: bool = True,
        target_movies: Optional[int] = None,
        skip_movielens_if_exists: bool = False,
        skip_kaggle_if_exists: bool = False,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
        pages_per_year: Optional[int] = None,
    ) -> Dict[str, pd.DataFrame]:

        # Chay Pre-flight check
        is_ready = self.preflight_check(
            use_omdb=use_omdb,
            use_movielens=use_movielens,
            use_wikipedia=use_wikipedia,
            use_kaggle=use_kaggle,
        )
        if not is_ready:
            print("\n[DUNG PIPELINE] Vui long xu ly cac loi trong Pre-flight Check truoc khi tiep tuc.")
            sys.exit(1)

        print("\n" + "=" * 78)
        print("BAT DAU MOVIE LAKEHOUSE - BRONZE INGESTION PIPELINE")
        print("=" * 78)

        # 1. TMDB genres
        print("\n[BUOC 1/7] Thu thap TMDB Genres...")
        genres = self.fetch_tmdb_genres()

        # 2. TMDB movie listing
        print(f"\n[BUOC 2/7] Thu thap TMDB Discover Movies (max_pages={max_pages})...")
        movies = self.fetch_tmdb_movies(
            max_pages=max_pages,
            target_movies=target_movies or details_limit,
            start_year=start_year,
            end_year=end_year,
            pages_per_year=pages_per_year,
        )
        print(f"[TMDB] Tong so phim thu thap duoc: {len(movies):,}")

        # 3. TMDB details / credits / external IDs
        print(f"\n[BUOC 3/7] Lam giau TMDB Details/Credits/External IDs (limit={details_limit})...")
        detail_tables = self.enrich_tmdb_details(
            movies,
            details_limit=details_limit,
        )

        # 4. Optional OMDb
        omdb = pd.DataFrame()
        if use_omdb:
            print(f"\n[BUOC 4/7] Thu thap OMDb Data (limit={omdb_limit})...")
            omdb = self.fetch_omdb_data(
                movies,
                external_ids=detail_tables.get("bronze_raw_tmdb_external_ids"),
                omdb_limit=omdb_limit,
            )
        else:
            print("\n[BUOC 4/7] Bo qua OMDb (--no-omdb).")

        # 5. Optional MovieLens 32M
        movielens_tables: Dict[str, pd.DataFrame] = {}
        if use_movielens:
            print(f"\n[BUOC 5/7] Thu thap MovieLens 32M Dataset (ratings_limit={ratings_limit})...")
            movielens_tables = self.fetch_movielens_32m(
                ratings_limit=ratings_limit,
                skip_if_exists=skip_movielens_if_exists,
            )
        else:
            print("\n[BUOC 5/7] Bo qua MovieLens (--no-movielens).")

        # 6. Optional Wikipedia Benchmarks & Franchises & Awards
        wiki_tables: Dict[str, pd.DataFrame] = {}
        if use_wikipedia:
            print("\n[BUOC 6/7] Thu thap Wikipedia Movie Benchmarks, Franchises & Oscars...")
            wiki_tables = self.fetch_all_wikipedia_data()
        else:
            print("\n[BUOC 6/7] Bo qua Wikipedia (--no-wikipedia).")

        # 7. Optional Kaggle Movies Dataset
        kaggle_df = pd.DataFrame()
        if use_kaggle:
            print(f"\n[BUOC 7/7] Thu thap Kaggle Movies Dataset ({self.KAGGLE_DATASET_HANDLE})...")
            kaggle_df = self.fetch_kaggle_movies_dataset(
                skip_if_exists=skip_kaggle_if_exists
            )
        else:
            print("\n[BUOC 7/7] Bo qua Kaggle dataset (--no-kaggle).")

        tables = {
            "bronze_raw_tmdb_movies": movies,
            "bronze_raw_tmdb_genres": genres,
            **detail_tables,
            "bronze_raw_omdb_movies": omdb,
            **movielens_tables,
            **wiki_tables,
            self.KAGGLE_BRONZE_TABLE: kaggle_df,
        }

        print("\n[LUU TRU] Ghi cac bang vao tang Bronze Parquet (Snappy)...")
        self.save_to_bronze(tables)

        print("\n" + "=" * 78)
        print("[OK] HOAN TAT BRONZE INGESTION THANH CONG!")
        print("=" * 78)

        return tables


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------

# Khai báo và phân tích các tham số dòng lệnh CLI điều khiển đường ống thu nạp tầng Bronze.
def parse_args():
    parser = argparse.ArgumentParser(
        description="Movie Lakehouse Bronze Ingestion with Pre-flight Safeguards"
    )

    parser.add_argument(
        "--pages",
        type=int,
        default=500,
        help="So page Discover TMDB. Ban test: 5. Ban chinh: 500.",
    )

    parser.add_argument(
        "--details-limit",
        type=int,
        default=50000,
        help="So phim toi da lay details/credits/external IDs. Dung -1 de lay toan bo.",
    )

    parser.add_argument(
        "--omdb-limit",
        type=int,
        default=1000,
        help="So phim toi da goi OMDb (Free tier: max 1,000/ngay).",
    )

    parser.add_argument(
        "--ratings-limit",
        type=int,
        default=-1,
        help="So ratings MovieLens toi da. Dung -1 de lay toan bo 32M.",
    )

    parser.add_argument(
        "--no-omdb",
        action="store_true",
        help="Khong lay OMDb.",
    )

    parser.add_argument(
        "--no-movielens",
        action="store_true",
        help="Khong lay MovieLens.",
    )

    parser.add_argument(
        "--no-wikipedia",
        action="store_true",
        help="Khong lay du lieu tu Wikipedia.",
    )

    parser.add_argument(
        "--skip-movielens-if-exists",
        action="store_true",
        help="Bo qua MovieLens neu da co file Parquet san trong Bronze.",
    )

    parser.add_argument(
        "--no-kaggle",
        action="store_true",
        help="Khong lay Kaggle Movies Dataset.",
    )

    parser.add_argument(
        "--skip-kaggle-if-exists",
        action="store_true",
        help="Bo qua Kaggle neu da co file Parquet san trong Bronze.",
    )

    parser.add_argument(
        "--only-kaggle",
        action="store_true",
        help="Chi thu thap va chuyen doi Kaggle Movies Dataset thanh Parquet roi luu vao Bronze.",
    )

    parser.add_argument(
        "--only-wikipedia",
        action="store_true",
        help="Chi thu thap cac bang Wikipedia (Highest-grossing, Expensive, AFI 100, Franchises, Oscars, Animated) vao Bronze.",
    )

    parser.add_argument(
        "--tmdb-token",
        type=str,
        default=None,
        help="TMDB API Bearer Token (neu khong dung .env).",
    )

    parser.add_argument(
        "--omdb-api-key",
        type=str,
        default=None,
        help="OMDb API Key (neu khong dung .env).",
    )

    parser.add_argument(
        "--crawl-movielens-tmdb",
        action="store_true",
        help="Thuc hien Goi 1: Cao metadata TMDB cho MovieLens cohort de lap khoang trong 1995-2023.",
    )

    parser.add_argument(
        "--movielens-top-n",
        type=int,
        default=5000,
        help="So luong phim MovieLens uu tien cao metadata TMDB (mac dinh: 5000).",
    )

    parser.add_argument(
        "--movielens-min-ratings",
        type=int,
        default=50,
        help="So luong ratings toi thieu de lay phim MovieLens (mac dinh: 50).",
    )

    parser.add_argument(
        "--start-year",
        type=int,
        default=None,
        help="Nam bat dau cho Discover TMDB (vi du: 2025).",
    )

    parser.add_argument(
        "--end-year",
        type=int,
        default=None,
        help="Nam ket thuc cho Discover TMDB (vi du: 1995).",
    )

    parser.add_argument(
        "--pages-per-year",
        type=int,
        default=None,
        help="So trang Discover toi da cho moi nam (phan bo deu, tranh don vao 1 nam).",
    )

    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Khong resume, cao lai toan bo tu dau.",
    )

    parser.add_argument(
        "--checkpoint-interval",
        type=int,
        default=500,
        help="So phim moi lan tu dong luu checkpoint Bronze (mac dinh: 500).",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Chi kiem tra dieu kien ket noi (Pre-flight check) roi thoat, khong tai du lieu.",
    )

    return parser.parse_args()


# Điểm vào chương trình CLI để chạy kiểm tra dry-run, thu nạp từng nguồn riêng lẻ hoặc chạy toàn bộ đường ống Bronze.
def main():
    args = parse_args()

    details_limit = (
        None if args.details_limit < 0 else args.details_limit
    )

    ratings_limit = (
        None if args.ratings_limit < 0 else args.ratings_limit
    )

    pipeline = MovieDataIngestionPipeline(
        tmdb_token=args.tmdb_token,
        omdb_api_key=args.omdb_api_key,
        resume=not args.no_resume,
        checkpoint_interval=args.checkpoint_interval,
    )

    if args.dry_run:
        ready = pipeline.preflight_check(
            use_omdb=not args.no_omdb,
            use_movielens=not args.no_movielens,
            use_wikipedia=not args.no_wikipedia,
            use_kaggle=not args.no_kaggle,
        )
        sys.exit(0 if ready else 1)

    if args.crawl_movielens_tmdb:
        print(f"[Gói 1] Chay che do cao metadata TMDB cho MovieLens cohort (top_n={args.movielens_top_n})...")
        pipeline.crawl_tmdb_for_movielens_cohort(
            top_n=args.movielens_top_n,
            min_ratings=args.movielens_min_ratings,
            start_year=args.start_year,
            end_year=args.end_year,
        )
        sys.exit(0)

    if args.only_kaggle:
        print("[Kaggle] Chay che do chi thu thap Kaggle Movies Dataset...")
        df_kaggle = pipeline.fetch_kaggle_movies_dataset(
            skip_if_exists=args.skip_kaggle_if_exists
        )
        if not df_kaggle.empty:
            pipeline.save_to_bronze({pipeline.KAGGLE_BRONZE_TABLE: df_kaggle})
            print("[OK] Hoan tat thu thap va chuyen doi Kaggle Movies Dataset sang Bronze Parquet thanh cong!")
        else:
            print("[LOI] Khong the thu thap du lieu Kaggle.")
            sys.exit(1)
        sys.exit(0)

    if args.only_wikipedia:
        print("[Wikipedia] Chay che do chi thu thap du lieu tu Wikipedia...")
        wiki_tables = pipeline.fetch_all_wikipedia_data()
        if wiki_tables:
            pipeline.save_to_bronze(wiki_tables)
            print("[OK] Hoan tat thu thap toan bo cac bang Wikipedia vao Bronze Parquet thanh cong!")
        else:
            print("[LOI] Khong the thu thap du lieu Wikipedia.")
            sys.exit(1)
        sys.exit(0)

    pipeline.run_full_bronze_ingestion(
        max_pages=args.pages,
        details_limit=details_limit,
        use_omdb=not args.no_omdb,
        omdb_limit=args.omdb_limit,
        use_movielens=not args.no_movielens,
        ratings_limit=ratings_limit,
        use_wikipedia=not args.no_wikipedia,
        use_kaggle=not args.no_kaggle,
        skip_movielens_if_exists=args.skip_movielens_if_exists,
        skip_kaggle_if_exists=args.skip_kaggle_if_exists,
        start_year=args.start_year,
        end_year=args.end_year,
        pages_per_year=args.pages_per_year,
    )


# Backward compatibility
BronzeBookIngestionPipeline = MovieDataIngestionPipeline


if __name__ == "__main__":
    main()