import pathlib
from pydantic import BaseModel
from adperf.lookml_parser import parse_view
from adperf.translator import compile_measure
from adperf import warehouse

LOOKML_DIR = pathlib.Path(__file__).resolve().parents[1] / "lookml"
# certified metric name -> LookML measure name
METRIC_TO_MEASURE = {
    "impressions": "impressions",
    "billable_clicks": "billable_clicks",
    "spend": "spend",
    "gross_revenue": "gross_revenue",
    "refunds": "refunds",
    "revenue": "revenue",
    "roas": "roas",
    "ctr": "ctr",
}


class ParityResult(BaseModel):
    metric: str
    lookml_value: float
    certified_value: float
    variance: float
    ok: bool


def _view_path(inject_break: bool) -> str:
    name = "ad_performance.broken.view.lkml" if inject_break else "ad_performance.view.lkml"
    return str(LOOKML_DIR / name)


def run_parity(inject_break: bool = False, tolerance: float = 1e-6) -> list[ParityResult]:
    measures = parse_view(_view_path(inject_break))
    certified = warehouse.certified_values()
    results: list[ParityResult] = []
    for metric_name, measure_name in METRIC_TO_MEASURE.items():
        if metric_name not in certified or measure_name not in measures:
            continue
        sql = compile_measure(measure_name, measures)
        lookml_value = warehouse.query_scalar(f"select {sql} from {warehouse.FACT_TABLE}")
        certified_value = certified[metric_name]
        variance = lookml_value - certified_value
        ok = abs(variance) <= tolerance
        results.append(ParityResult(
            metric=metric_name, lookml_value=lookml_value,
            certified_value=certified_value, variance=variance, ok=ok,
        ))
    return results
