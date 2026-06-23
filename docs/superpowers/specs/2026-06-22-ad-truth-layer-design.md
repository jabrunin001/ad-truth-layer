# ad-truth-layer — Design Spec

**Target role:** Senior/Staff Analytics Engineer – Monetization, Nextdoor (US Remote)
**Job posting:** https://about.nextdoor.com/careers-list/?gh_jid=7442133
**Stack:** dbt + DuckDB (local engine) · Databricks/Spark SQL (optional target) · LookML · Python (Typer + Pydantic)
**Date:** 2026-06-22

---

## 1. One-line thesis

> A dashboard number that disagrees with the certified model is a bug. This repo
> **fails the build, names the metric, and explains the drift** — while every
> schema and freshness test stays green.

The repo is a runnable **ads-performance analytics layer** whose source of truth is
a set of dbt-certified monetization metrics. Its hero control proves that the
**LookML (Looker) presentation layer agrees with that source of truth**. The
canonical failure: a Looker dashboard silently over-reports **ROAS** because the
LookML measure uses *gross* revenue while the certified model nets **refunds**.
Schema tests can't catch it; the parity gate does.

## 2. Why this design fits the JD

| JD signal (verbatim theme) | How the repo answers it |
| --- | --- |
| "Build datasets and reports that represent the **source of truth** for our key metrics" | `models/semantic/` certified metrics + `adperf parity` proving the BI layer matches them |
| "Experience with **Looker** (preferred)" | Real `lookml/` views + model; parity gate parses and re-derives LookML measures |
| "Keep data sources fresh even while requirements and definitions change… build in **alerting**" | `adperf sla` freshness gate + SLA report + breach alert |
| "Set expectations and **SLAs** on data availability… own communications around SLA performance" | Generated SLA report (markdown) + `alert` command + graceful degradation demo |
| "Advanced knowledge of SQL… in **multiple dialects**" | Each metric templated for DuckDB **and** Databricks/Spark SQL with a parity note |
| "Drive **self-service and data literacy**… documenting data structures and sets" | `adperf catalog` → data dictionary + metric catalog + "how to read these dashboards" guide |
| "Experience working with **ETL/ELT** pipelines" | dbt seed → staging → marts → semantic; orchestration notes |
| "We operate in an **AI-first** environment" | `adperf explain` deterministic drift root-causer + optional local Ollama (never cloud/keys) |
| "Experience working in the **ads or monetization** space" | Entire domain model: campaigns, creatives, impressions, billable clicks, spend, refunds, ROAS |

This piece is **distinct from** the existing `~/Desktop/ad-lakehouse` repo (a
streaming Iceberg/Spark *ingest* spine). This is the **analytics/semantic + BI
modeling layer** that would sit on top — they pair, they don't overlap.

## 3. Constraints (non-negotiable, from the portfolio pattern)

- **Clones-and-runs free.** No warehouse, no credentials, no network. dbt + DuckDB
  is the local engine; Databricks is an **optional** dbt target via env vars only.
- **One memorable control** that demonstrates real engineering judgment (ROAS drift).
- Python **3.11 / 3.12 only** (match prior repos; pin in `.python-version`).
- Deterministic synthetic data (no `random` without a fixed seed) so the proof is
  reproducible and CI-assertable.
- GitHub Actions CI asserts the proof. Public repo, pushed to `jabrunin001`.
- Commits include Claude co-author trailer.

## 4. Architecture

```
seeds (deterministic CSV)
  campaigns · creatives · ad_events · spend · refunds
        │  dbt
        ▼
models/staging/      stg_ad_events · stg_campaigns · stg_creatives · stg_spend · stg_refunds
        │
        ▼
models/marts/        dim_campaign · dim_creative · fct_ad_performance_daily   (grain: campaign × day)
        │
        ▼
models/semantic/     CERTIFIED METRICS = source of truth
                     spend · revenue_net · impressions · billable_clicks
                     ctr · cvr · cpc · cpm · ecpm · roas
        │
        │  ┌─────────────────────────────────────────────────────────────┐
        │  │ lookml/  ad_performance.view.lkml · ad_truth.model.lkml      │
        │  │   measures: spend, revenue, impressions, clicks, ctr, roas… │
        │  └─────────────────────────────────────────────────────────────┘
        ▼
adperf CLI (Typer + Pydantic)
  parity   → parse LookML measures, derive SQL, run on DuckDB, compare to certified marts
  sla      → freshness vs SLA window, emit SLA report + alert on breach
  catalog  → data dictionary + metric catalog from dbt manifest + LookML metadata
  explain  → deterministic drift root-cause (+ optional local Ollama)
  certify  → umbrella: run parity + sla, write evidence/, exit non-zero on any breach
```

### 4.1 Data model (dbt + DuckDB)

- **Seeds** (`seeds/`), deterministic: a small set of campaigns across a date
  window, with impressions, raw clicks, **billable** clicks (raw minus a known
  invalid-click fraction), conversions with revenue, and a `refunds` table that
  claws back a known fraction of conversion revenue.
- **Staging** (`models/staging/`): light typing/renaming views, one per seed.
- **Marts** (`models/marts/`):
  - `dim_campaign`, `dim_creative` — conformed dimensions.
  - `fct_ad_performance_daily` — grain **campaign × day**; additive measures only
    (impressions, raw_clicks, billable_clicks, conversions, spend, gross_revenue,
    refunds). Ratios are **not** stored here — they live in the semantic layer so
    there is exactly one definition.
- **Semantic** (`models/semantic/`): the certified metrics. `revenue_net =
  gross_revenue - refunds`; `roas = revenue_net / spend`; `ctr = billable_clicks /
  impressions`; etc. This layer is the **single source of truth** every downstream
  consumer (including LookML) must agree with.

### 4.2 Hero control — dbt↔LookML parity gate

- `lookml/ad_performance.view.lkml` defines dimensions + measures mirroring the
  semantic layer (`spend`, `revenue`, `impressions`, `clicks`, `conversions`,
  `ctr`, `cvr`, `roas`, …) using standard LookML `measure` blocks with
  `type:` and `sql:`.
- `adperf parity`:
  1. Parses the LookML view (a small, dependency-light LookML reader — see §6).
  2. Extracts each `measure`'s `type` + `sql` and translates it into a SQL
     expression over `fct_ad_performance_daily`.
  3. Runs that SQL on the **same DuckDB warehouse** dbt built.
  4. Computes the corresponding **certified** value from `models/semantic/`.
  5. Compares per metric within a tolerance; **FAIL** if any metric drifts,
     printing `metric · lookml_value · certified_value · variance`.
- **Injectable drift** via a dbt var + CLI flag, mirroring `certified-metrics`'
  `inject_break` toggle:
  - **Hero break — ROAS:** LookML `revenue`/`roas` measure uses **gross** revenue
    (omits the refunds join) while the certified metric uses **net**. Flipping the
    break makes the dashboard over-report ROAS; schema tests stay green; parity
    goes red naming `roas` with variance exactly equal to the refund total's ROAS
    impact.
  - **Second injectable — CTR:** LookML `ctr` counts **raw** clicks while the
    certified metric counts **billable** clicks. Demonstrates the gate is general,
    not hard-coded to one metric.

### 4.3 SLA freshness + alerting

- A per-source SLA config (e.g. `ad_events` must be ≤ N hours stale).
- `adperf sla`: computes freshness from the max event/load timestamp per source vs
  its SLA window; writes `evidence/sla_report.md`; on breach, `adperf sla --alert`
  (or a breach exit code) emits an alert payload (stdout / file) the way a real
  alerting hook would consume it.
- **Demo:** inject a late partition (a dbt var or seed swap) to show the model
  degrading gracefully and the SLA gate going red while metric values remain
  internally consistent.

### 4.4 Multi-dialect SQL parity

- Metric SQL is authored once and rendered for **DuckDB** (local) and
  **Databricks/Spark SQL** (`databricks/`), including Unity Catalog + Delta DDL and
  a Spark SQL version of the semantic metrics.
- `databricks/parity_notes.md` documents the dialect differences and asserts the
  two produce the same numbers on the same inputs (mirrors `certified-metrics`'
  `databricks/` approach). Databricks is an optional dbt target via env vars; the
  repo never requires it to run.

### 4.5 Self-service / data-literacy docs

- `adperf catalog`: reads the dbt `manifest.json` (model + column descriptions and
  tests) and the parsed LookML metadata, and generates:
  - `docs/data_dictionary.md` — every model + column, description, tests.
  - `docs/metric_catalog.md` — every certified metric: definition, grain, formula,
    the LookML measure it maps to, and freshness SLA.
  - `docs/reading-the-dashboards.md` — a short hand-written guide on how a business
    user should read ROAS/CTR/CVR and the gotchas (gross vs net, raw vs billable).

### 4.6 Local AI explainer

- `adperf explain <metric>`: deterministic. When parity breaks, it inspects the
  variance against known signatures (variance == refund total ⇒ `refunds_not_netted`;
  variance == raw-minus-billable click delta ⇒ `raw_clicks_not_billable`) and
  reports the named cause + remediation.
- Optional: if a local **Ollama** endpoint is present, produce a one-paragraph NL
  summary of the same finding. Never cloud, never API keys; absence of Ollama
  degrades silently to the deterministic output.

## 5. CLI surface (`adperf`, Typer + Pydantic)

| Command | Purpose | Exit behavior |
| --- | --- | --- |
| `adperf parity [--inject-break]` | dbt↔LookML metric parity | non-zero on drift |
| `adperf sla [--alert]` | freshness vs SLA, write report | non-zero on breach |
| `adperf catalog` | generate dictionary + metric catalog | 0 |
| `adperf explain <metric>` | root-cause a parity drift | 0 |
| `adperf certify` | run parity + sla, write `evidence/`, summarize | non-zero on any breach |

Pydantic models for: metric definitions, LookML measures, SLA config, parity
results, evidence records.

## 6. Key implementation risks & decisions

- **LookML parsing.** Use a small, well-scoped LookML reader. Preferred: the
  `lkml` PyPI package (pure-Python LookML parser) if it installs cleanly offline in
  CI; otherwise a minimal hand-rolled parser for the subset of `measure`/`dimension`
  blocks this repo uses. Decision recorded in the plan; the subset we use is
  deliberately small (`type`, `sql`, `label`).
- **LookML `sql:` → runnable SQL.** The measures reference Looker field refs like
  `${TABLE}.billable_clicks` and `${impressions}`. The translator resolves
  `${TABLE}` to `fct_ad_performance_daily` and `${measure}` refs to their compiled
  SQL. The supported reference grammar is intentionally limited and documented.
- **Determinism.** All seeds fixed; the refund fraction and invalid-click fraction
  are constants so the injected variance is an exact, assertable number.
- **No ratio storage.** Ratios exist only in the semantic layer to guarantee a
  single definition; the fact table stays additive.

## 7. CI (GitHub Actions)

- `build`: `dbt deps`, seed, `dbt build`, `dbt test` (schema + freshness all green).
- `parity-proof` (the assertion of the thesis):
  1. Clean run → `adperf certify` reports all metrics in parity, SLAs met.
  2. Injected run → `dbt build --vars 'inject_break: true'`; `dbt test` schema +
     freshness **stay green**; `adperf parity --inject-break` **fails** naming
     `roas`; `adperf explain roas` reports `refunds_not_netted`.
  3. Restore clean; assert green again.
- `pytest`: unit tests for the LookML parser, the SQL translator, parity math, SLA
  math, the explainer signatures, and DAG/import sanity.

## 8. Live demo (GitHub Pages)

Static page at `https://jabrunin001.github.io/ad-truth-layer/`: a toggle "inject
LookML drift (gross ROAS)". Off → dashboard tile matches the certified source-of-truth
panel. On → the ROAS tile jumps, a red parity banner appears naming the metric +
variance, and the schema/freshness test row stays green. Mirrors the
`certified-metrics` demo interaction.

## 9. README

- 60-second quickstart (venv → `pip install` → `dbt build` → `adperf certify`).
- "The control in action" copy/paste block reproducing the ROAS drift and recovery.
- **Capability map** table (the §2 table) mapping each JD bullet to a path.
- Link to the live demo and to the `business-value`/why doc.

## 10. Out of scope (YAGNI)

- No live Looker/Looker API integration (offline rule).
- No streaming ingest (that's `ad-lakehouse`).
- No real Databricks requirement (optional target only).
- No cloud AI / API keys.
- No multi-tenant or auth concerns.

## 11. Deliverables checklist

- [ ] dbt project: seeds, staging, marts, semantic, schema + freshness tests
- [ ] `lookml/` views + model with the certified measures
- [ ] `adperf` CLI: parity, sla, catalog, explain, certify
- [ ] Injectable ROAS drift (hero) + CTR drift (second) via dbt var + flag
- [ ] `databricks/` Spark SQL + Unity Catalog + Delta + parity notes
- [ ] Generated docs: data dictionary, metric catalog, reading-the-dashboards
- [ ] `evidence/` artifacts (parity results, SLA report)
- [ ] pytest suite + GitHub Actions (`build`, `parity-proof`, `pytest`)
- [ ] GitHub Pages demo with the drift toggle
- [ ] README with quickstart + capability map; pushed public to `jabrunin001`
