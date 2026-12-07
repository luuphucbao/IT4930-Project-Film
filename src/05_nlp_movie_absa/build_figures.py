# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/build_figures.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Tái tạo toàn bộ biểu đồ PNG/PDF từ các kết quả nghiên cứu đã lưu, kiểm tra trạng thái COMPLETE và cập nhật mã băm manifest.
# ==============================================================================
"""Build figures for saved semantic, ablation, sentiment and prestige results.

Each figures module supplies build_from_saved(input_dir, output_dir). This entry
point handles COMPLETE checks, staging, publication and manifest hashes only.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = 'src.05_nlp_movie_absa'

from .shared.artifacts import write_json, artifact_inventory, refresh_studies_manifest

# Machine-readable run names and existing output paths remain unchanged.
RENDERERS = {
    'semantic_study': '.studies.semantic.figures',
    'ablations_pilot': '.studies.semantic.ablations.figures',
    'sentiment_study': '.studies.sentiment.figures',
    'prestige_study': '.studies.prestige.figures',
}
RUNS = tuple(RENDERERS)


# Nạp động module vẽ biểu đồ tương ứng với loại nghiên cứu và xuất ảnh vào thư mục tạm.
def _render_saved(directory, stage, kind):
    """Import only the selected figure module; it owns domain-specific input I/O."""
    module = importlib.import_module(RENDERERS[kind], package=__package__)
    module.build_from_saved(directory, stage)


# Kiểm tra manifest COMPLETE, dựng biểu đồ trong thư mục tạm rồi thay thế an toàn và cập nhật hash.
def build_run(directory, kind):
    """Render one COMPLETE run in staging before replacing its PNG/PDF files."""
    if kind not in RENDERERS:
        raise ValueError(f'Unsupported run {kind}')
    directory = Path(directory)
    manifest_path = directory / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest.get('status') != 'COMPLETE':
        raise ValueError(f'{directory}: cannot plot an incomplete run')

    with tempfile.TemporaryDirectory(prefix='.p05-figures-', dir=directory.parent) as temporary:
        stage = Path(temporary)
        (stage / 'figures').mkdir()
        _render_saved(directory, stage, kind)
        rendered = sorted(path for path in (stage / 'figures').iterdir()
                          if path.is_file() and path.suffix in {'.png', '.pdf'})
        if not rendered:
            raise ValueError(f'{kind}: renderer produced no PNG/PDF files')
        for source in rendered:
            target = directory / 'figures' / source.name
            target.parent.mkdir(exist_ok=True)
            os.replace(source, target)

        manifest['figures_built_at_utc'] = datetime.now(timezone.utc).isoformat()
        manifest['figure_builder'] = 'build_figures.py'
        manifest['files'] = artifact_inventory(directory)
        write_json(manifest_path, manifest)
        refresh_studies_manifest(directory)
        print(f'{kind}: {len(rendered)} figure files built, manifest hashes refreshed', flush=True)
    return len(rendered)


# Dựng biểu đồ cho toàn bộ hoặc tập con các nghiên cứu được chọn mà không huấn luyện lại mô hình.
def build_all(outputs_root, runs=RUNS):
    """Build all current runs, or an explicitly selected subset, without training."""
    runs = tuple(runs)
    if not runs or len(set(runs)) != len(runs) or set(runs) - set(RUNS):
        raise ValueError('Choose each supported run at most once')
    root = Path(outputs_root)
    return {kind: build_run(root / kind, kind) for kind in runs}


# Phân tích tham số dòng lệnh và điều phối dựng biểu đồ cho các nghiên cứu đã chọn.
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--outputs-root', type=Path, default=Path(__file__).resolve().parent / 'outputs')
    parser.add_argument('--runs', nargs='+', choices=RUNS, default=list(RUNS))
    args = parser.parse_args(argv)
    build_all(args.outputs_root, args.runs)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
