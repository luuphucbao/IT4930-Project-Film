# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/prestige/pipeline.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điều phối trọn quy trình nghiên cứu uy tín CPI từ đọc dữ liệu Bronze, đối chiếu Oscar, kiểm tra độ nhạy trọng số đến xuất báo cáo và manifest.
# ==============================================================================
"""OMDb CPI + exact Wikipedia Oscar reconciliation + correlations/sensitivity."""
from __future__ import annotations
from dataclasses import asdict, replace
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .awards_knowledge import AwardsConfig, AwardsKnowledgeExtractor
from ...shared.artifacts import write_json, artifact_inventory


from .scoring import FORMULA_VERSION
from .evaluation import correlations
from .figures import plots


# Thực thi đường ống tính CPI, bảng kiểm toán Oscar, tương quan điểm đánh giá, phân tích độ nhạy trọng số, vẽ hình và ghi manifest.
def run(bronze_dir,output_dir):
    output_dir=Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
    if any(output_dir.iterdir()): raise ValueError('Choose empty output directory')
    write_json(output_dir/'manifest.json',{'status':'RUNNING'})
    try:
        paths={name:bronze_dir/f'bronze_raw_{name}.parquet' for name in ('omdb_movies','wikipedia_oscars','tmdb_movies')}
        omdb,wiki,movies=[pd.read_parquet(paths[name]) for name in ('omdb_movies','wikipedia_oscars','tmdb_movies')]
        config=AwardsConfig()
        result=AwardsKnowledgeExtractor(config).reconcile(omdb,wiki,movies)
        features=result.movie_features
        features.to_parquet(output_dir/'movie_prestige.parquet',index=False)
        features.to_csv(output_dir/'movie_prestige.csv',index=False)
        result.reconciliation_audit.to_csv(output_dir/'oscar_reconciliation_audit.csv',index=False)
        features[features.has_award_evidence & features.prestige_index.notna()].sort_values('prestige_index',ascending=False).to_csv(output_dir/'prestige_ranking.csv',index=False)
        correlation=correlations(features);correlation.to_csv(output_dir/'rating_correlations.csv',index=False)
        sensitivity=[];mask=features.has_award_evidence & features.prestige_index.notna()
        top=set(features[mask].nlargest(20,'prestige_index').imdb_id)
        configs={'primary':config,'oscar_8':replace(config,oscar_weight=8.),'oscar_12':replace(config,oscar_weight=12.),
                 'nomination_0.1':replace(config,nomination_weight=.1),'nomination_0.5':replace(config,nomination_weight=.5),
                 'other_0.5':replace(config,other_weight=.5),'other_2':replace(config,other_weight=2.)}
        for name,variant in configs.items():
            changed=AwardsKnowledgeExtractor(variant).reconcile(omdb,wiki,movies).movie_features
            rho=float(spearmanr(features.loc[mask,'prestige_index'],changed.loc[mask,'prestige_index']).statistic) if mask.sum()>2 else None
            selected=set(changed[mask].nlargest(20,'prestige_index').imdb_id)
            sensitivity.append({'variant':name,**asdict(variant),'rank_spearman':rho,
                                'top20_overlap_fraction':len(top&selected)/len(top) if top else None})
        sensitivity=pd.DataFrame(sensitivity);sensitivity.to_csv(output_dir/'weight_sensitivity.csv',index=False)
        plots(features,correlation,sensitivity,output_dir)
        write_json(output_dir/'prestige_metrics.json',result.metrics)
        text=['# Cinematic Prestige Index: observed evidence', '',
              'For usable evidence only: CPI = 10 + sum_a weight_a * [ln(1+wins_a) + 0.25*ln(1+nonwinning_nominations_a)].',
              'Weights: Oscar 10; Palme d’Or/Golden Lion/Golden Bear 8; BAFTA 7; Golden Globe 6; Emmy 4; unspecified awards 1.',
              'These weights are a declared heuristic, not an official or fitted ranking. Missing evidence produces null/NaN CPI, not 0 or 10. Base 10 applies only to scored records with usable evidence. Conflicting partial evidence retains its review flag.',
              'Exact normalized title/year with optional same-year TMDB aliases; ambiguous/conflicting sources quarantined. '
              'Wikipedia Oscar nominations include wins; subtract wins before nomination contribution. '
              'Do not add OMDb and Wikipedia Oscar counts. Inclusive generic totals subtract known named counts; Another is additional. '
              'Unknown counts remain null; only observed evidence contributes. Generic counts may mix award types that OMDb does not identify.',
              'Correlations are descriptive and affected by missingness, year and selection; not causal validation. '
              'Scores are post-release metadata, not pre-release features for P04.', '',
              f'Rows: {len(features)}; score status: {result.metrics["score_status_counts"]}',
              f'Oscar reconciliation: {result.metrics["reconciliation_status_counts"]}', '',
              'See movie_prestige.csv for every source record; ranking excludes records with no observed awards. '
              'Audit and sensitivity are separate CSVs. Weights and all inputs are versioned in manifest.']
        (output_dir/'REPORT.md').write_text('\n\n'.join(text)+'\n',encoding='utf-8')
        write_json(output_dir/'manifest.json',{'status':'COMPLETE','study':'prestige','created_at_utc':datetime.now(timezone.utc).isoformat(),
            'formula_version':FORMULA_VERSION,'config':asdict(config),
            'sources':{name:{'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()} for name,path in paths.items()},
            'metrics':result.metrics,'files':artifact_inventory(output_dir)})
        print(result.metrics,flush=True)
        return result
    except Exception as exc:
        write_json(output_dir/'manifest.json',{'status':'FAILED','error':str(exc)})
        raise
