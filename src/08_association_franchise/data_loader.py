"""
Data Loader for Module 08: Co-Watching Mining, Animated Trends & Franchise Dynamics
Extracts user co-watching baskets and rating sessions from DuckDB Lakehouse.
"""
from collections import Counter
from typing import Dict, List, Optional, Set, Tuple
import duckdb
import pandas as pd
from mlxtend.preprocessing import TransactionEncoder

from .config import (
    FACT_RATINGS_PATH,
    DIM_MOVIE_PATH,
    ensure_p02_feature_store,
)
from .franchise_resolver import resolve_franchise_movies


def load_movie_metadata(con: Optional[duckdb.DuckDBPyConnection] = None) -> Dict[int, Dict]:
    """
    Load title, release_year, collection_name, and franchise_name for all movie_keys.
    """
    close_con = False
    if con is None:
        con = duckdb.connect()
        close_con = True
    try:
        df_dim = con.execute(f"""
            SELECT 
                movie_key, 
                title, 
                release_year, 
                collection_id, 
                collection_name
            FROM '{DIM_MOVIE_PATH}'
            WHERE movie_key IS NOT NULL
        """).df()

        # Get franchise mappings
        df_fran = resolve_franchise_movies(con)
        fran_map = {}
        for _, r in df_fran[df_fran["movie_key"].notna()].iterrows():
            fran_map[int(r["movie_key"])] = r["franchise_name"]

        meta: Dict[int, Dict] = {}
        for _, r in df_dim.iterrows():
            k = int(r["movie_key"])
            meta[k] = {
                "movie_key": k,
                "title": r["title"] or f"Movie {k}",
                "release_year": int(r["release_year"]) if pd.notna(r["release_year"]) else None,
                "collection_name": r["collection_name"] if pd.notna(r["collection_name"]) else None,
                "franchise_name": fran_map.get(k),
            }
        return meta
    finally:
        if close_con:
            con.close()


def extract_user_liked_baskets(
    con: Optional[duckdb.DuckDBPyConnection] = None,
    min_rating: float = 4.0,
    min_basket_size: int = 5,
    max_basket_size: int = 300,
    user_limit: int = 25000,
    target_movie_keys: Optional[Set[int]] = None,
    min_item_frequency: int = 50,
) -> Tuple[List[List[int]], Dict[int, Dict]]:
    """
    Extract user liked baskets (rating >= min_rating) from Gold Lakehouse.
    Filters user activity (min_basket_size <= |B_u| <= max_basket_size) to remove bots/lurkers.
    """
    close_con = False
    if con is None:
        con = duckdb.connect()
        close_con = True

    try:
        movie_meta = load_movie_metadata(con)

        # Build DuckDB query
        target_filter = ""
        if target_movie_keys:
            target_list_str = ",".join(str(k) for k in target_movie_keys)
            target_filter = f"AND movie_key IN ({target_list_str})"

        q = f"""
        WITH eligible_users AS (
            SELECT user_key
            FROM '{FACT_RATINGS_PATH}'
            WHERE rating >= {min_rating} AND movie_key IS NOT NULL {target_filter}
            GROUP BY user_key
            HAVING COUNT(*) >= {min_basket_size} AND COUNT(*) <= {max_basket_size}
            LIMIT {user_limit}
        ),
        user_ratings AS (
            SELECT r.user_key, r.movie_key
            FROM '{FACT_RATINGS_PATH}' r
            JOIN eligible_users u ON r.user_key = u.user_key
            WHERE r.rating >= {min_rating} AND r.movie_key IS NOT NULL {target_filter}
        )
        SELECT user_key, list(movie_key) AS items
        FROM user_ratings
        GROUP BY user_key
        HAVING len(items) >= 2
        """
        df_baskets = con.execute(q).df()
        raw_baskets = df_baskets["items"].tolist()

        # Clean nulls
        clean_baskets = [[int(x) for x in b if x is not None] for b in raw_baskets]

        # Filter infrequent items if min_item_frequency > 0
        if min_item_frequency > 1:
            counts = Counter()
            for b in clean_baskets:
                counts.update(b)
            frequent_keys = {k for k, c in counts.items() if c >= min_item_frequency}
            clean_baskets = [[k for k in b if k in frequent_keys] for b in clean_baskets]
            clean_baskets = [b for b in clean_baskets if len(b) >= 2]

        return clean_baskets, movie_meta
    finally:
        if close_con:
            con.close()


def extract_session_cowatch_baskets(
    con: Optional[duckdb.DuckDBPyConnection] = None,
    min_rating: float = 4.0,
    session_window_days: int = 30,
    user_limit: int = 15000,
    target_movie_keys: Optional[Set[int]] = None,
) -> Tuple[List[List[int]], Dict[int, Dict]]:
    """
    Extract temporal co-watching sessions (user rated multiple films in the same time window).
    """
    close_con = False
    if con is None:
        con = duckdb.connect()
        close_con = True

    try:
        movie_meta = load_movie_metadata(con)
        target_filter = ""
        if target_movie_keys:
            target_list_str = ",".join(str(k) for k in target_movie_keys)
            target_filter = f"AND movie_key IN ({target_list_str})"

        window_seconds = session_window_days * 86400

        q = f"""
        WITH eligible_users AS (
            SELECT user_key
            FROM '{FACT_RATINGS_PATH}'
            WHERE rating >= {min_rating} AND movie_key IS NOT NULL {target_filter}
            GROUP BY user_key
            HAVING COUNT(*) >= 5 AND COUNT(*) <= 300
            LIMIT {user_limit}
        ),
        user_sessions AS (
            SELECT 
                r.user_key,
                CAST(FLOOR(r.rating_timestamp / {window_seconds}) AS BIGINT) AS session_bucket,
                r.movie_key
            FROM '{FACT_RATINGS_PATH}' r
            JOIN eligible_users u ON r.user_key = u.user_key
            WHERE r.rating >= {min_rating} AND r.movie_key IS NOT NULL {target_filter}
        )
        SELECT 
            user_key, 
            session_bucket, 
            list(DISTINCT movie_key) AS items
        FROM user_sessions
        GROUP BY user_key, session_bucket
        HAVING len(items) >= 2
        """
        df_sessions = con.execute(q).df()
        raw_baskets = df_sessions["items"].tolist()
        clean_baskets = [[int(x) for x in b if x is not None] for b in raw_baskets]
        return clean_baskets, movie_meta
    finally:
        if close_con:
            con.close()


def baskets_to_binary_matrix(baskets: List[List[int]]) -> pd.DataFrame:
    """
    Encode baskets of movie_keys into a boolean DataFrame for FP-Growth & Apriori.
    Column names are formatted as strings ('<movie_key>') for mlxtend compatibility.
    """
    str_baskets = [[str(k) for k in b] for b in baskets]
    te = TransactionEncoder()
    te_ary = te.fit(str_baskets).transform(str_baskets)
    df_bool = pd.DataFrame(te_ary, columns=[str(c) for c in te.columns_])
    return df_bool


if __name__ == "__main__":
    print("Testing data_loader...")
    baskets, meta = extract_user_liked_baskets(user_limit=5000, min_item_frequency=30)
    print(f"Extracted {len(baskets)} user baskets, metadata loaded for {len(meta)} movies.")
    df_binary = baskets_to_binary_matrix(baskets)
    print(f"Binary matrix shape: {df_binary.shape}")
