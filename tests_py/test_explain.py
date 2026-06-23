# tests_py/test_explain.py
from adperf.explain import explain_metric

def test_roas_drift_signature():
    msg = explain_metric("roas", inject_break=True)
    assert "refunds_not_netted" in msg

def test_ctr_drift_signature():
    msg = explain_metric("ctr", inject_break=True)
    assert "raw_clicks_not_billable" in msg

def test_no_drift():
    assert "no_drift" in explain_metric("roas", inject_break=False)
