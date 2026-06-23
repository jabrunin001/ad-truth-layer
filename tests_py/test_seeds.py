# tests_py/test_seeds.py
import csv, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]

def _rows(name):
    with open(ROOT / "seeds" / name) as f:
        return list(csv.DictReader(f))

def test_ad_events_totals():
    rows = _rows("ad_events_daily.csv")
    assert sum(int(r["impressions"]) for r in rows) == 75000
    assert sum(int(r["raw_clicks"]) for r in rows) == 2600
    assert sum(int(r["invalid_clicks"]) for r in rows) == 260
    assert sum(int(r["gross_revenue"]) for r in rows) == 19800
    assert sum(int(r["spend"]) for r in rows) == 5200

def test_refund_total():
    assert sum(int(r["refund_amount"]) for r in _rows("refunds.csv")) == 1760
