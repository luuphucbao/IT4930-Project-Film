# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/audit_movie_mapping.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Kiểm toán chế độ chỉ đọc (read-only) ánh xạ mã phim MovieLens với TMDB/IMDb/Gold/OMDb và xuất báo cáo xung đột định danh.
# ==============================================================================
"""Audit local MovieLens → TMDB/IMDb mappings without changing study outputs.

Gold/Silver agreement is internal consistency, not independent identity validation.
Run from the project root; --output-dir must be empty.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import pandas as pd


# Chuẩn hóa tên phim về dạng chữ thường chỉ giữ ký tự chữ-số để đối chiếu bí danh tiêu đề.
def title_key(value):
    if pd.isna(value):
        return ''
    return ''.join(c for c in unicodedata.normalize('NFKC', str(value)).casefold() if c.isalnum())


# [P05-MAPPING-AUDIT] Kiểm toán read-only ánh xạ MovieLens <-> TMDB/IMDb/Gold/Prestige & cô lập xung đột ID (imdb_conflict)
def run(root, output):
    root, output = Path(root), Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Choose an empty output directory')
    sources = {
        'gold': root / 'data/03_gold/dim_movie.parquet',
        'silver': root / 'data/02_silver/silver_tags.parquet',
        'bronze_tags': root / 'data/01_bronze/bronze_raw_movielens_tags.parquet',
        'omdb': root / 'data/01_bronze/bronze_raw_omdb_movies.parquet',
        'tmdb': root / 'data/01_bronze/bronze_raw_tmdb_movies.parquet',
        'corpus': root / 'src/05_nlp_movie_absa/outputs/semantic_study/corpus.parquet',
        'prestige': root / 'src/05_nlp_movie_absa/outputs/prestige_study/movie_prestige.parquet',
    }
    gold = pd.read_parquet(sources['gold'])
    silver = pd.read_parquet(sources['silver'], columns=['movielens_movie_id', 'tmdb_id']).drop_duplicates()
    tags = pd.read_parquet(sources['bronze_tags'], columns=['movielens_movie_id'])
    omdb = pd.read_parquet(sources['omdb'])
    tmdb = pd.read_parquet(sources['tmdb'])
    corpus = pd.read_parquet(sources['corpus'])
    prestige = pd.read_parquet(sources['prestige'])
    output.mkdir(parents=True, exist_ok=True)

    # Combine existing mappings; reject contradictory targets instead of picking one.
    gp = gold[['movielens_movie_id', 'movie_key']].dropna().rename(columns={'movie_key': 'tmdb_id'})
    gp = gp.astype({'movielens_movie_id': 'int64', 'tmdb_id': 'int64'}).assign(source='gold_dim_movie')
    sp = silver.dropna().astype({'movielens_movie_id': 'int64', 'tmdb_id': 'int64'}).assign(source='silver_tags')
    candidates = pd.concat([gp, sp], ignore_index=True)
    multiplicity = candidates.groupby('movielens_movie_id').tmdb_id.nunique()
    conflicts = set(multiplicity[multiplicity > 1].index)
    candidates[candidates.movielens_movie_id.isin(conflicts)].to_csv(output / 'mapping_conflicts.csv', index=False)
    safe = candidates[~candidates.movielens_movie_id.isin(conflicts)].groupby('movielens_movie_id').agg(
        tmdb_id=('tmdb_id', 'first'), mapping_source=('source', lambda x: '+'.join(sorted(set(x)))),
    ).reset_index()

    # Scope is all raw Bronze tagged films; semantic is a marked subset.
    mapping = tags.drop_duplicates().merge(safe, on='movielens_movie_id', how='left', validate='one_to_one')
    mapping['tmdb_id'] = mapping.tmdb_id.astype('Int64')
    mapping['mapping_status'] = 'mapped'
    mapping.loc[mapping.tmdb_id.isna(), 'mapping_status'] = 'missing'
    mapping.loc[mapping.movielens_movie_id.isin(conflicts), 'mapping_status'] = 'conflict'
    mapping['in_semantic_corpus'] = mapping.movielens_movie_id.isin(corpus.document_id)

    # Duplicate Gold keys would make the downstream join unsafe.
    assert gold.movie_key.notna().all() and gold.movie_key.is_unique, 'Gold key invalid'
    assert omdb.tmdb_id.notna().all() and omdb.tmdb_id.is_unique, 'OMDb TMDB key invalid'
    assert prestige.tmdb_id.notna().all() and prestige.tmdb_id.is_unique, 'Prestige TMDB key invalid'
    metadata = gold[['movie_key', 'imdb_id', 'title', 'release_year', 'catalog_source']].rename(
        columns={'movie_key': 'gold_movie_key', 'imdb_id': 'gold_imdb_id', 'title': 'gold_title'})
    mapping = mapping.merge(metadata, left_on='tmdb_id', right_on='gold_movie_key', how='left', validate='many_to_one')
    mapping = mapping.merge(omdb[['tmdb_id', 'imdb_id', 'omdb_title', 'year']].rename(
        columns={'imdb_id': 'omdb_imdb_id', 'year': 'omdb_year'}), on='tmdb_id', how='left', validate='many_to_one')
    mapping = mapping.merge(prestige[['tmdb_id', 'prestige_index', 'score_status']], on='tmdb_id', how='left', validate='many_to_one')
    both_ids = mapping.gold_imdb_id.notna() & mapping.omdb_imdb_id.notna()
    mapping['imdb_conflict'] = both_ids & mapping.gold_imdb_id.ne(mapping.omdb_imdb_id)
    mapping['imdb_id'] = mapping.gold_imdb_id.combine_first(mapping.omdb_imdb_id)
    mapping.loc[mapping.imdb_conflict, ['imdb_id', 'prestige_index']] = pd.NA
    mapping['prestige_join_status'] = 'no_mapping'
    mapped = mapping.mapping_status.eq('mapped')
    mapping.loc[mapped, 'prestige_join_status'] = 'not_in_omdb'
    mapping.loc[mapped & mapping.omdb_imdb_id.notna(), 'prestige_join_status'] = 'matched'
    mapping.loc[mapping.imdb_conflict, 'prestige_join_status'] = 'imdb_conflict'
    # Missing Gold target is distinct from missing MovieLens→TMDB mapping.
    mapping['gold_target_present'] = mapping.gold_movie_key.notna()
    assert len(mapping) == tags.movielens_movie_id.nunique()
    mapping.sort_values('movielens_movie_id').to_csv(output / 'movie_id_mapping.csv', index=False)
    corpus.rename(columns={'document_id': 'movielens_movie_id'}).drop(columns='text').merge(
        mapping, on='movielens_movie_id', how='left', validate='one_to_one').to_csv(output / 'semantic_mapping.csv', index=False)

    # Cross-check identity of the full OMDb set by TMDB ID, title aliases and year.
    checks = omdb[['tmdb_id', 'imdb_id', 'omdb_title', 'year']].merge(
        metadata, left_on='tmdb_id', right_on='gold_movie_key', how='left', validate='one_to_one')
    assert tmdb.tmdb_id.is_unique
    checks = checks.merge(tmdb[['tmdb_id', 'title', 'original_title', 'release_date']], on='tmdb_id', how='left', validate='one_to_one')
    checks['imdb_conflict'] = checks.imdb_id.notna() & checks.gold_imdb_id.notna() & checks.imdb_id.ne(checks.gold_imdb_id)
    checks['title_alias_match'] = checks.apply(lambda r: bool(title_key(r.omdb_title)) and title_key(r.omdb_title) in {
        title_key(r.gold_title), title_key(r.title), title_key(r.original_title)}, axis=1)
    checks['omdb_year_number'] = pd.to_numeric(checks.year.astype(str).str.extract(r'(\d{4})', expand=False), errors='coerce')
    checks['year_check_available'] = checks.omdb_year_number.notna() & checks.release_year.notna()
    checks['year_difference'] = checks.omdb_year_number - checks.release_year
    checks['needs_review'] = checks.imdb_conflict | ~checks.title_alias_match | (checks.year_check_available & checks.year_difference.ne(0))
    checks.to_csv(output / 'omdb_identity_checks.csv', index=False)
    checks[checks.needs_review].to_csv(output / 'identity_review_queue.csv', index=False)
    gold[gold.imdb_id.notna() & gold.imdb_id.duplicated(keep=False)].to_csv(output / 'gold_imdb_duplicates.csv', index=False)

    summary = {'status': 'COMPLETE', 'scope': 'local snapshot internal consistency; not independent source verification',
        'gold_rows': len(gold), 'gold_duplicate_movie_keys': int(gold.movie_key.duplicated().sum()),
        'gold_duplicate_movielens_rows': int(gold.loc[gold.movielens_movie_id.notna(), 'movielens_movie_id'].duplicated(keep=False).sum()),
        'gold_duplicate_imdb_rows': int((gold.imdb_id.notna() & gold.imdb_id.duplicated(keep=False)).sum()),
        'candidate_conflicting_movielens_ids': len(conflicts),
        'invalid_nonnull_imdb_rows': int(sum(not bool(re.fullmatch(r'tt\d{7,}', str(x))) for x in gold.imdb_id.dropna())),
        'scopes': {}, 'omdb_checks': {'rows': len(checks), 'gold_missing': int(checks.gold_movie_key.isna().sum()),
        'imdb_conflicts': int(checks.imdb_conflict.sum()), 'title_alias_mismatches': int((~checks.title_alias_match).sum()),
        'year_unavailable': int((~checks.year_check_available).sum()),
        'year_mismatches': int((checks.year_check_available & checks.year_difference.ne(0)).sum()),
        'review_rows': int(checks.needs_review.sum())},
        'limitations': ['Raw MovieLens links and movies files, and silver_movie_ids, are not supplied locally.',
        'Gold/Silver derive from the same upstream pipeline: agreement is not independent verification.',
        'No independent MovieLens title/year cross-check without raw MovieLens movies.',
        'Lakehouse views reference unavailable Windows paths; direct local Parquet used without DB mutation.',
        'No name-based mapping or CPI imputation; missing mapping and missing OMDb remain distinct.'],
        'sources': {k: {'path': str(v.relative_to(root)), 'sha256': hashlib.sha256(v.read_bytes()).hexdigest()} for k,v in sources.items()}}
    for scope, frame in [('all_bronze_tagged_films', mapping), ('semantic_corpus', mapping[mapping.in_semantic_corpus])]:
        summary['scopes'][scope] = {'films': len(frame), 'mapping_status': frame.mapping_status.value_counts().to_dict(),
            'prestige_join_status': frame.prestige_join_status.value_counts().to_dict(),
            'gold_target_missing_after_mapping': int((frame.tmdb_id.notna() & ~frame.gold_target_present).sum()),
            'imdb_overlap_with_omdb': len(set(frame.imdb_id.dropna()) & set(omdb.imdb_id.dropna())),
            'recovered_from_silver_only': int(frame.mapping_source.eq('silver_tags').sum())}
    (output / 'audit_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({k: v for k,v in summary.items() if k not in ['sources','limitations']}, ensure_ascii=False, indent=2))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    run(args.root, args.output_dir)
