from importlib import import_module
from types import SimpleNamespace
from unittest.mock import Mock

bridge = import_module("src.09_hybrid_recommender.corpus_bridge")


def test_cowatch_bridge_uses_sample_pairs_when_p08_load_fails(tmp_path, monkeypatch):
    load_engine = Mock(side_effect=FileNotFoundError("P08 rules unavailable"))
    module = SimpleNamespace(CowatchFranchiseEngine=SimpleNamespace(load=load_engine))
    import_p08 = Mock(return_value=module)
    monkeypatch.setattr(bridge, "import_module", import_p08)

    result = bridge.build_cowatch_bridge(tmp_path / "gold", tmp_path / "silver")

    import_p08.assert_called_once_with("src.08_association_franchise.engine")
    load_engine.assert_called_once_with()
    assert result.get_cowatch_metrics(27205, 157336) == (0.92, 5.8)
    assert result.get_cowatch_metrics(1, 2) == (0.0, 1.0)
