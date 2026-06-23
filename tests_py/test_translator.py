# tests_py/test_translator.py
from adperf.lookml_model import Measure
from adperf.translator import compile_measure

def _measures():
    return {
        "impressions": Measure(name="impressions", type="sum", sql="${TABLE}.impressions"),
        "billable_clicks": Measure(name="billable_clicks", type="sum", sql="${TABLE}.billable_clicks"),
        "spend": Measure(name="spend", type="sum", sql="${TABLE}.spend"),
        "gross_revenue": Measure(name="gross_revenue", type="sum", sql="${TABLE}.gross_revenue"),
        "refunds": Measure(name="refunds", type="sum", sql="${TABLE}.refunds"),
        "revenue": Measure(name="revenue", type="number", sql="${gross_revenue} - ${refunds}"),
        "roas": Measure(name="roas", type="number", sql="${revenue} / nullif(${spend}, 0)"),
    }

def test_sum_measure():
    assert compile_measure("impressions", _measures()) == "sum(impressions)"

def test_number_measure_substitutes_refs():
    assert compile_measure("revenue", _measures()) == "(sum(gross_revenue)) - (sum(refunds))"

def test_nested_number_measure():
    assert compile_measure("roas", _measures()) == "((sum(gross_revenue)) - (sum(refunds))) / nullif((sum(spend)), 0)"
