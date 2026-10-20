"""Figure publication must preserve scientific artifacts and valid manifest hashes."""
import hashlib
import importlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
builder = importlib.import_module('src.05_nlp_movie_absa.build_figures')


def saved_run(root, status='COMPLETE'):
    directory = root / 'semantic_study'
    directory.mkdir()
    (directory / 'figures').mkdir()
    (directory / 'figures/comparison.png').write_bytes(b'previous figure')
    (directory / 'comparison.csv').write_text('model,n_topics\nlda,25\n')
    (directory / 'manifest.json').write_text(json.dumps({'status': status}))
    return directory


def test_incomplete_run_does_not_call_renderer(tmp_path, monkeypatch):
    directory = saved_run(tmp_path, 'RUNNING')
    before = (directory / 'manifest.json').read_bytes()
    def unexpected(*unused):
        pytest.fail('An incomplete experiment must not render')
    monkeypatch.setattr(builder, '_render_saved', unexpected)
    with pytest.raises(ValueError, match='incomplete'):
        builder.build_run(directory, 'semantic_study')
    assert (directory / 'manifest.json').read_bytes() == before


def test_render_failure_preserves_published_figures_and_manifests(tmp_path, monkeypatch):
    directory = saved_run(tmp_path)
    before = {path: path.read_bytes() for path in directory.rglob('*') if path.is_file()}
    def fail(source, stage, kind):
        (stage / 'figures/comparison.png').write_bytes(b'partial new figure')
        raise RuntimeError('render failed')
    monkeypatch.setattr(builder, '_render_saved', fail)
    with pytest.raises(RuntimeError, match='render failed'):
        builder.build_run(directory, 'semantic_study')
    assert all(path.read_bytes() == data for path, data in before.items())
    assert not list(tmp_path.glob('.p05-figures-*'))


def test_success_preserves_metrics_and_refreshes_child_and_aggregate_hashes(tmp_path, monkeypatch):
    directory = saved_run(tmp_path)
    metrics = (directory / 'comparison.csv').read_bytes()
    master = tmp_path / 'studies_manifest.json'
    master.write_text(json.dumps({'status': 'COMPLETE', 'studies': {'semantic': {
        'status': 'COMPLETE', 'manifest': 'semantic_study/manifest.json', 'manifest_sha256': 'old'}}}))
    def render(source, stage, kind):
        assert source == directory and kind == 'semantic_study'
        (stage / 'figures/comparison.png').write_bytes(b'new png')
        (stage / 'figures/comparison.pdf').write_bytes(b'new pdf')
    monkeypatch.setattr(builder, '_render_saved', render)
    assert builder.build_all(tmp_path, ['semantic_study']) == {'semantic_study': 2}
    assert (directory / 'comparison.csv').read_bytes() == metrics
    manifest = json.loads((directory / 'manifest.json').read_text())
    assert manifest['status'] == 'COMPLETE'
    for name, entry in manifest['files'].items():
        assert hashlib.sha256((directory / name).read_bytes()).hexdigest() == entry['sha256']
    entry = json.loads(master.read_text())['studies']['semantic']
    assert entry['manifest_sha256'] == hashlib.sha256((directory / 'manifest.json').read_bytes()).hexdigest()
