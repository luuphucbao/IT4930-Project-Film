"""Runner isolation and failure handling; semantic integration tested separately."""
import hashlib
import importlib
import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
runner=importlib.import_module('src.05_nlp_movie_absa.run_baseline')


def args(tmp_path, studies):
    return runner._build_parser().parse_args(['--outputs-root',str(tmp_path), '--studies',*studies])


def complete(directory):
    directory.mkdir(parents=True)
    (directory/'manifest.json').write_text(json.dumps({'status':'COMPLETE'}))


@pytest.mark.parametrize('study',['semantic','sentiment','prestige'])
def test_only_selected_study_runs_and_writes_own_folder(tmp_path,monkeypatch,study):
    calls=[]
    def execute(name,config,directory):
        calls.append(name);complete(directory)
    monkeypatch.setattr(runner,'_execute_study',execute)
    assert runner.run_selected(args(tmp_path,[study]))==0
    assert calls==[study]
    assert {p.name for p in tmp_path.iterdir() if p.is_dir()}=={f'{study}_study'}
    m=json.loads((tmp_path/'studies_manifest.json').read_text())
    assert set(m['studies'])=={study}
    spec=m['studies'][study]
    assert hashlib.sha256((tmp_path/spec['manifest']).read_bytes()).hexdigest()==spec['manifest_sha256']


def test_failure_does_not_prevent_other_studies(tmp_path,monkeypatch):
    calls=[]
    def execute(study,config,directory):
        calls.append(study)
        if study=='semantic':raise RuntimeError('controlled semantic failure')
        complete(directory)
    monkeypatch.setattr(runner,'_execute_study',execute)
    assert runner.run_selected(args(tmp_path,['semantic','prestige']))==1
    assert calls==['semantic','prestige']
    m=json.loads((tmp_path/'studies_manifest.json').read_text())
    assert m['status']=='FAILED'
    assert m['studies']['semantic']['status']=='FAILED'
    assert m['studies']['prestige']['status']=='COMPLETE'


def test_existing_results_block_all_work_before_any_study_runs(tmp_path,monkeypatch):
    destination=tmp_path/'prestige_study';complete(destination)
    before=(destination/'manifest.json').read_bytes()
    def unexpected(*unused):pytest.fail('No study should run before output preflight succeeds')
    monkeypatch.setattr(runner,'_execute_study',unexpected)
    with pytest.raises(ValueError,match='not empty'):
        runner.run_selected(args(tmp_path,['semantic','prestige']))
    assert not (tmp_path/'semantic_study').exists()
    assert (destination/'manifest.json').read_bytes()==before


def test_semantic_input_check_does_not_require_other_study_inputs(tmp_path,capsys):
    tag_path=tmp_path/'bronze_raw_movielens_tags.parquet';tag_path.write_bytes(b'check existence only')
    assert runner.main(['--studies','semantic','--bronze-dir',str(tmp_path),'--check-inputs'])==0
    assert set(json.loads(capsys.readouterr().out))=={'semantic'}
    assert not (tmp_path/'studies_manifest.json').exists()


def test_dispatch_lazy_imports_only_requested_study(tmp_path,monkeypatch):
    seen=[]
    class Fake:
        def run(self,bronze,directory):seen.append((bronze,directory))
    def load(name):
        assert name=='src.05_nlp_movie_absa.studies.prestige'
        return Fake()
    monkeypatch.setattr(runner.importlib,'import_module',load)
    config=args(tmp_path,['prestige'])
    runner._execute_study('prestige',config,tmp_path/'prestige_study')
    assert seen==[(config.bronze_dir,tmp_path/'prestige_study')]


def test_duplicate_study_rejected(tmp_path):
    with pytest.raises(ValueError):runner.run_selected(args(tmp_path,['semantic','semantic']))


def test_figure_refresh_keeps_aggregate_child_hash_valid(tmp_path):
    reporting=importlib.import_module('src.05_nlp_movie_absa.shared.artifacts')
    child=tmp_path/'semantic_study';complete(child)
    master=tmp_path/'studies_manifest.json'
    master.write_text(json.dumps({'status':'COMPLETE','studies':{
        'semantic':{'status':'COMPLETE','manifest':'semantic_study/manifest.json','manifest_sha256':'old'},
        'prestige':{'status':'COMPLETE','manifest':'prestige_study/manifest.json','manifest_sha256':'unchanged'}}}))
    reporting.refresh_studies_manifest(child)
    result=json.loads(master.read_text())
    assert result['studies']['semantic']['manifest_sha256']==hashlib.sha256((child/'manifest.json').read_bytes()).hexdigest()
    assert result['studies']['prestige']['manifest_sha256']=='unchanged'
