"""Descriptive CPI/rating association, with support counts."""
import pandas as pd
from scipy.stats import spearmanr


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


