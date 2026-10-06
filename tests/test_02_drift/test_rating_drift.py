import importlib
import json
import duckdb
import numpy as np
import pytest

mod=importlib.import_module("src.02_data_quality.rating_drift")

def connection():
    c=duckdb.connect(":memory:")
    c.execute("CREATE TABLE silver_ratings(movielens_user_id INTEGER,movielens_movie_id INTEGER,tmdb_id BIGINT,rating DOUBLE,rating_timestamp BIGINT,rating_date DATE)")
    return c

def no_evidently(monkeypatch):
    def missing(name): raise mod.importlib.metadata.PackageNotFoundError(name)
    monkeypatch.setattr(mod.importlib.metadata,"version",missing)

def test_full_histogram_ties_zero_bins_and_shift():
    a=[100]+[0]*9
    b=[0]*9+[100]
    r=mod.fixed_histogram_metrics(a,b)
    assert r["ks_D_full"]==1
    assert r["wasserstein_full_rating_units"]==4.5
    assert np.isfinite(r["psi_fixed_bins_full"])
    assert mod.fixed_histogram_metrics(a,a)["psi_fixed_bins_full"]==0
    with pytest.raises(ValueError):mod.fixed_histogram_metrics([0]*10,b)

def test_utc_boundaries_ignore_offset_date_and_unmapped_events(tmp_path,monkeypatch):
    no_evidently(monkeypatch)
    with connection() as c:
        c.execute("INSERT INTO silver_ratings VALUES (1,2,NULL,.5,1420070399,'2020-01-01'),(1,2,NULL,.5,1420070400,'2020-01-01'),(1,2,NULL,5,1577836799,'2020-01-01'),(1,2,NULL,5,1577836800,'2019-12-31'),(1,2,NULL,5,1704067199,'2019-12-31'),(1,2,NULL,5,1704067200,'2019-12-31'),(1,2,NULL,0,1577836800,NULL),(1,2,NULL,NULL,1577836800,NULL),(1,2,NULL,3,NULL,NULL)")
        r=mod.RatingEventDriftMonitor(c,tmp_path,"fixture",min_samples=2).run()
    summary=json.loads((tmp_path/'drift/ratings/summary.json').read_text())
    assert summary['cohorts']['reference']['epoch_valid_events']==2
    assert summary['cohorts']['current']['epoch_valid_events']==4
    assert summary['cohorts']['current']['rating_valid_events']==2
    assert summary['cohorts']['current']['rating_missing']==1
    assert summary['cohorts']['current']['rating_invalid_domain_or_nonfinite']==1
    assert summary['source_event_coverage']['missing_epoch']==1
    assert summary['source_event_coverage']['outside_requested_intervals']==2
    assert r['evidently_status']=='NOT_RUN'
    assert summary['metrics']['ks_D_full']==.5
    assert 'movielens_user_id' not in (tmp_path/'drift/ratings/report.html').read_text()

def test_bounded_deterministic_sample_and_signatures(tmp_path,monkeypatch):
    no_evidently(monkeypatch)
    with connection() as c:
        c.execute("INSERT INTO silver_ratings SELECT i%3,i%7,NULL,(i%10+1)*.5,CASE WHEN i<150 THEN 1500000000 ELSE 1600000000 END,NULL FROM range(300) t(i)")
        for name in ['one','two']:
            mod.RatingEventDriftMonitor(c,tmp_path/name,'fixture',min_samples=10,sample_rows=20).run()
    one=json.loads((tmp_path/'one/drift/ratings/summary.json').read_text())
    two=json.loads((tmp_path/'two/drift/ratings/summary.json').read_text())
    for name in ['reference','current']:
        assert one['cohorts'][name]['sample_rows']==20
        assert one['cohorts'][name]['rating_valid_events']==150
        assert one['cohorts'][name]['sample_signature_sha256']==two['cohorts'][name]['sample_signature_sha256']
    assert one['metrics']['ks_D_full']==0

def test_insufficient_and_absent_table(tmp_path):
    with connection() as c:
        r=mod.RatingEventDriftMonitor(c,tmp_path/'empty','fixture').run()
        assert r['status']=='NOT_RUN'
    with duckdb.connect(':memory:') as c:
        r=mod.RatingEventDriftMonitor(c,tmp_path/'absent','fixture').run()
        assert r['status']=='NOT_RUN'
    assert (tmp_path/'absent/drift/ratings/reference_manifest.json').exists()

def test_evidently_bounded_rating_only_api(tmp_path):
    pytest.importorskip('evidently')
    try:mod.importlib.metadata.version('evidently')
    except mod.importlib.metadata.PackageNotFoundError:pytest.skip('Missing distribution metadata')
    with connection() as c:
        c.execute("INSERT INTO silver_ratings SELECT i,i,NULL,(i%10+1)*.5,CASE WHEN i<120 THEN 1500000000 ELSE 1600000000 END,NULL FROM range(240) t(i)")
        r=mod.RatingEventDriftMonitor(c,tmp_path,'fixture').run()
    assert r['evidently_status']=='PASS'
    assert (tmp_path/'drift/ratings/evidently_report.html').stat().st_size>0


def test_invalid_global_epoch_warns_without_poisoning_valid_cohorts(tmp_path, monkeypatch):
    monkeypatch.setattr(mod.RatingEventDriftMonitor, "_evidently", lambda *args: {"status":"PASS"})
    with connection() as c:
        c.execute("INSERT INTO silver_ratings SELECT i,i,NULL,3,CASE WHEN i<100 THEN 1500000000 ELSE 1600000000 END,NULL FROM range(200) t(i)")
        c.execute("INSERT INTO silver_ratings VALUES (1,1,NULL,3,-1,NULL),(1,1,NULL,3,9223372036854775807,NULL)")
        result=mod.RatingEventDriftMonitor(c,tmp_path,'fixture').run()
    summary=json.loads((tmp_path/'drift/ratings/summary.json').read_text())
    assert result['status']=='WARN'
    assert summary['source_event_coverage']['invalid_epoch']==2
    assert summary['source_event_coverage']['outside_requested_intervals']==0
    assert summary['metrics']['ks_D_full']==0
    assert summary['metrics']['ks_pvalue_sample_nominal']==1
