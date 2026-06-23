from adperf.parity import run_parity
from adperf import warehouse

TOL = 1e-3


def explain_metric(metric: str, inject_break: bool = False) -> str:
    results = {r.metric: r for r in run_parity(inject_break=inject_break)}
    if metric not in results:
        return f"{metric}: unknown metric (not compared)."
    r = results[metric]
    if r.ok:
        return f"{metric}: no_drift — LookML matches the certified value ({r.certified_value:.5f})."

    spend = warehouse.query_scalar(f"select sum(spend) from {warehouse.FACT_TABLE}")
    impressions = warehouse.query_scalar(f"select sum(impressions) from {warehouse.FACT_TABLE}")
    refunds = warehouse.query_scalar(f"select sum(refunds) from {warehouse.FACT_TABLE}")
    raw = warehouse.query_scalar(f"select sum(raw_clicks) from {warehouse.FACT_TABLE}")
    billable = warehouse.query_scalar(f"select sum(billable_clicks) from {warehouse.FACT_TABLE}")

    if metric == "roas" and abs(r.variance * spend - refunds) < TOL:
        return (f"roas: refunds_not_netted — the LookML revenue measure omits refunds. "
                f"Over-statement {r.variance:+.5f} ROAS × spend {spend:.0f} = {r.variance*spend:.0f}, "
                f"exactly the refund total ({refunds:.0f}). Fix: subtract ${{refunds}} in the LookML revenue measure.")
    if metric == "ctr" and abs(r.variance * impressions - (raw - billable)) < TOL:
        return (f"ctr: raw_clicks_not_billable — the LookML ctr uses raw clicks. "
                f"Over-statement {r.variance:+.5f} × impressions {impressions:.0f} = {r.variance*impressions:.0f}, "
                f"the invalid-click count ({raw-billable:.0f}). Fix: use ${{billable_clicks}} in the LookML ctr measure.")
    return f"{metric}: drift of {r.variance:+.5f} with no known signature; inspect the LookML measure SQL."
