# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/prestige/figures.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Vẽ biểu đồ phân bố CPI, top 20 phim uy tín, tương quan với điểm đánh giá và phân tích độ nhạy trọng số.
# ==============================================================================
"""Prestige evidence, ranking, rating and sensitivity figures."""
import numpy as np
import pandas as pd


# Dựng và xuất bộ 4 biểu đồ PNG/PDF cho nghiên cứu uy tín CPI (phân bố, top 20, tương quan điểm số và độ nhạy trọng số).
def plots(features, correlation, sensitivity, output):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    directory=output/'figures';directory.mkdir(exist_ok=True)
    # Căn chỉnh bố cục, lưu hình ở cả hai định dạng PNG và PDF rồi đóng figure để giải phóng bộ nhớ.
    def save(fig,name):
        fig.tight_layout()
        for extension in ('png','pdf'): fig.savefig(directory/f'{name}.{extension}',dpi=170)
        plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,4.5))
    counts=features.score_status.value_counts()
    display={'missing_award_evidence':'Unknown awards (CPI unavailable)',
             'needs_review_unknown_evidence':'Unusable evidence: review',
             'observed_evidence_partial':'Observed awards (partial)',
             'needs_review_partial_evidence':'Conflicting evidence: review'}
    bars=axes[0].barh([display.get(key,key) for key in counts.index],counts.values)
    axes[0].bar_label(bars,padding=4)
    axes[0].set_xlim(0,max(counts.values)*1.12)
    axes[0].set_title('Coverage of OMDb award evidence')
    axes[0].set_xlabel('Number of source records')
    axes[1].hist(features.loc[features.has_award_evidence & features.prestige_index.notna(),'prestige_index'],bins=30)
    axes[1].set_title('CPI on usable evidence only');axes[1].set_xlabel('CPI')
    save(fig,'prestige_distribution')
    top=features[features.has_award_evidence & features.prestige_index.notna()].nlargest(20,'prestige_index').iloc[::-1]
    fig,ax=plt.subplots(figsize=(11,8))
    labels=top.omdb_title.astype(str)+' ('+top.year.astype(str)+')'
    from matplotlib.patches import Patch
    flagged=top.score_status.eq('needs_review_partial_evidence')
    ax.barh(labels,top.prestige_index,color=np.where(flagged,'#c44e52','#4c72b0'))
    ax.legend(handles=[Patch(color='#4c72b0',label='Partial observed evidence'),
                       Patch(color='#c44e52',label='Source conflict: review')],
              loc='upper center',bbox_to_anchor=(.5,-.10),ncol=2,fontsize=9)
    ax.set_xlabel('CPI: weighted observed evidence')
    ax.set_title('Top 20 OMDb records — heuristic ranking, not artistic ground truth')
    save(fig,'prestige_top20')
    fig,axes=plt.subplots(1,2,figsize=(12,4.5))
    observed=features[features.has_award_evidence & features.prestige_index.notna()]
    for ax,rating in zip(axes,('metascore','imdb_rating')):
        values=pd.to_numeric(observed[rating],errors='coerce');good=values.notna()
        ax.scatter(observed.loc[good,'prestige_index'],values[good],alpha=.45,s=16)
        item=correlation[(correlation.scope=='observed_awards_only')&(correlation.rating==rating)].iloc[0]
        rho=f'{item.spearman_rho:.3f}' if pd.notna(item.spearman_rho) else 'NA'
        ax.set_title(f'{rating}: n={item.n}, Spearman rho={rho}')
        ax.set_xlabel('CPI (observed evidence only)');ax.set_ylabel(rating)
    save(fig,'prestige_ratings')
    fig,ax=plt.subplots(figsize=(10,4.5))
    ax.bar(sensitivity.variant,pd.to_numeric(sensitivity.rank_spearman,errors="coerce").to_numpy(dtype=float));ax.tick_params(axis='x',rotation=30)
    ax.set_ylabel('Rank correlation with primary CPI');ax.set_ylim(0,1.02)
    ax.set_title('One-factor weight sensitivity — observed-evidence records')
    save(fig,'prestige_sensitivity')


# Tái tạo toàn bộ biểu đồ uy tín từ các tệp parquet/csv đã lưu mà không tính toán lại chỉ số CPI.
def build_from_saved(input_dir, output_dir):
    """Draw from saved scores/correlations/sensitivity without recomputing CPI."""
    from pathlib import Path

    input_dir, output_dir = Path(input_dir), Path(output_dir)
    plots(pd.read_parquet(input_dir / 'movie_prestige.parquet'),
          pd.read_csv(input_dir / 'rating_correlations.csv'),
          pd.read_csv(input_dir / 'weight_sensitivity.csv'), output_dir)

