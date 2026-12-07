# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/data_loader.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Nạp và lọc bảng đánh giá từ DuckDB để dựng ma trận giỏ giao dịch thưa (user × phim) và ánh xạ tiêu đề phim.
# ==============================================================================
"""Dựng tập giao dịch (1 user = 1 giao dịch gồm các phim user chấm >= 4.0) từ fact_movie_ratings."""
import duckdb, numpy as np, pandas as pd, scipy.sparse as sp

from .config import DIM_MOVIE_PATH

SQL = """
WITH high AS (
    SELECT user_key, movie_key FROM read_parquet(?)
    WHERE rating >= 4.0 AND movie_key IS NOT NULL),
items AS (SELECT movie_key FROM high GROUP BY 1 HAVING count(*) >= 1000),
h2 AS (SELECT h.* FROM high h JOIN items USING (movie_key)),
users AS (SELECT user_key FROM h2 GROUP BY 1 HAVING count(*) >= 5)
SELECT user_key, movie_key FROM h2 JOIN users USING (user_key)
"""

# Truy vấn DuckDB lọc các cặp (user, phim) có rating >= 4.0 và chuyển thành ma trận giỏ thưa.
def build_basket(ratings_path):
    con = duckdb.connect()
    con.execute("SET memory_limit = '4GB'")
    pairs = con.execute(SQL, [str(ratings_path)]).df()
    return basket_from_pairs(pairs)


# Chuyển bảng cặp (user_key, movie_key) thành DataFrame thưa boolean cho mlxtend và mảng danh sách user.
def basket_from_pairs(pairs, user_col="user_key", movie_col="movie_key"):
    """Bảng cặp (user, phim) -> (ma trận thưa user x phim cho mlxtend, mảng user)."""
    users, u_idx = np.unique(pairs[user_col], return_inverse=True)
    movies, m_idx = np.unique(pairs[movie_col], return_inverse=True)
    matrix = sp.csr_matrix((np.ones(len(pairs), dtype=bool), (u_idx, m_idx)),
                           shape=(len(users), len(movies)))
    # mlxtend báo lỗi nếu tên cột sparse là số nguyên -> đổi sang chuỗi
    basket = pd.DataFrame.sparse.from_spmatrix(matrix, columns=[str(k) for k in movies])
    return basket, users


# Chuyển ma trận giỏ thưa user × phim sang danh sách giao dịch dạng list các movie_key kiểu nguyên cho FPTree.
def basket_to_transactions(basket):
    """Ma trận thưa user x phim -> list các giao dịch, mỗi giao dịch là list movie_key (int).

    Dùng làm đầu vào cho FPTree. Tên cột của basket là chuỗi nên đổi ngược về int.
    """
    csr = basket.sparse.to_coo().tocsr()
    movie_keys = np.array([int(c) for c in basket.columns])
    return [movie_keys[csr.indices[csr.indptr[i]:csr.indptr[i + 1]]].tolist() for i in range(csr.shape[0])]


# Tra cứu bảng dim_movie để tạo từ điển ánh xạ movie_key sang chuỗi "Tên phim (năm)".
def movie_titles(keys):
    """{movie_key: "Tên phim (năm)"} cho các movie_key đưa vào, đọc từ dim_movie."""
    con = duckdb.connect()
    con.register("k", pd.DataFrame({"movie_key": sorted(set(int(k) for k in keys))}))
    df = con.execute("SELECT k.movie_key, m.title, m.release_year FROM k LEFT JOIN read_parquet(?) m "
                     "USING (movie_key)", [str(DIM_MOVIE_PATH)]).df()
    return {r.movie_key: f"{r.title} ({int(r.release_year)})" if pd.notna(r.release_year) else str(r.title)
            for r in df.itertuples()}
