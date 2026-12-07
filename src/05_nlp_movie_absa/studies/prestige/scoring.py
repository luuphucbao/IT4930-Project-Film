# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/prestige/scoring.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Triển khai công thức tính chỉ số uy tín văn hóa CPI (phiên bản cpi_v2), đối khớp chính xác Oscar OMDb-Wikipedia và chống đếm trùng giải thưởng.
# ==============================================================================
"""Versioned heuristic CPI: exact entity reconciliation and no double counting."""
import re
import unicodedata
import numpy as np
import pandas as pd
from .contracts import AwardsResult
from ...shared.contracts import require_columns

FORMULA_VERSION = 'cpi_v2_nullable_missing_evidence'

# These are declared heuristic choices, not empirically calibrated rankings.
AWARDS = {'oscar': (10.,r'Oscars?|Academy Awards?'),
          'cannes': (8.,r"Palme d[’']Or|Palmes? d[’']Or"),
          'venice': (8.,r'Golden Lions?'), 'berlin': (8.,r'Golden Bears?'),
          'bafta': (7.,r'BAFTA Awards?'), 'golden_globe': (6.,r'Golden Globes?'),
          'emmy': (4.,r'(?:Primetime )?Emm(?:y|ies)')}


# Chuẩn hóa tiêu đề phim bằng NFKC, chuyển chữ thường và thay ký tự không phải chữ-số bằng khoảng trắng đơn.
def title_key(value):
    text=unicodedata.normalize('NFKC',str(value)).casefold()
    return ' '.join(''.join(c if c.isalnum() else ' ' for c in text).split())


# Trích xuất năm 4 chữ số đứng đầu chuỗi ngày/năm phát hành, trả về None nếu không hợp lệ.
def year_value(value):
    match=re.match(r'^(\d{4})(?:\D|$)',str(value).strip())
    return int(match[1]) if match else None


# Tách số lần thắng và đề cử cho từng hệ thống giải danh giá và giải chung từ chuỗi OMDb, xác định phạm vi tổng hay bổ sung.
def parse_named(value):
    """OMDb nominated-for counts are non-winning nominations; unknown stays None."""
    missing=pd.isna(value) or str(value).strip().lower() in {'','n/a','none'}
    text='' if missing else str(value)
    counts={}; ambiguous=False
    for name,(_,pattern) in AWARDS.items():
        for kind,prefix in [('wins',r'\bWon\s+'),('nominations',r'\bNominated\s+for\s+')]:
            found=re.findall(prefix+r'(\d+)\s+(?:'+pattern+r')\b',text,re.I)
            counts[f'{name}_{kind}']=int(found[0]) if len(found)==1 else None
            ambiguous |= len(found)>1
    for name,pattern in [('generic_wins',r'\b(\d+)\s+wins?\b'),
                          ('generic_nominations',r'\b(\d+)\s+nominations?\b')]:
        found=re.findall(pattern,text,re.I)
        counts[name]=int(found[0]) if len(found)==1 else None
        ambiguous |= len(found)>1
    observed=any(v is not None for v in counts.values())
    counts.update(awards_missing=missing,counts_ambiguous=ambiguous,
                  generic_scope='additional' if re.search(r'\banother\b',text,re.I) else 'inclusive_total_assumed',
                  awards_parse_status='missing' if missing else 'ambiguous' if ambiguous else 'parsed' if observed else 'unparsed')
    return counts


# Đối khớp chính xác phim OMDb với bảng Oscar Wikipedia theo (tiêu đề chuẩn hóa/bí danh TMDB, năm) và cô lập các bản ghi mơ hồ hoặc xung đột.
def resolve_oscars(omdb, wiki, movies=None):
    """No fuzzy/title-only joins; conflicting Wikipedia duplicates are quarantined."""
    require_columns(omdb,{'omdb_title','year','tmdb_id','imdb_id'})
    require_columns(wiki,{'title','release_year','awards','nominations'})
    lookup={}
    for row in wiki.itertuples():
        year=year_value(row.release_year)
        if year is not None:
            lookup.setdefault((title_key(row.title),year),set()).add((
                None if pd.isna(row.awards) else int(row.awards),
                None if pd.isna(row.nominations) else int(row.nominations)))
    aliases={}
    if movies is not None:
        for row in movies.itertuples():
            y=year_value(row.release_date)
            aliases.setdefault((row.tmdb_id,y),set()).update([title_key(row.title),title_key(row.original_title)])
    matches=[]
    for row in omdb.itertuples():
        year=year_value(row.year);names={title_key(row.omdb_title)}
        names.update(aliases.get((row.tmdb_id,year),set()))
        candidates={key for key in lookup if key[1]==year and key[0] in names}
        status='unmatched'; counts=(None,None);matched=None
        if len(candidates)>1: status='ambiguous_multiple_titles'
        elif candidates:
            matched=next(iter(candidates));values=lookup[matched]
            if len(values)>1: status='conflicting_wikipedia_duplicates'
            else:
                counts=next(iter(values));status='exact_title_year'
                if (any(v is not None and v<0 for v in counts)
                        or (None not in counts and counts[1]<counts[0])):
                    status='invalid_wikipedia_counts';counts=(None,None)
        matches.append({'imdb_id':row.imdb_id,'tmdb_id':row.tmdb_id,'match_status':status,
                        'wiki_match_key':str(matched) if matched else None,
                        'wiki_oscar_wins':counts[0], 'wiki_oscar_nominations_total':counts[1]})
    result=pd.DataFrame(matches)
    duplicated=result.wiki_match_key.notna() & result.wiki_match_key.duplicated(keep=False)
    result.loc[duplicated,'match_status']='ambiguous_multiple_omdb_movies'
    result.loc[duplicated,['wiki_oscar_wins','wiki_oscar_nominations_total']]=None
    return result


# [P05-CPI-PRESTIGE] Đối khớp Oscar OMDb-Wikipedia theo (title_key, year) & tính chỉ số uy tín nghệ thuật CPI giảm chấn log1p
def score_movies(omdb, wiki, config, movies=None):
    """Score observed evidence; missing evidence gets NaN, never a numeric base-only score."""
    if min(config.base_score,config.nomination_weight,config.oscar_weight,config.other_weight)<0:
        raise ValueError('Prestige parameters must be nonnegative')
    raw=omdb.reset_index(drop=True).copy()
    if raw.imdb_id.isna().any() or raw.imdb_id.duplicated().any():
        raise ValueError('OMDb requires unique nonnull IMDb IDs; resolve duplicates first')
    if 'awards_raw' not in raw: raw['awards_raw']=raw.awards
    parsed=pd.DataFrame([parse_named(value) for value in raw.awards_raw])
    raw=raw.drop(columns=[column for column in parsed if column in raw])
    matches=resolve_oscars(raw,wiki,movies)
    features=pd.concat([raw,parsed,matches.drop(columns=['imdb_id','tmdb_id'])],axis=1)
    scores=[];components=[];audits=[]
    for row in features.to_dict('records'):
        # Kiểm tra giá trị số liệu giải thưởng đã được quan sát (khác None và không phải NaN).
        def observed(value): return value is not None and pd.notna(value)
        used={name:(row[f'{name}_wins'],row[f'{name}_nominations']) for name in AWARDS}
        state=row['match_status'];source='omdb_named_only';conflict=False
        if state=='exact_title_year':
            w,n=row['wiki_oscar_wins'],row['wiki_oscar_nominations_total']
            ow,on=used['oscar']
            # Two sources are alternatives, never additive evidence.
            conflict=(observed(ow) and observed(w) and ow!=w) or (
                observed(on) and observed(n) and observed(w) and (w>0 or on!=n))
            if conflict:
                state='oscar_count_conflict';source='omdb_only_wiki_conflict_quarantined'
            else:
                used['oscar']=(w,max(0,n-w) if observed(n) and observed(w) else None)
                source='wikipedia_exact_title_year'
        known_w=sum(float(w) for w,n in used.values() if observed(w))
        known_n=sum(float(n) for w,n in used.values() if observed(n))
        gw,gn=row['generic_wins'],row['generic_nominations']
        additional=row['generic_scope']=='additional'
        residual_w=max(0,float(gw)-(0 if additional else known_w)) if observed(gw) else None
        residual_n=max(0,float(gn)-(0 if additional else known_n)) if observed(gn) else None
        inconsistent=bool(not additional and ((observed(gw) and gw<known_w) or (observed(gn) and gn<known_n)))
        terms={};score=float(config.base_score)
        for name, (w,n) in {**used,'other':(residual_w,residual_n)}.items():
            weight=config.other_weight if name=='other' else config.oscar_weight if name=='oscar' else AWARDS[name][0]
            contribution=weight*(np.log1p(float(w)) if observed(w) else 0.)
            contribution+=config.nomination_weight*weight*(np.log1p(float(n)) if observed(n) else 0.)
            score+=contribution
            terms[f'{name}_wins_used']=w;terms[f'{name}_nonwinning_nominations_used']=n
            terms[f'{name}_contribution']=float(contribution)
        evidence=any(observed(v) for pair in used.values() for v in pair) or observed(gw) or observed(gn)
        status='observed_evidence_partial' if evidence else 'missing_award_evidence'
        if conflict or inconsistent or row['counts_ambiguous']:
            status='needs_review_partial_evidence' if evidence else 'needs_review_unknown_evidence'
        scores.append({'prestige_index':float(score) if evidence else np.nan,'score_status':status,'has_award_evidence':evidence,
                       'oscar_counts_source':source,'reconciliation_status':state,
                       'generic_smaller_than_named':inconsistent,'oscar_source_conflict':bool(conflict)})
        components.append(terms)
        audits.append({'imdb_id':row['imdb_id'],'omdb_title':row['omdb_title'],
                       'omdb_year':row['year'],'wiki_match_key':row['wiki_match_key'],
                       'match_status':state,'oscar_source_conflict':bool(conflict),
                       'generic_smaller_than_named':inconsistent})
    features=pd.concat([features,pd.DataFrame(scores),pd.DataFrame(components)],axis=1)
    features['movie_key']=pd.to_numeric(features.tmdb_id,errors='coerce').astype('Int64')
    features['formula_version']=FORMULA_VERSION
    metrics={'rows':len(features),'reconciliation_status_counts':features.reconciliation_status.value_counts().to_dict(),
             'score_status_counts':features.score_status.value_counts().to_dict(),
             'awards_parse_status_counts':features.awards_parse_status.value_counts().to_dict(),
             'unknown_awards_are_zero':False, 'missing_score_policy':'null_without_usable_evidence',
             'missing_prestige_scores':int(features.prestige_index.isna().sum()),
             'interpretation':'partial observed-evidence heuristic; missing CPI is unknown, not zero awards',
             'weights':{name:config.oscar_weight if name=='oscar' else pair[0] for name,pair in AWARDS.items()},
             'other_weight':config.other_weight,'base_score':config.base_score,'nomination_weight':config.nomination_weight}
    return AwardsResult(features,pd.DataFrame(audits),metrics)
