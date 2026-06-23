# tests_py/test_sla.py
from adperf.sla import check_sla

def test_default_as_of_is_fresh():
    results = check_sla()
    assert all(r.ok for r in results)

def test_stale_as_of_breaches():
    results = {r.source: r for r in check_sla(as_of="2026-06-10")}
    r = results["ad_events_daily"]
    assert not r.ok
    assert r.age_days == 8  # 2026-06-10 minus latest 2026-06-02
