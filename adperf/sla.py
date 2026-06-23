import datetime as dt
import pathlib
import yaml
from pydantic import BaseModel
from adperf import warehouse

CONFIG_PATH = pathlib.Path(__file__).resolve().parents[1] / "sla_config.yml"


class SlaResult(BaseModel):
    source: str
    latest: str
    as_of: str
    age_days: int
    max_age_days: int
    ok: bool


def _load_config() -> list[dict]:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)["sources"]


def check_sla(as_of: str | None = None) -> list[SlaResult]:
    results: list[SlaResult] = []
    for src in _load_config():
        latest_str = warehouse.query_str(f"select max({src['date_column']})::varchar from {src['table']}")
        latest = dt.date.fromisoformat(latest_str)
        as_of_date = dt.date.fromisoformat(as_of) if as_of else latest
        age = (as_of_date - latest).days
        ok = age <= src["max_age_days"]
        results.append(SlaResult(
            source=src["source"], latest=latest.isoformat(), as_of=as_of_date.isoformat(),
            age_days=age, max_age_days=src["max_age_days"], ok=ok,
        ))
    return results


def write_report(results: list[SlaResult], path: str) -> None:
    lines = ["# SLA Freshness Report", "", "| Source | Latest | As of | Age (days) | SLA (days) | Status |", "|---|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r.source} | {r.latest} | {r.as_of} | {r.age_days} | {r.max_age_days} | {'OK' if r.ok else 'BREACH'} |")
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(path).write_text("\n".join(lines) + "\n")
