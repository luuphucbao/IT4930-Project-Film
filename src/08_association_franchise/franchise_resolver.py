"""
Franchise and Benchmark Movie Resolver
Matches Wikipedia Franchise & Animated Benchmark movies to Gold Lakehouse movie_key,
and fixes chronological installment order (k=1..K) vs Wikipedia's gross rank.
"""
import re
import unicodedata
from typing import Dict, Optional, Tuple
import duckdb
import pandas as pd

from .config import (
    SILVER_FRANCHISE_PATH,
    SILVER_FRANCHISE_MOVIE_PATH,
    SILVER_BENCHMARKS_PATH,
    BRONZE_ANIMATED_PATH,
    DIM_MOVIE_PATH,
    DIM_FRANCHISE_PATH,
    adjust_inflation,
    ensure_p02_feature_store,
)


def normalize_title(s: Optional[str]) -> str:
    """Normalize title for fuzzy & exact matching across datasets."""
    if not s or pd.isna(s):
        return ""
    s = unicodedata.normalize("NFKC", str(s))
    # Strip year suffix like (1977) from MovieLens / Gold title
    s = re.sub(r"\s*\(\d{4}\)\s*$", "", s)
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


# Known franchise subtitles mapping to full canonical movie titles
FRANCHISE_SPECIAL_ALIASES = {
    "V – The Empire Strikes Back": "The Empire Strikes Back",
    "VI – Return of the Jedi": "Return of the Jedi",
    "I – The Phantom Menace": "Star Wars: Episode I - The Phantom Menace",
    "II – Attack of the Clones": "Star Wars: Episode II - Attack of the Clones",
    "III – Revenge of the Sith": "Star Wars: Episode III - Revenge of the Sith",
    "VII – The Force Awakens": "Star Wars: The Force Awakens",
    "VIII – The Last Jedi": "Star Wars: The Last Jedi",
    "IX – The Rise of Skywalker": "Star Wars: The Rise of Skywalker",
    "Philosopher's Stone": "Harry Potter and the Sorcerer's Stone",
    "Chamber of Secrets": "Harry Potter and the Chamber of Secrets",
    "Prisoner of Azkaban": "Harry Potter and the Prisoner of Azkaban",
    "Goblet of Fire": "Harry Potter and the Goblet of Fire",
    "Order of the Phoenix": "Harry Potter and the Order of the Phoenix",
    "Half-Blood Prince": "Harry Potter and the Half-Blood Prince",
    "Deathly Hallows – Part 1": "Harry Potter and the Deathly Hallows: Part 1",
    "Deathly Hallows – Part 2": "Harry Potter and the Deathly Hallows: Part 2",
    "Where to Find Them": "Fantastic Beasts and Where to Find Them",
    "The Crimes of Grindelwald": "Fantastic Beasts: The Crimes of Grindelwald",
    "The Secrets of Dumbledore": "Fantastic Beasts: The Secrets of Dumbledore",
    "Rise of the Beasts": "Transformers: Rise of the Beasts",
    "Breaking Dawn – Part 2": "The Twilight Saga: Breaking Dawn - Part 2",
    "Breaking Dawn – Part 1": "The Twilight Saga: Breaking Dawn - Part 1",
    "Eclipse": "The Twilight Saga: Eclipse",
    "New Moon": "The Twilight Saga: New Moon",
    "Tokyo Drift": "The Fast and the Furious: Tokyo Drift",
    "Dominion": "Jurassic World Dominion",
    "An Unexpected Journey": "The Hobbit: An Unexpected Journey",
    "The Desolation of Smaug": "The Hobbit: The Desolation of Smaug",
    "The Battle of the Five Armies": "The Hobbit: The Battle of the Five Armies",
    "The Fellowship of the Ring": "The Lord of the Rings: The Fellowship of the Ring",
    "The Two Towers": "The Lord of the Rings: The Two Towers",
    "The Return of the King": "The Lord of the Rings: The Return of the King",
    "On Stranger Tides": "Pirates of the Caribbean: On Stranger Tides",
    "Dead Men Tell No Tales": "Pirates of the Caribbean: Dead Men Tell No Tales",
    "Ghost Protocol": "Mission: Impossible - Ghost Protocol",
    "Rogue Nation": "Mission: Impossible - Rogue Nation",
    "Fallout": "Mission: Impossible - Fallout",
    "Dead Reckoning Part One": "Mission: Impossible - Dead Reckoning Part One",
}


def resolve_franchise_movies(con: Optional[duckdb.DuckDBPyConnection] = None) -> pd.DataFrame:
    """
    Resolve 217 franchise movies from Wikipedia into Gold movie_keys.
    Computes strict chronological installment_number (k=1..K) while retaining
    gross_rank_in_franchise from Wikipedia.
    """
    close_con = False
    if con is None:
        con = duckdb.connect()
        close_con = True

    try:
        # 1. Load Wikipedia franchise movies
        df_wiki = con.execute(f"""
            SELECT 
                franchise_name, 
                tmdb_id, 
                title_source, 
                release_year, 
                worldwide_gross_usd, 
                movie_rank_in_franchise AS gross_rank_in_franchise
            FROM '{SILVER_FRANCHISE_MOVIE_PATH}'
        """).df()

        # Sort chronologically to get true installment order
        df_wiki = df_wiki.sort_values(by=["franchise_name", "release_year", "title_source"]).reset_index(drop=True)
        df_wiki["installment_number"] = df_wiki.groupby("franchise_name").cumcount() + 1

        # 2. Load Gold dim_movie
        df_dim = con.execute(f"""
            SELECT 
                movie_key, 
                title, 
                release_year, 
                collection_id, 
                collection_name
            FROM '{DIM_MOVIE_PATH}'
        """).df()
        df_dim["norm_title"] = df_dim["title"].apply(normalize_title)

        # 3. Load P02 trusted mapping
        p02_info = ensure_p02_feature_store()
        trusted_map: Dict[Tuple[int, str], str] = {}
        if p02_info["trusted_franchise_path"] and p02_info["trusted_franchise_path"].exists():
            df_trusted = con.execute(f"SELECT movie_key, franchise_name FROM '{p02_info['trusted_franchise_path']}'").df()
            for _, r in df_trusted.iterrows():
                trusted_map[(int(r["movie_key"]), str(r["franchise_name"]))] = "p02_trusted_exact"

        # Multi-tier resolver
        resolved_rows = []
        df_wiki["norm_title"] = df_wiki["title_source"].apply(normalize_title)

        for _, r in df_wiki.iterrows():
            f_name = r["franchise_name"]
            t_src = r["title_source"]
            y_src = r["release_year"]
            tmdb_id = r["tmdb_id"]
            nt_src = r["norm_title"]

            matched_key = None
            matched_title = None
            match_tier = "unresolved"

            # Check P02 trusted mapping if tmdb_id exists
            if pd.notna(tmdb_id):
                key_int = int(tmdb_id)
                if (key_int, f_name) in trusted_map:
                    dim_hit = df_dim[df_dim["movie_key"] == key_int]
                    if not dim_hit.empty:
                        matched_key = key_int
                        matched_title = dim_hit.iloc[0]["title"]
                        match_tier = "p02_trusted_exact"

            # Tier 1: Exact tmdb_id == movie_key in dim_movie
            if matched_key is None and pd.notna(tmdb_id):
                dim_hit = df_dim[df_dim["movie_key"] == int(tmdb_id)]
                if not dim_hit.empty:
                    matched_key = int(tmdb_id)
                    matched_title = dim_hit.iloc[0]["title"]
                    match_tier = "tmdb_exact"

            # Tier 2a: Exact normalized title + year constraint (|Δyear| <= 1)
            if matched_key is None:
                cands = df_dim[(df_dim["norm_title"] == nt_src) & (abs(df_dim["release_year"] - y_src) <= 1)]
                if not cands.empty:
                    matched_key = int(cands.iloc[0]["movie_key"])
                    matched_title = cands.iloc[0]["title"]
                    match_tier = "norm_title_year"

            # Tier 2b: Known franchise subtitle alias
            if matched_key is None and t_src in FRANCHISE_SPECIAL_ALIASES:
                alias_norm = normalize_title(FRANCHISE_SPECIAL_ALIASES[t_src])
                cands = df_dim[(df_dim["norm_title"] == alias_norm) | (df_dim["norm_title"].str.contains(alias_norm, regex=False))]
                if not cands.empty:
                    matched_key = int(cands.iloc[0]["movie_key"])
                    matched_title = cands.iloc[0]["title"]
                    match_tier = "franchise_alias"

            # Tier 2c: Prefix with franchise_name (e.g., 'Mission: Impossible ' + 'Ghost Protocol')
            if matched_key is None:
                prefixed_norm = normalize_title(f"{f_name} {t_src}")
                cands = df_dim[(df_dim["norm_title"] == prefixed_norm) & (abs(df_dim["release_year"] - y_src) <= 1)]
                if not cands.empty:
                    matched_key = int(cands.iloc[0]["movie_key"])
                    matched_title = cands.iloc[0]["title"]
                    match_tier = "prefixed_title"

            # Tier 2d: Substring containment with length >= 4 and year constraint
            if matched_key is None and len(nt_src) >= 4:
                cands = df_dim[(abs(df_dim["release_year"] - y_src) <= 1) & (df_dim["norm_title"].str.contains(nt_src, regex=False))]
                if not cands.empty:
                    matched_key = int(cands.iloc[0]["movie_key"])
                    matched_title = cands.iloc[0]["title"]
                    match_tier = "substring_match"

            # Calculate real gross adjusted for inflation
            real_gross = adjust_inflation(r["worldwide_gross_usd"], y_src)

            resolved_rows.append({
                "movie_key": matched_key,
                "franchise_name": f_name,
                "installment_number": int(r["installment_number"]),
                "gross_rank_in_franchise": int(r["gross_rank_in_franchise"]),
                "title_source": t_src,
                "title_matched": matched_title,
                "release_year": int(y_src) if pd.notna(y_src) else None,
                "worldwide_gross_usd": float(r["worldwide_gross_usd"]) if pd.notna(r["worldwide_gross_usd"]) else None,
                "worldwide_gross_real_usd": real_gross,
                "match_tier": match_tier,
            })

        df_resolved = pd.DataFrame(resolved_rows)
        return df_resolved
    finally:
        if close_con:
            con.close()


def resolve_animated_benchmarks(con: Optional[duckdb.DuckDBPyConnection] = None) -> pd.DataFrame:
    """
    Resolve 50 highest-grossing animated films from Wikipedia benchmarks
    and match them against Gold Lakehouse records.
    """
    close_con = False
    if con is None:
        con = duckdb.connect()
        close_con = True

    try:
        # Load from silver_wikipedia_benchmarks (benchmark_type = 'animated')
        df_bench = con.execute(f"""
            SELECT 
                rank, 
                tmdb_id, 
                title_source, 
                release_year, 
                benchmark_metric_usd AS worldwide_gross_usd
            FROM '{SILVER_BENCHMARKS_PATH}'
            WHERE benchmark_type = 'animated'
            ORDER BY rank ASC
        """).df()

        df_dim = con.execute(f"""
            SELECT 
                movie_key, 
                title, 
                release_year, 
                collection_name
            FROM '{DIM_MOVIE_PATH}'
        """).df()
        df_dim["norm_title"] = df_dim["title"].apply(normalize_title)

        resolved_rows = []
        for _, r in df_bench.iterrows():
            tmdb_id = r["tmdb_id"]
            y_src = r["release_year"]
            t_src = r["title_source"]
            nt_src = normalize_title(t_src)

            matched_key = None
            matched_title = None
            match_tier = "unresolved"

            # 1. tmdb_id == movie_key
            if pd.notna(tmdb_id):
                cands = df_dim[df_dim["movie_key"] == int(tmdb_id)]
                if not cands.empty:
                    matched_key = int(tmdb_id)
                    matched_title = cands.iloc[0]["title"]
                    match_tier = "tmdb_exact"

            # 2. norm_title match
            if matched_key is None:
                cands = df_dim[(df_dim["norm_title"] == nt_src) & (abs(df_dim["release_year"] - y_src) <= 1)]
                if not cands.empty:
                    matched_key = int(cands.iloc[0]["movie_key"])
                    matched_title = cands.iloc[0]["title"]
                    match_tier = "norm_title_year"

            # 3. substring match
            if matched_key is None and len(nt_src) >= 4:
                cands = df_dim[(abs(df_dim["release_year"] - y_src) <= 1) & (df_dim["norm_title"].str.contains(nt_src, regex=False))]
                if not cands.empty:
                    matched_key = int(cands.iloc[0]["movie_key"])
                    matched_title = cands.iloc[0]["title"]
                    match_tier = "substring_match"

            real_gross = adjust_inflation(r["worldwide_gross_usd"], y_src)

            resolved_rows.append({
                "animated_rank": int(r["rank"]),
                "movie_key": matched_key,
                "title_source": t_src,
                "title_matched": matched_title,
                "release_year": int(y_src) if pd.notna(y_src) else None,
                "worldwide_gross_usd": float(r["worldwide_gross_usd"]) if pd.notna(r["worldwide_gross_usd"]) else None,
                "worldwide_gross_real_usd": real_gross,
                "match_tier": match_tier,
            })

        return pd.DataFrame(resolved_rows)
    finally:
        if close_con:
            con.close()


def get_franchise_catalog(con: Optional[duckdb.DuckDBPyConnection] = None) -> pd.DataFrame:
    """Return catalog of top 20 franchises from dim_franchise."""
    close_con = False
    if con is None:
        con = duckdb.connect()
        close_con = True
    try:
        df = con.execute(f"""
            SELECT 
                franchise_key, 
                franchise_name, 
                franchise_rank, 
                total_worldwide_gross_usd, 
                num_films, 
                average_film_gross, 
                highest_grossing_film
            FROM '{DIM_FRANCHISE_PATH}'
            ORDER BY franchise_rank ASC
        """).df()
        return df
    finally:
        if close_con:
            con.close()
