import pathlib
from adperf.lookml_parser import parse_view

ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_parses_clean_measures():
    measures = parse_view(str(ROOT / "lookml" / "ad_performance.view.lkml"))
    assert measures["impressions"].type == "sum"
    assert measures["impressions"].sql == "${TABLE}.impressions"
    assert measures["revenue"].type == "number"
    assert measures["revenue"].sql == "${gross_revenue} - ${refunds}"

def test_broken_revenue_is_gross_only():
    measures = parse_view(str(ROOT / "lookml" / "ad_performance.broken.view.lkml"))
    assert measures["revenue"].sql == "${gross_revenue}"
    assert measures["ctr"].sql == "${raw_clicks} / nullif(${impressions}, 0)"
