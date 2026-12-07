# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/prestige/evaluation.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Tính hệ số tương quan hạng Spearman mô tả mối liên hệ giữa chỉ số uy tín CPI với điểm Metascore và IMDb.
# ==============================================================================
"""Descriptive CPI/rating association, with support counts."""
import pandas as pd
from scipy.stats import spearmanr


# Tính tương quan Spearman và số mẫu hợp lệ giữa prestige_index với metascore và imdb_rating trên toàn bộ phim và nhóm có bằng chứng giải thưởng.
def correlations(features):
    """Descriptive association, not accuracy or causal effect; keep support counts."""
    rows=[]
    for scope,subset in [('all_rows',features),('observed_awards_only',features[features.has_award_evidence])]:
        for rating in ('metascore','imdb_rating'):
            values=pd.to_numeric(subset[rating],errors='coerce')
            good=values.notna() & subset.prestige_index.notna()
            x=subset.loc[good,'prestige_index'];y=values[good]
            rho=float(spearmanr(x,y).statistic) if len(x)>=3 and x.nunique()>1 and y.nunique()>1 else None
            rows.append({'scope':scope,'rating':rating,'n':int(good.sum()),'spearman_rho':rho})
    return pd.DataFrame(rows)


