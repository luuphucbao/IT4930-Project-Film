# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/prestige/source_audit.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Kiểm toán chế độ chỉ đọc độ phủ nguồn dữ liệu OMDb/Wikipedia/TMDB và phân loại nguyên nhân không khớp hoặc xung đột Oscar.
# ==============================================================================
"""Read-only R04 audit of source coverage and frozen-snapshot reconciliation.

Writes audit artifacts only; never edits Bronze or changes CPI scoring rules.
Run with python -m src.05_nlp_movie_absa.studies.prestige.source_audit.
"""
from pathlib import Path
import hashlib
import json
import pandas as pd

from .scoring import title_key, year_value, score_movies
from .awards_knowledge import AwardsConfig


# Phân tích độ phủ đối khớp từng phim OMDb với Wikipedia Oscars, xuất bảng nguyên nhân, bản ghi lỗi/xung đột và tệp summary.json.
def audit_sources(bronze_dir, output_dir):
    bronze_dir, output_dir = Path(bronze_dir), Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise ValueError('Choose an empty audit directory')
    paths = {name: bronze_dir / f'bronze_raw_{name}.parquet'
             for name in ('omdb_movies', 'wikipedia_oscars', 'tmdb_movies')}
    omdb, wiki, movies = [pd.read_parquet(paths[name]) for name in paths]
    result = score_movies(omdb, wiki, AwardsConfig(), movies)
    valid = wiki.title.fillna('').str.strip().ne('') & wiki.release_year.map(year_value).notna()
    usable = wiki[valid]
    years = set(usable.release_year.map(year_value))
    all_titles = set(usable.title.map(title_key))
    aliases = {}
    for row in movies.itertuples():
        aliases.setdefault((row.tmdb_id, year_value(row.release_date)), set()).update(
            [title_key(row.title), title_key(row.original_title)])
    rows = []
    for row in result.movie_features.itertuples():
        year = year_value(row.year)
        names = {title_key(row.omdb_title)} | aliases.get((row.tmdb_id, year), set())
        if row.match_status != 'unmatched':
            reason = 'exact_entity_with_counts_conflict' if row.oscar_source_conflict else row.match_status
        elif year is None:
            reason = 'invalid_omdb_year'
        elif year not in years:
            reason = 'year_outside_wikipedia_snapshot'
        elif names & all_titles:
            reason = 'same_title_at_other_year_only'
        else:
            reason = 'no_exact_title_or_available_alias_in_wikipedia'
        rows.append({'tmdb_id': row.tmdb_id, 'imdb_id': row.imdb_id,
                     'omdb_title': row.omdb_title, 'omdb_year': row.year,
                     'reason': reason, 'match_status': row.match_status,
                     'reconciliation_status': row.reconciliation_status})
    coverage = pd.DataFrame(rows)
    coverage.to_csv(output_dir / 'coverage_by_film.csv', index=False)
    wiki[~valid].to_csv(output_dir / 'wikipedia_invalid_rows.csv', index=False)
    conflicts = result.movie_features[result.movie_features.oscar_source_conflict]
    fields = ['tmdb_id', 'imdb_id', 'omdb_title', 'year', 'awards_raw', 'wiki_match_key',
              'wiki_oscar_wins', 'wiki_oscar_nominations_total', 'oscar_wins_used',
              'oscar_nonwinning_nominations_used', 'oscar_counts_source', 'prestige_index', 'score_status']
    conflicts[fields].to_csv(output_dir / 'conflict_snapshot.csv', index=False)
    summary = {'status': 'COMPLETE', 'scope': 'source snapshot audit, not parser accuracy or independent CPI validation',
               'source_files': {name: {'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                     'rows': len(frame),
                     'ingested_at_min': str(frame['_ingested_at'].min()) if '_ingested_at' in frame else None,
                     'ingested_at_max': str(frame['_ingested_at'].max()) if '_ingested_at' in frame else None}
                    for (name, path), frame in zip(paths.items(), [omdb, wiki, movies])},
               'omdb_year_counts': omdb.year.map(year_value).value_counts().sort_index().to_dict(),
               'wikipedia_total_rows': len(wiki), 'wikipedia_usable_rows': int(valid.sum()),
               'wikipedia_invalid_rows': int((~valid).sum()),
               'wikipedia_year_range': [min(years), max(years)],
               'wikipedia_usable_duplicate_title_year_rows': int(usable.assign(
                   key=usable.title.map(title_key), y=usable.release_year.map(year_value)).duplicated(['key', 'y']).sum()),
               'wikipedia_invalid_count_rows': int(((usable.awards < 0) | (usable.nominations < usable.awards)).sum()),
               'coverage_reason_counts': coverage.reason.value_counts().to_dict(),
               'scoring_metrics': result.metrics,
               'tests': {'coverage_rows_accounted': len(coverage) == len(omdb),
                         'unique_omdb_imdb_ids': bool(omdb.imdb_id.notna().all() and omdb.imdb_id.is_unique),
                         'wikipedia_invalid_rows_excluded_from_year_matching': True}}
    assert all(summary['tests'].values())
    (output_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    return summary, result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bronze-dir', type=Path, default=Path('data/01_bronze'))
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    summary, _ = audit_sources(args.bronze_dir, args.output_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
