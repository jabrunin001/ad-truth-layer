import json
import pathlib
from adperf.lookml_parser import parse_view
from adperf import warehouse

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "target" / "manifest.json"
LOOKML_VIEW = ROOT / "lookml" / "ad_performance.view.lkml"


def _data_dictionary() -> str:
    manifest = json.loads(MANIFEST.read_text())
    lines = ["# Data Dictionary", "", "Generated from the dbt manifest.", ""]
    for node in manifest["nodes"].values():
        if node["resource_type"] != "model":
            continue
        lines.append(f"## `{node['name']}`")
        lines.append("")
        if node.get("description"):
            lines.append(node["description"])
            lines.append("")
        cols = node.get("columns", {})
        if cols:
            lines.append("| Column | Description |")
            lines.append("|---|---|")
            for col in cols.values():
                lines.append(f"| {col['name']} | {col.get('description', '') or ''} |")
            lines.append("")
    return "\n".join(lines) + "\n"


def _metric_catalog() -> str:
    measures = parse_view(str(LOOKML_VIEW))
    certified = warehouse.certified_values()
    lines = ["# Metric Catalog", "",
             "Each certified metric is the single source of truth. The LookML column shows the matching Looker measure.", "",
             "| Metric | Certified value | LookML measure SQL |", "|---|---|---|"]
    for name in sorted(certified):
        sql = measures[name].sql if name in measures else "_(not surfaced in Looker)_"
        lines.append(f"| {name} | {certified[name]:.5f} | `{sql}` |")
    return "\n".join(lines) + "\n"


def generate() -> tuple[str, str]:
    dictionary = _data_dictionary()
    metrics = _metric_catalog()
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "data_dictionary.md").write_text(dictionary)
    (docs / "metric_catalog.md").write_text(metrics)
    return dictionary, metrics
