import lkml
from adperf.lookml_model import Measure


def parse_view(path: str) -> dict[str, Measure]:
    """Parse a LookML view file into a dict of measure name -> Measure."""
    with open(path) as f:
        parsed = lkml.load(f)
    views = parsed.get("views", [])
    if not views:
        raise ValueError(f"No view found in {path}")
    view = views[0]
    measures: dict[str, Measure] = {}
    for m in view.get("measures", []):
        sql = m["sql"].strip().rstrip(";").strip()
        measures[m["name"]] = Measure(name=m["name"], type=m["type"], sql=sql)
    return measures
