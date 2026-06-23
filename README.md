# ad-truth-layer

**A single certified source of truth for ad-performance metrics — with a parity gate that proves every LookML dashboard measure matches it.**

Live demo: <https://jabrunin001.github.io/ad-truth-layer/>

---

## Why this exists

Ad analytics teams routinely discover that the ROAS their BI dashboards show differs from the ROAS in the warehouse. The gap is almost always in derived-measure logic — a LookML `revenue` measure that uses gross revenue instead of net (i.e., refunds not subtracted). `dbt test` can't catch it because the warehouse model is correct; only a direct comparison between the compiled LookML measure and the certified model value will surface the drift.

This repo demonstrates that control end-to-end: seeds → dbt pipeline → certified semantic model → `adperf parity` gate → CI enforcement.

---

## 60-second quickstart

No warehouse, no credentials, no network. A clean run reports all metrics matching the source of truth and all SLAs met.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
dbt deps --profiles-dir . && dbt build --profiles-dir .
adperf certify
```

Expected output:

```
parity: 8/8 metrics match source of truth
sla:    1/1 sources within SLA
CERTIFIED: dashboards match the source of truth and all SLAs are met.
```

---

## The control in action

```bash
# Every LookML measure matches the certified model
adperf parity

# Inject a realistic measure-logic bug (gross ROAS instead of net)
adperf parity --inject-break        # FAILS: revenue, roas, ctr drift from source of truth

# AI explainer names the cause and the exact variance
adperf explain roas --inject-break  # refunds_not_netted — names the root cause + fix

# dbt schema tests stay GREEN — they cannot catch a measure-logic bug
dbt test --profiles-dir .
# (Freshness is checked separately by the Python SLA gate: adperf sla)
```

The injected break swaps the clean `ad_performance.view.lkml` for `ad_performance.broken.view.lkml` (gross revenue in the `revenue` measure), which causes `roas` and `ctr` to drift. The `adperf explain` command calculates that the ROAS over-statement × spend equals the refund total — naming the cause deterministically.

---

## Capability map

| Nextdoor JD signal | What this repo demonstrates | Path |
|---|---|---|
| Source of truth for key metrics | Certified semantic model; every metric defined once, tested, version-controlled | `models/semantic/fct_metrics_certified.sql` |
| Looker / LookML | LookML view parsed, compiled, and compared measure-by-measure against the certified model | `lookml/` + `adperf/lookml_parser.py` + `adperf/parity.py` |
| Keep data fresh as definitions change / alerting on SLA | SLA config + freshness check + `adperf sla --alert` writes breach alerts | `sla_config.yml` + `adperf/sla.py` + `evidence/sla_report.md` |
| Advanced SQL in multiple dialects | Identical metric logic in DuckDB and Databricks/Spark SQL; dialect diff documented | `databricks/metrics_certified_spark.sql` + `databricks/parity_notes.md` |
| Self-service and data literacy / documenting data structures | CLI-generated data dictionary and metric catalog; dashboard reading guide | `adperf catalog` → `docs/data_dictionary.md`, `docs/metric_catalog.md`, `docs/reading-the-dashboards.md` |
| ETL/ELT pipelines | Full dbt lineage: seed → staging → marts → semantic | `seeds/` → `models/staging/` → `models/marts/` → `models/semantic/` |
| Ads or monetization space | Ad model covering campaigns, creatives, impressions, billable clicks, spend, refunds, ROAS | `seeds/ad_events_daily.csv`, `models/marts/fct_ad_performance_daily.sql` |
| AI-first environment | `adperf explain` gives deterministic drift root-cause analysis — no cloud calls or API keys required | `adperf/explain.py` |

---

## How it's built

```
seeds/                      → raw ad events, campaigns, creatives, refunds
models/staging/             → typed, renamed staging views
models/marts/               → fct_ad_performance_daily, dim_campaign, dim_creative
models/semantic/            → fct_metrics_certified (the source of truth)
lookml/                     → ad_performance.view.lkml (clean) + .broken.view.lkml (drift demo)
adperf/                     → Python CLI: parity, certify, sla, catalog, explain
databricks/                 → Spark SQL equivalents + dialect notes
evidence/                   → parity_results.json, sla_report.md (written on each certify run)
docs/                       → data_dictionary.md, metric_catalog.md, reading-the-dashboards.md
```

See [`docs/business-value.md`](docs/business-value.md) for the monetization argument and [`docs/reading-the-dashboards.md`](docs/reading-the-dashboards.md) for how to interpret each metric tile.

---

## Running the tests

```bash
pytest tests_py -v      # 20 tests, all green
dbt test --profiles-dir .
```

CI (`.github/workflows/`) runs `dbt build`, `pytest`, `adperf certify`, and asserts that `adperf parity --inject-break` exits non-zero.
