from pathlib import Path

import pytest

from setlister.ingest.pipeline import data_root

pytestmark = pytest.mark.unit


def test_defaults_the_data_root_to_data_sources(monkeypatch):
    monkeypatch.delenv("SETLISTER_DATA_ROOT", raising=False)

    assert data_root() == Path("data/sources")


def test_reads_the_data_root_from_setlister_data_root(monkeypatch):
    monkeypatch.setenv("SETLISTER_DATA_ROOT", "data/e2e-sources")

    assert data_root() == Path("data/e2e-sources")
