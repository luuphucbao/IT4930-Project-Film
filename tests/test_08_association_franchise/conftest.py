"""Dùng chung cho test P08.

Thư mục mã nguồn bắt đầu bằng chữ số (08_association_franchise) nên không viết được
`import src.08_association_franchise.miner`; các file test nạp module bằng importlib.import_module().
"""
import pytest

from .p08_fixtures import make_basket


@pytest.fixture
def small_basket():
    return make_basket()
