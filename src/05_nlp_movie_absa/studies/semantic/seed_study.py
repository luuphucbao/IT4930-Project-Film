# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/seed_study.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Tổng hợp độ ổn định đa seed của các mô hình chủ đề trên cùng một kho văn bản cố định, tính trung bình/độ lệch chuẩn, ARI từng cặp và xuất báo cáo SEED_STUDY.md.
# ==============================================================================
"""Model-seed stability on one fixed movie corpus, split and reference corpus."""
from itertools import combinations
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

from .corpus import corpus_digest
from .reporting import COMPARISON_COLUMNS
from ...shared.artifacts import write_json


# Xác thực tính đồng nhất đầu vào giữa các seed, tổng hợp bảng chỉ số, tính ARI gán cụm từng cặp, vẽ biểu đồ và ghi SEED_STUDY.md.
def summarize_seeds(run_paths, output_dir, config, models, embedding_seconds):
    """Validate identical inputs before aggregating held-out scores and label ARI."""
    output_dir = Path(output_dir)
    primary = pd.read_parquet(output_dir / 'corpus.parquet')
    digest = corpus_digest(primary)
    reference_hash = hashlib.sha256((output_dir / 'coherence_reference_ids.json').read_bytes()).hexdigest()
    rows, assignments, audits, child_manifests = [], {}, [], {}
    columns = (*COMPARISON_COLUMNS, 'train_noise_fraction', 'coherence_excluded_topics',
               'coherence_reference_documents', 'test_assigned_topic_count')
    for seed, directory in sorted(run_paths.items()):
        directory = Path(directory)
        corpus = pd.read_parquet(directory / 'corpus.parquet')
        if corpus_digest(corpus) != digest:
            raise ValueError(f'Model seed {seed} changed corpus or train/test split')
        if hashlib.sha256((directory / 'coherence_reference_ids.json').read_bytes()).hexdigest() != reference_hash:
            raise ValueError(f'Model seed {seed} changed coherence reference')
        metrics = json.loads((directory / 'topic_metrics.json').read_text())
        relative = directory.relative_to(output_dir).as_posix()
        for model in models:
            rows.append({'seed': seed, 'model': model, 'run_directory': relative,
                         **{key: metrics[model].get(key) for key in columns}})
            labels = pd.read_parquet(directory / f'{model}_assignments.parquet')
            pd.testing.assert_frame_equal(labels[['document_id', 'split']], corpus[['document_id', 'split']])
            assignments[model, seed] = labels.loc[labels.split.eq('test'), 'topic_id'].to_numpy()
        audits.append({'seed': seed, 'run_directory': relative, 'corpus_sha256': digest,
                       'coherence_reference_sha256': reference_hash, 'train_documents': int(corpus.split.eq('train').sum()),
                       'test_documents': int(corpus.split.eq('test').sum()), 'identical_inputs': True})
        if directory != output_dir:
            child_manifests[relative] = hashlib.sha256((directory / 'manifest.json').read_bytes()).hexdigest()

    metrics = pd.DataFrame(rows)
    metrics.to_csv(output_dir / 'seed_metrics.csv', index=False)
    summary = metrics.groupby('model')[list(columns)].agg(['mean', 'std', 'count'])
    summary.columns = ['_'.join(column) for column in summary.columns]
    summary = summary.reset_index()
    summary.to_csv(output_dir / 'seed_summary.csv', index=False)
    stability = []
    for model in models:
        for a, b in combinations(sorted(run_paths), 2):
            first, second = assignments[model, a], assignments[model, b]
            common = (first >= 0) & (second >= 0)
            supported = (common.sum() >= 2 and len(set(first[common])) >= 2 and len(set(second[common])) >= 2)
            stability.append({'model': model, 'seed_a': a, 'seed_b': b, 'test_documents': len(first),
                              'ari_all': float(adjusted_rand_score(first, second)),
                              'ari_common_nonnoise': float(adjusted_rand_score(first[common], second[common])) if supported else None,
                              'common_nonnoise_documents': int(common.sum()),
                              'common_nonnoise_fraction': float(common.mean())})
    pd.DataFrame(stability).to_csv(output_dir / 'seed_stability.csv', index=False)
    protocol = {
        'status': 'PASS', 'model_seeds': sorted(run_paths), 'primary_seed': config.seed,
        'corpus_seed': config.corpus_seed, 'corpus_sha256': digest,
        'coherence_reference_sha256': reference_hash, 'checks': audits,
        'nested_manifest_sha256': child_manifests,
        'shared_embedding_seconds_once': embedding_seconds,
        'evaluation': 'Model-seed stability conditional on one fixed existing held-out split; no new unseen final test',
        'tuning': 'No hyperparameter or seed selection using the held-out scores; all requested seeds reported',
        'summary': 'Mean, sample SD and finite count; read coherence support and variable BERTopic K alongside scores',
        'primary_artifacts': 'Top-level comparison/topics/models refer to primary_seed, not seed means or best seed',
        'runtime': 'Embedding computed once; reused runs record embedding_seconds=0. Do not sum duplicated snapshots as independent costs',
    }
    write_json(output_dir / 'seed_protocol.json', protocol)
    from .figures import plot_seed_comparison
    plot_seed_comparison(summary, output_dir / 'figures/seed_comparison.png')

    lines = ['# Semantic model-seed stability', '',
             f'Model seeds: {sorted(run_paths)}; corpus/split/reference seed: {config.corpus_seed}; primary/reference seed: {config.seed}.', '',
             'Cùng corpus, document IDs, train/test split, train vocabulary và reference coherence. '
             'Frozen embeddings tính một lần; chỉ seed mô hình LDA/NMF/UMAP thay đổi. '
             'Không tuning tham số hoặc chọn seed tốt nhất từ điểm test; báo đầy đủ các seed.', '',
             '| Model | K mean ± SD | c_v mean ± SD (valid n) | Test noise mean ± SD |',
             '| --- | ---: | ---: | ---: |']
    for row in summary.itertuples():
        lines.append(f'| {row.model} | {row.n_topics_mean:.3f} ± {row.n_topics_std:.3f} | '
                     f'{row.coherence_cv_mean:.6f} ± {row.coherence_cv_std:.6f} ({row.coherence_cv_count}) | '
                     f'{row.test_noise_fraction_mean:.4f} ± {row.test_noise_fraction_std:.4f} |')
    lines += ['',
              'Đây là độ biến động theo model seed trên một split đã có, không phải độ biến động theo split hoặc test mới độc lập. '
              f'SD giữa các seed không phải confidence interval. BERTopic tự tìm số cụm; LDA/NMF giữ K={config.n_topics} theo cấu hình hiện hành. '
              'Coherence chỉ đo từ/topic có hỗ trợ; đọc eligible count và excluded topics trong seed_metrics.csv. '
              'ARI_all coi noise như một nhãn; ARI_common_nonnoise phải đọc cùng common_nonnoise_fraction. '
              'Không diễn giải ARI=1 của all-noise thành cấu trúc tốt.', '',
              'Các artifacts ở root là primary seed để giữ tương thích; seed_runs/ chứa các seed còn lại. '
              'seed_summary.csv và figures/seed_comparison.* là kết quả tổng hợp, không thay bảng root thành điểm trung bình. '
              'Chi phí encoder chỉ tính một lần; thời gian còn chịu import/JIT/cache và tải máy.', '',
              'Ablation A1–A3 giữ tập pilot 500 tags/153 phim; không mở rộng mẫu theo phạm vi người dùng đã chốt. R07 là model-seed stability của comparison chính.']
    (output_dir / 'SEED_STUDY.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return protocol
