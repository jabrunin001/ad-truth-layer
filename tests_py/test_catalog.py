# tests_py/test_catalog.py
import pathlib
from adperf.catalog import generate

ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_generates_both_docs():
    dictionary, metrics = generate()
    assert "fct_ad_performance_daily" in dictionary
    assert "roas" in metrics
    assert (ROOT / "docs" / "data_dictionary.md").exists()
    assert (ROOT / "docs" / "metric_catalog.md").exists()
