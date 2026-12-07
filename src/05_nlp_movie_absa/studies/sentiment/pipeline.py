# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/sentiment/pipeline.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điều phối trọn quy trình nghiên cứu phân tích cảm xúc 3 lớp trên các tập nhãn ngẫu nhiên, cân bằng và hợp nhất qua nhiều seed, lưu checkpoint và báo cáo.
# ==============================================================================
"""Sentiment study on reviewed/provisional tags; no predictions used as labels.

Random sample, curated balanced sample, merged samples; fixed tag-key splits.
MiniLM is a frozen Transformer encoder plus a supervised logistic head, not SST-2.
"""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, balanced_accuracy_score, matthews_corrcoef

from .models import (LABELS, _validate_annotations, _split_annotations, _score_predictions,
                     fit_predict, annotation_reference_status)
from .figures import make_figures
from ...shared.embeddings import embed_documents, EmbeddingConfig
from ...shared.artifacts import write_json, artifact_inventory


# [P05-SENTIMENT-BENCH] Đánh giá cảm xúc 3 lớp trên nhãn phim (VADER, TF-IDF LogReg, MiniLM LogReg) dùng tập nhãn USER_REVIEWED
def run_study(annotation_dir, output_dir, embedding_model, seeds=(11,42,73), device="cpu"):
    annotation_dir = Path(annotation_dir)
    if len(set(seeds)) < 2 or len(set(seeds)) != len(seeds):
        raise ValueError('Need distinct multiple seeds')
    output_dir=Path(output_dir)
    output_dir.mkdir(parents=True,exist_ok=True)
    if any(output_dir.iterdir()): raise ValueError('Choose an empty output directory')
    write_json(output_dir/'manifest.json',{'status':'RUNNING'})
    try:
        started=time.perf_counter()
        random_sample=pd.read_csv(annotation_dir/'sentiment_random_sample.csv')
        curated_balanced=pd.read_csv(annotation_dir/'sentiment_curated_balanced.csv')
        if set(random_sample.tag_key)&set(curated_balanced.tag_key): raise ValueError('Datasets overlap by hard key')
        datasets={name:_validate_annotations(frame) for name,frame in {
            'random_sample':random_sample,'curated_balanced':curated_balanced,
            'merged_samples':pd.concat([random_sample,curated_balanced],ignore_index=True)}.items()}
        # Derive review state from the validated rows, never from run completion.
        reference_status = annotation_reference_status(datasets['merged_samples'])
        reviewed = reference_status == 'USER_REVIEWED'
        review_record = annotation_dir/'annotation_review.json'
        if review_record.is_file():
            write_json(output_dir/'annotation_review.json', json.loads(review_record.read_text()))
        all_tags=datasets['merged_samples'].drop_duplicates('tag_key')
        vectors,embedding_info=embed_documents(all_tags.tag.tolist(),embedding_model,EmbeddingConfig(device=device))
        embeddings=dict(zip(all_tags.tag_key,vectors))
        np.save(output_dir/'embeddings.npy',vectors)
        all_tags[['tag_key','tag']].to_csv(output_dir/'embedding_order.csv',index=False)
        scores=[]; confusion=[]; predictions=[]
        for name,frame in datasets.items():
            frame.to_csv(output_dir/f'{name}_annotations.csv',index=False)
            for seed in seeds:
                train,test=_split_annotations(frame,seed)
                split=pd.concat([train.assign(split='train'),test.assign(split='test')])
                split.to_csv(output_dir/f'{name}_seed_{seed}_split.csv',index=False)
                start=time.perf_counter()
                predicted,fitted=fit_predict(train,test,seed,embeddings)
                fit_seconds=time.perf_counter()-start
                joblib.dump(fitted,output_dir/f'{name}_seed_{seed}_models.joblib')
                for model,labels in predicted.items():
                    metric=_score_predictions(test.label,labels)
                    report=classification_report(test.label,labels,labels=LABELS,output_dict=True,zero_division=0)
                    row={'dataset':name,'seed':seed,'model':model,'train_tags':len(train),'test_tags':len(test),
                         'accuracy':metric['accuracy'],'macro_f1':metric['macro_f1'],
                         'balanced_accuracy':float(balanced_accuracy_score(test.label,labels)),
                         'mcc':float(matthews_corrcoef(test.label,labels))}
                    for label in LABELS:
                        for key in ('precision','recall','f1-score','support'): row[f'{label}_{key}']=report[label][key]
                    scores.append(row)
                    confusion.append({**row,'confusion_matrix':metric['confusion_matrix'],'label_order':LABELS,
                                      'all_models_fit_seconds_shared':fit_seconds})
                    block=test[['tag','tag_key','label','annotation_source','review_status']].copy()
                    block['prediction']=labels;block['dataset']=name;block['seed']=seed;block['model']=model
                    predictions.append(block)
                print(f'{name} seed={seed}: train={len(train)} test={len(test)}',flush=True)
        results=pd.DataFrame(scores);results.to_csv(output_dir/'metrics.csv',index=False)
        summary=results.groupby(['dataset','model'])[['macro_f1','accuracy','balanced_accuracy','mcc']].agg(['mean','std','count'])
        summary.columns=['_'.join(c) for c in summary.columns]
        summary.reset_index().to_csv(output_dir/'summary.csv',index=False)
        all_predictions=pd.concat(predictions,ignore_index=True)
        all_predictions.to_csv(output_dir/'test_predictions.csv',index=False)
        all_predictions[all_predictions.label.ne(all_predictions.prediction)].to_csv(output_dir/'errors_for_review.csv',index=False)
        write_json(output_dir/'classification_reports.json',confusion)
        make_figures(output_dir,results,datasets,confusion)
        review_description = (
            '# Sentiment study: user-reviewed reference labels\n\n'
            'The user confirmed review of both annotation sets; original annotation sources are preserved. '
            'Review does not establish inter-annotator agreement or remove candidate-selection bias. '
            if reviewed else
            '# Sentiment study: provisional reference labels\n\n'
            'One or more annotation rows still lack explicit user review. '
        )
        positive_count = int(datasets['random_sample'].label.eq('positive').sum())
        (output_dir/'REPORT.md').write_text(
            review_description +
            'Balanced selection was aided by VADER/keywords and is not population-random. '
            f'Random sample has {positive_count} positive tags; read per-class test support before interpreting F1. '
            'Three seeds use stratified tag-key splits; semantically similar tag families may remain. '
            'This is not a temporal movie split. MiniLM is frozen embeddings plus a trained logistic head. '
            'Do not pool overlapping merged_samples/random_sample/curated_balanced test sets as independent experiments.\n\n'
            'See summary.csv for mean/SD, metrics.csv for per-class scores, errors_for_review.csv for review.\n',encoding='utf-8')
        write_json(output_dir/'manifest.json',{'status':'COMPLETE','study':'sentiment','reference_status':reference_status,
            'dataset_reference_status':{name:annotation_reference_status(frame) for name,frame in datasets.items()},
            'review_status_counts':{name:frame.review_status.value_counts(dropna=False).to_dict() for name,frame in datasets.items()},
            'created_at_utc':datetime.now(timezone.utc).isoformat(),'seeds':list(seeds),
            'dataset_protocols':{
                'random_sample': 'Uniform sample of distinct canonical Bronze tags; not event-weighted or class-balanced',
                'curated_balanced': 'Disjoint canonical Bronze tags curated with VADER/keyword candidate retrieval; equal class counts; selection bias',
                'merged_samples': 'Union of random_sample and curated_balanced; not an independent sample'},
            'embedding':embedding_info,'total_seconds':time.perf_counter()-started,
            'class_counts':{name:frame.label.value_counts().to_dict() for name,frame in datasets.items()},
            'annotation_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in annotation_dir.glob('*.csv')},
            'files':artifact_inventory(output_dir)})
        return results
    except Exception as exc:
        write_json(output_dir/'manifest.json',{'status':'FAILED','error':str(exc)})
        raise
