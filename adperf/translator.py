import re
from adperf.lookml_model import Measure

_REF = re.compile(r"\$\{([A-Za-z0-9_.]+)\}")


def compile_measure(name: str, measures: dict[str, Measure], _seen: frozenset[str] = frozenset()) -> str:
    """Compile a LookML measure into a single SQL aggregate expression."""
    if name in _seen:
        raise ValueError(f"Circular measure reference at {name}")
    measure = measures[name]
    seen = _seen | {name}

    def resolve(match: re.Match) -> str:
        ref = match.group(1)
        if ref == "TABLE":
            # ${TABLE}.col is handled by the wider pattern below; bare TABLE should not occur.
            return "TABLE"
        return "(" + compile_measure(ref, measures, seen) + ")"

    # First strip ${TABLE}. prefixes to bare column names.
    sql = re.sub(r"\$\{TABLE\}\.", "", measure.sql)
    # Then resolve any remaining ${measure} references.
    sql = _REF.sub(resolve, sql)

    if measure.type == "sum":
        return f"sum({sql})"
    if measure.type in ("number", "count"):
        return sql if measure.type == "number" else f"count({sql})"
    raise ValueError(f"Unsupported measure type '{measure.type}' for {name}")
