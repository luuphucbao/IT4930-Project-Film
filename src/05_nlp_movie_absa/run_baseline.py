# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/run_baseline.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điểm chạy chính điều phối độc lập ba nghiên cứu ngữ nghĩa tag, phân tích cảm xúc và uy tín văn hóa (CPI) với manifest riêng.
# ==============================================================================
"""One runner for three independent studies, each with its own output/manifest.

Default: semantic + sentiment + prestige. Select any subset with --studies.
Ablation and figure regeneration remain separate utilities.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = 'src.05_nlp_movie_absa'

STUDIES = ('semantic', 'sentiment', 'prestige')


# Khởi tạo bộ phân tích tham số dòng lệnh cho cả ba nghiên cứu semantic, sentiment và prestige.
def _build_parser():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--studies', nargs='+', choices=STUDIES, default=list(STUDIES))
    parser.add_argument('--outputs-root', '--output-dir', dest='outputs_root', type=Path,
                        default=Path(__file__).resolve().parent/'outputs',
                        help='Parent directory; each study writes <name>_study/ inside it')
    parser.add_argument('--bronze-dir', type=Path, default=root/'data/01_bronze')
    parser.add_argument('--tag-parquet', type=Path, help='Raw Bronze tags, semantic study only')
    parser.add_argument('--annotation-dir', type=Path, default=root/'data/p05_sentiment_annotation')
    parser.add_argument('--check-inputs', action='store_true', help='Inspect only the selected studies; no training or output writes')
    parser.add_argument('--embedding-model', default='sentence-transformers/all-MiniLM-L6-v2')
    parser.add_argument('--device', default='cpu')
    semantic = parser.add_argument_group('Semantic study')
    semantic.add_argument('--models', nargs='+', choices=['bertopic','lda','nmf'], default=['bertopic','lda','nmf'])
    semantic.add_argument('--max-documents', type=int, default=5000, help='0 for all films')
    semantic.add_argument('--n-topics', type=int, default=25, help='LDA/NMF components only; BERTopic keeps natural HDBSCAN clusters')
    semantic.add_argument('--seed', type=int, default=42, help='Model seed; primary/reference seed in a repeated run')
    semantic.add_argument('--corpus-seed', type=int, default=42, help='Fixed movie sampling, split and coherence-reference seed')
    semantic.add_argument('--semantic-seeds', nargs='+', type=int, help='Repeat models on one fixed corpus/split; at least two distinct seeds')
    semantic.add_argument('--test-fraction', type=float, default=.2)
    semantic.add_argument('--coherence-documents', type=int, default=1000)
    semantic.add_argument('--min-df', type=int, default=3)
    semantic.add_argument('--min-cluster-size', type=int, default=30)
    semantic.add_argument('--min-samples', type=int, default=5)
    semantic.add_argument('--n-neighbors', type=int, default=15, help='BERTopic UMAP neighborhood size')
    semantic.add_argument('--umap-components', type=int, default=5)
    semantic.add_argument('--umap-min-dist', type=float, default=0.0)
    semantic.add_argument('--cluster-selection-method', choices=['eom','leaf'], default='eom')
    semantic.add_argument('--lda-iterations', type=int, default=15)
    semantic.add_argument('--nmf-iterations', type=int, default=300)
    sentiment = parser.add_argument_group('Sentiment study')
    sentiment.add_argument('--sentiment-seeds', nargs='+', type=int, default=[11,42,73])
    return parser


# Trả về danh sách đường dẫn tệp dữ liệu đầu vào tương ứng với từng nghiên cứu được chọn.
def _inputs(args, study):
    if study == 'semantic':
        return [args.tag_parquet or args.bronze_dir/'bronze_raw_movielens_tags.parquet']
    if study == 'sentiment':
        return [args.annotation_dir/name for name in ('sentiment_random_sample.csv','sentiment_curated_balanced.csv')]
    return [args.bronze_dir/f'bronze_raw_{name}.parquet' for name in ('omdb_movies','wikipedia_oscars','tmdb_movies')]


# Nạp lười và thực thi đường ống của một nghiên cứu cụ thể với cấu hình tham số tương ứng.
def _execute_study(study, args, directory):
    """Lazy imports: running prestige does not import or train semantic/sentiment."""
    module = importlib.import_module(f'{__package__}.studies.{study}')
    if study == 'semantic':
        from .studies.semantic.topic_models import TopicConfig
        config = TopicConfig(n_topics=args.n_topics, seed=args.seed, corpus_seed=args.corpus_seed, min_df=args.min_df,
                             min_cluster_size=args.min_cluster_size, min_samples=args.min_samples,
                             n_neighbors=args.n_neighbors, umap_n_components=args.umap_components,
                             umap_min_dist=args.umap_min_dist, cluster_selection_method=args.cluster_selection_method,
                             lda_iterations=args.lda_iterations, nmf_iterations=args.nmf_iterations,
                             device=args.device)
        return module.run_comparison(_inputs(args,study)[0], directory, config, args.models,
                                     args.max_documents, args.test_fraction, args.coherence_documents,
                                     args.embedding_model, model_seeds=args.semantic_seeds)
    if study == 'sentiment':
        return module.run_study(args.annotation_dir,directory,args.embedding_model,
                                tuple(args.sentiment_seeds),device=args.device)
    return module.run(args.bronze_dir,directory)


# Chạy tuần tự các nghiên cứu được chọn, cô lập lỗi từng nhánh và cập nhật tệp studies_manifest.json tổng hợp.
def run_selected(args):
    """Study failures are recorded individually; other selected studies still run."""
    if (not args.studies or set(args.studies)-set(STUDIES)
            or len(set(args.studies)) != len(args.studies)):
        raise ValueError('Choose each study at most once')
    # Refuse before any work if an output would overwrite an existing experiment.
    for study in args.studies:
        directory=args.outputs_root/f'{study}_study'
        if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
            raise ValueError(f'{directory} is not empty; choose a fresh --outputs-root')
    from .shared.artifacts import write_json
    args.outputs_root.mkdir(parents=True,exist_ok=True)
    manifest={'status':'RUNNING','selected_studies':list(args.studies),'studies':{},
              'created_at_utc':datetime.now(timezone.utc).isoformat()}
    path=args.outputs_root/'studies_manifest.json'
    write_json(path,manifest)
    failed=False
    for study in args.studies:
        directory=args.outputs_root/f'{study}_study'
        print(f'Running {study} → {directory}',flush=True)
        try:
            _execute_study(study,args,directory)
            study_manifest=directory/'manifest.json'
            child=json.loads(study_manifest.read_text(encoding='utf-8'))
            if child.get('status')!='COMPLETE':
                raise RuntimeError('Study did not produce a COMPLETE manifest')
            manifest['studies'][study]={'status':'COMPLETE','manifest':f'{study}_study/manifest.json',
                'manifest_sha256':hashlib.sha256(study_manifest.read_bytes()).hexdigest()}
        except Exception as exc:
            failed=True
            manifest['studies'][study]={'status':'FAILED','error':str(exc),
                                      'output_dir':f'{study}_study'}
            print(f'{study} failed: {exc}',file=sys.stderr,flush=True)
        write_json(path,manifest)
    manifest['status']='FAILED' if failed else 'COMPLETE'
    write_json(path,manifest)
    return 1 if failed else 0


# Phân tích tham số dòng lệnh, hỗ trợ chế độ kiểm tra đầu vào (--check-inputs) hoặc chạy các nghiên cứu đã chọn.
def main(argv=None):
    parser=_build_parser()
    args=parser.parse_args(argv)
    if len(set(args.studies))!=len(args.studies): parser.error('Duplicate study selection')
    if args.check_inputs:
        summary={study:[{'path':str(p),'exists':p.is_file(),
                          'bytes':p.stat().st_size if p.is_file() else None}
                         for p in _inputs(args,study)] for study in args.studies}
        print(json.dumps(summary,ensure_ascii=False,indent=2))
        return 0 if all(p['exists'] for files in summary.values() for p in files) else 1
    try:
        return run_selected(args)
    except ValueError as exc:
        parser.error(str(exc))

if __name__=='__main__':
    raise SystemExit(main())
