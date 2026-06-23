# tests_py/test_parity.py
from adperf.parity import run_parity

def test_clean_parity_all_ok():
    results = run_parity(inject_break=False)
    assert results, "expected at least one compared metric"
    assert all(r.ok for r in results)

def test_break_flags_roas_and_ctr():
    results = {r.metric: r for r in run_parity(inject_break=True)}
    assert not results["roas"].ok
    assert abs(results["roas"].lookml_value - 19800 / 5200) < 1e-6
    assert abs(results["roas"].certified_value - 18040 / 5200) < 1e-6
    assert abs(results["roas"].variance * 5200 - 1760) < 1e-3  # variance == refund impact
    assert not results["ctr"].ok
    assert results["spend"].ok and results["impressions"].ok
