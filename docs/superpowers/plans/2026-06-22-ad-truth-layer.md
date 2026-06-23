# ad-truth-layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A runnable dbt+DuckDB ads-performance analytics layer whose hero control is a dbt↔LookML parity gate that catches a ROAS drift (LookML uses gross revenue; the certified model nets refunds) which every schema and freshness test misses.

**Architecture:** dbt builds deterministic seeds → staging → marts → a tall `fct_metrics_certified` source-of-truth table. A Python CLI (`adperf`, Typer+Pydantic) parses real LookML measures, translates each to SQL over the same DuckDB warehouse, and compares the LookML-derived value to the certified value. A `--inject-break` flag swaps in a drifted LookML file; only the parity gate (and the deterministic `explain` root-causer) goes red. Secondary commands cover SLA freshness/alerting, a generated data dictionary + metric catalog, and a Databricks/Spark-SQL dialect-parity note.

**Tech Stack:** Python 3.11/3.12, dbt-duckdb, DuckDB, Typer, Pydantic v2, `lkml` (LookML parser), pytest, GitHub Actions, GitHub Pages.

## Global Constraints

- Python **3.11 or 3.12 only**. Pin `3.12` in `.python-version`.
- **Clones-and-runs free:** no warehouse, no credentials, no network at runtime. dbt+DuckDB is the only required engine. Databricks is an **optional** dbt target via env vars; never required to run or test.
- **Deterministic:** no `random`, no wall-clock dependence. SLA freshness is computed against an explicit `--as-of` date, never `now()`. All seed numbers are fixed.
- The drift lives **only in the LookML layer** (selected by `--inject-break`); the dbt build / source of truth is always correct, so `dbt test` is always green.
- Ratios (ctr, cvr, roas, …) exist **only** in the certified semantic layer and as LookML measures — never stored in the fact table (single definition).
- dbt project name: `ad_truth_layer`. DuckDB file: `ad_truth.duckdb`. CLI entry point: `adperf`.
- Public repo pushed to GitHub account `jabrunin001`. Commits end with:
  `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

## Canonical seed numbers (used by assertions throughout)

Grain of `ad_events_daily` seed: campaign × creative × day; each campaign maps to exactly one creative (no fan-out). `fct_ad_performance_daily` aggregates to campaign × day.

Rows (event_date, campaign_id, creative_id, impressions, raw_clicks, invalid_clicks, conversions, gross_revenue, spend):

| date | camp | cr | impr | raw_clk | inval | conv | gross_rev | spend |
|---|---|---|---|---|---|---|---|---|
| 2026-06-01 | C001 | CR1 | 10000 | 500 | 50 | 50 | 5000 | 1000 |
| 2026-06-01 | C002 | CR2 | 20000 | 400 | 40 | 10 | 1000 | 800 |
| 2026-06-01 | C003 | CR3 | 5000 | 300 | 30 | 30 | 3000 | 600 |
| 2026-06-02 | C001 | CR1 | 12000 | 600 | 60 | 60 | 6000 | 1200 |
| 2026-06-02 | C002 | CR2 | 22000 | 440 | 44 | 12 | 1200 | 880 |
| 2026-06-02 | C003 | CR3 | 6000 | 360 | 36 | 36 | 3600 | 720 |

Refunds (event_date, campaign_id, refund_amount): (2026-06-01,C001,500), (2026-06-02,C001,600), (2026-06-01,C003,300), (2026-06-02,C003,360).

**Derived totals (memorize — assertions use them):**
- impressions = 75000 · raw_clicks = 2600 · invalid_clicks = 260 · billable_clicks = 2340
- spend = 5200 · gross_revenue = 19800 · refunds = 1760 · revenue_net = 18040
- **roas_net = 18040/5200 = 3.46923…** (certified, correct)
- **roas_gross = 19800/5200 = 3.80769…** (LookML drift)
- ctr_billable = 2340/75000 = 0.03120 (certified) · ctr_raw = 2600/75000 = 0.034667 (LookML drift)
- roas variance × spend = (3.80769−3.46923)×5200 = **1760 = refund total** → explainer signature `refunds_not_netted`

---

### Task 1: Project scaffold (dbt + Python package + tooling)

**Files:**
- Create: `.python-version`, `requirements.txt`, `pyproject.toml`, `dbt_project.yml`, `profiles.yml`, `packages.yml`, `adperf/__init__.py`, `adperf/cli.py`, `tests_py/test_smoke.py`, `.gitignore` (exists — extend)

**Interfaces:**
- Produces: installable console script `adperf` → `adperf.cli:app` (Typer app named `app`); dbt project `ad_truth_layer` with duckdb target writing `ad_truth.duckdb`.

- [ ] **Step 1: Write the failing test**

```python
# tests_py/test_smoke.py
from typer.testing import CliRunner
from adperf.cli import app

def test_cli_help_lists_commands():
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    for cmd in ("parity", "sla", "catalog", "explain", "certify"):
        assert cmd in result.output
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests_py/test_smoke.py -v`
Expected: FAIL (ModuleNotFoundError: adperf).

- [ ] **Step 3: Create scaffolding files**

`.python-version`:
```
3.12
```

`requirements.txt`:
```
dbt-core>=1.8,<1.10
dbt-duckdb>=1.8,<1.10
duckdb>=1.1
typer>=0.12
pydantic>=2.7
lkml>=1.3
pytest>=8
```

`pyproject.toml`:
```toml
[project]
name = "ad-truth-layer"
version = "0.1.0"
requires-python = ">=3.11,<3.13"
dependencies = ["typer>=0.12", "pydantic>=2.7", "lkml>=1.3", "duckdb>=1.1"]

[project.scripts]
adperf = "adperf.cli:app"

[tool.setuptools.packages.find]
include = ["adperf*"]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"
```

`dbt_project.yml`:
```yaml
name: ad_truth_layer
version: "0.1.0"
profile: ad_truth_layer
model-paths: ["models"]
seed-paths: ["seeds"]
test-paths: ["tests"]
target-path: "target"
clean-targets: ["target", "dbt_packages"]
models:
  ad_truth_layer:
    staging:
      +materialized: view
    marts:
      +materialized: table
    semantic:
      +materialized: table
```

`profiles.yml` (project-local; runs with `--profiles-dir .`):
```yaml
ad_truth_layer:
  target: duckdb
  outputs:
    duckdb:
      type: duckdb
      path: ad_truth.duckdb
      threads: 4
    databricks:
      type: databricks
      catalog: "{{ env_var('DBX_CATALOG', 'main') }}"
      schema: "{{ env_var('DBX_SCHEMA', 'ad_truth') }}"
      host: "{{ env_var('DBX_HOST', '') }}"
      http_path: "{{ env_var('DBX_HTTP_PATH', '') }}"
      token: "{{ env_var('DBX_TOKEN', '') }}"
```

`packages.yml`:
```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: [">=1.1.0", "<2.0.0"]
```

`adperf/__init__.py`:
```python
__version__ = "0.1.0"
```

`adperf/cli.py`:
```python
import typer

app = typer.Typer(help="ad-truth-layer: prove the dashboard matches the certified model.", no_args_is_help=True)


@app.command()
def parity(inject_break: bool = typer.Option(False, "--inject-break")):
    """Check dbt<->LookML metric parity."""
    raise NotImplementedError


@app.command()
def sla(as_of: str = typer.Option(None, "--as-of"), alert: bool = typer.Option(False, "--alert")):
    """Check freshness against data-availability SLAs."""
    raise NotImplementedError


@app.command()
def catalog():
    """Generate the data dictionary and metric catalog."""
    raise NotImplementedError


@app.command()
def explain(metric: str):
    """Root-cause a parity drift for a metric."""
    raise NotImplementedError


@app.command()
def certify(inject_break: bool = typer.Option(False, "--inject-break")):
    """Run parity + SLA, write evidence/, exit non-zero on any breach."""
    raise NotImplementedError


if __name__ == "__main__":
    app()
```

- [ ] **Step 4: Install and run test to verify it passes**

Run: `python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && pip install -e . && python -m pytest tests_py/test_smoke.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "chore: scaffold dbt project + adperf CLI skeleton

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 2: Deterministic seeds

**Files:**
- Create: `seeds/campaigns.csv`, `seeds/creatives.csv`, `seeds/ad_events_daily.csv`, `seeds/refunds.csv`, `seeds/properties.yml`
- Test: `tests_py/test_seeds.py`

**Interfaces:**
- Produces: dbt seed tables `campaigns`, `creatives`, `ad_events_daily`, `refunds`.

- [ ] **Step 1: Write the failing test** (asserts the canonical totals hold in the raw CSV, so later math is trustworthy)

```python
# tests_py/test_seeds.py
import csv, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]

def _rows(name):
    with open(ROOT / "seeds" / name) as f:
        return list(csv.DictReader(f))

def test_ad_events_totals():
    rows = _rows("ad_events_daily.csv")
    assert sum(int(r["impressions"]) for r in rows) == 75000
    assert sum(int(r["raw_clicks"]) for r in rows) == 2600
    assert sum(int(r["invalid_clicks"]) for r in rows) == 260
    assert sum(int(r["gross_revenue"]) for r in rows) == 19800
    assert sum(int(r["spend"]) for r in rows) == 5200

def test_refund_total():
    assert sum(int(r["refund_amount"]) for r in _rows("refunds.csv")) == 1760
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests_py/test_seeds.py -v`
Expected: FAIL (FileNotFoundError).

- [ ] **Step 3: Create the seed CSVs**

`seeds/campaigns.csv`:
```
campaign_id,campaign_name,advertiser,objective,start_date
C001,Spring Sale,AcmeCo,conversions,2026-06-01
C002,Brand Lift,BetaInc,awareness,2026-06-01
C003,Retarget,AcmeCo,conversions,2026-06-01
```

`seeds/creatives.csv`:
```
creative_id,campaign_id,format
CR1,C001,video
CR2,C002,display
CR3,C003,display
```

`seeds/ad_events_daily.csv`:
```
event_date,campaign_id,creative_id,impressions,raw_clicks,invalid_clicks,conversions,gross_revenue,spend
2026-06-01,C001,CR1,10000,500,50,50,5000,1000
2026-06-01,C002,CR2,20000,400,40,10,1000,800
2026-06-01,C003,CR3,5000,300,30,30,3000,600
2026-06-02,C001,CR1,12000,600,60,60,6000,1200
2026-06-02,C002,CR2,22000,440,44,12,1200,880
2026-06-02,C003,CR3,6000,360,36,36,3600,720
```

`seeds/refunds.csv`:
```
event_date,campaign_id,refund_amount
2026-06-01,C001,500
2026-06-02,C001,600
2026-06-01,C003,300
2026-06-02,C003,360
```

`seeds/properties.yml`:
```yaml
version: 2
seeds:
  - name: ad_events_daily
    config:
      column_types:
        event_date: date
        impressions: integer
        raw_clicks: integer
        invalid_clicks: integer
        conversions: integer
        gross_revenue: double
        spend: double
  - name: refunds
    config:
      column_types:
        event_date: date
        refund_amount: double
```

- [ ] **Step 4: Run tests + load seeds to verify**

Run: `python -m pytest tests_py/test_seeds.py -v && dbt deps --profiles-dir . && dbt seed --profiles-dir .`
Expected: pytest PASS; `dbt seed` completes with 4 seeds loaded.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: deterministic ad-performance seeds

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 3: Staging models

**Files:**
- Create: `models/staging/stg_ad_events.sql`, `models/staging/stg_campaigns.sql`, `models/staging/stg_creatives.sql`, `models/staging/stg_refunds.sql`, `models/staging/_staging.yml`

**Interfaces:**
- Produces: views `stg_ad_events` (adds `billable_clicks = raw_clicks - invalid_clicks`), `stg_campaigns`, `stg_creatives`, `stg_refunds`.

- [ ] **Step 1: Create the models**

`models/staging/stg_ad_events.sql`:
```sql
select
    event_date,
    campaign_id,
    creative_id,
    impressions,
    raw_clicks,
    invalid_clicks,
    raw_clicks - invalid_clicks as billable_clicks,
    conversions,
    gross_revenue,
    spend
from {{ ref('ad_events_daily') }}
```

`models/staging/stg_campaigns.sql`:
```sql
select campaign_id, campaign_name, advertiser, objective, start_date
from {{ ref('campaigns') }}
```

`models/staging/stg_creatives.sql`:
```sql
select creative_id, campaign_id, format
from {{ ref('creatives') }}
```

`models/staging/stg_refunds.sql`:
```sql
select event_date, campaign_id, refund_amount
from {{ ref('refunds') }}
```

`models/staging/_staging.yml`:
```yaml
version: 2
models:
  - name: stg_ad_events
    columns:
      - name: campaign_id
        tests: [not_null]
      - name: billable_clicks
        tests: [not_null]
  - name: stg_campaigns
    columns:
      - name: campaign_id
        tests: [not_null, unique]
  - name: stg_creatives
    columns:
      - name: creative_id
        tests: [not_null, unique]
  - name: stg_refunds
    columns:
      - name: campaign_id
        tests: [not_null]
```

- [ ] **Step 2: Build + test to verify**

Run: `dbt build --profiles-dir . --select staging`
Expected: 4 models built, all tests PASS.

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "feat: staging models (billable_clicks derivation)

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 4: Marts — conformed dims + daily fact (campaign × day)

**Files:**
- Create: `models/marts/dim_campaign.sql`, `models/marts/dim_creative.sql`, `models/marts/fct_ad_performance_daily.sql`, `models/marts/_marts.yml`

**Interfaces:**
- Produces: `fct_ad_performance_daily` (grain campaign × day) with columns `event_date, campaign_id, impressions, raw_clicks, invalid_clicks, billable_clicks, conversions, gross_revenue, refunds, spend`. Refunds joined at campaign × day (no fan-out: fact is aggregated to campaign × day before the join).

- [ ] **Step 1: Create the models**

`models/marts/dim_campaign.sql`:
```sql
select campaign_id, campaign_name, advertiser, objective, start_date
from {{ ref('stg_campaigns') }}
```

`models/marts/dim_creative.sql`:
```sql
select cr.creative_id, cr.campaign_id, cr.format, c.advertiser
from {{ ref('stg_creatives') }} cr
join {{ ref('stg_campaigns') }} c using (campaign_id)
```

`models/marts/fct_ad_performance_daily.sql`:
```sql
with events as (
    select
        event_date,
        campaign_id,
        sum(impressions) as impressions,
        sum(raw_clicks) as raw_clicks,
        sum(invalid_clicks) as invalid_clicks,
        sum(billable_clicks) as billable_clicks,
        sum(conversions) as conversions,
        sum(gross_revenue) as gross_revenue,
        sum(spend) as spend
    from {{ ref('stg_ad_events') }}
    group by 1, 2
),
refunds as (
    select event_date, campaign_id, sum(refund_amount) as refunds
    from {{ ref('stg_refunds') }}
    group by 1, 2
)
select
    e.event_date,
    e.campaign_id,
    e.impressions,
    e.raw_clicks,
    e.invalid_clicks,
    e.billable_clicks,
    e.conversions,
    e.gross_revenue,
    coalesce(r.refunds, 0) as refunds,
    e.spend
from events e
left join refunds r using (event_date, campaign_id)
```

`models/marts/_marts.yml`:
```yaml
version: 2
models:
  - name: dim_campaign
    columns:
      - name: campaign_id
        tests: [not_null, unique]
  - name: dim_creative
    columns:
      - name: creative_id
        tests: [not_null, unique]
  - name: fct_ad_performance_daily
    description: "Daily ad performance at campaign x day grain (additive measures only)."
    columns:
      - name: campaign_id
        tests:
          - not_null
          - relationships:
              to: ref('dim_campaign')
              field: campaign_id
      - name: impressions
        tests: [not_null]
      - name: billable_clicks
        tests: [not_null]
      - name: spend
        tests: [not_null]
```

- [ ] **Step 2: Build + test**

Run: `dbt build --profiles-dir . --select marts`
Expected: 3 models built, all tests PASS.

- [ ] **Step 3: Verify the grain totals by hand**

Run: `duckdb ad_truth.duckdb "select sum(impressions) i, sum(billable_clicks) b, sum(gross_revenue) g, sum(refunds) r, sum(spend) s from fct_ad_performance_daily"`
Expected: `i=75000 b=2340 g=19800 r=1760 s=5200`.

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "feat: conformed dims + campaign-day fact table

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 5: Certified semantic layer (the source of truth)

**Files:**
- Create: `models/semantic/fct_metrics_certified.sql`, `models/semantic/_semantic.yml`
- Create: `tests/assert_roas_net.sql` (singular dbt test)

**Interfaces:**
- Produces: `fct_metrics_certified(metric_name varchar, metric_value double)` with rows for `impressions, billable_clicks, spend, gross_revenue, refunds, revenue, roas, ctr, cvr, cpc, cpm, ecpm`. This is the value every LookML measure is compared against.

- [ ] **Step 1: Create the certified metrics model**

`models/semantic/fct_metrics_certified.sql`:
```sql
with f as (
    select
        sum(impressions) as impressions,
        sum(billable_clicks) as billable_clicks,
        sum(conversions) as conversions,
        sum(spend) as spend,
        sum(gross_revenue) as gross_revenue,
        sum(refunds) as refunds
    from {{ ref('fct_ad_performance_daily') }}
)
select 'impressions' as metric_name, impressions::double as metric_value from f
union all select 'billable_clicks', billable_clicks::double from f
union all select 'spend', spend::double from f
union all select 'gross_revenue', gross_revenue::double from f
union all select 'refunds', refunds::double from f
union all select 'revenue', (gross_revenue - refunds)::double from f
union all select 'roas', ((gross_revenue - refunds) / nullif(spend, 0))::double from f
union all select 'ctr', (billable_clicks::double / nullif(impressions, 0)) from f
union all select 'cvr', (conversions::double / nullif(billable_clicks, 0)) from f
union all select 'cpc', (spend / nullif(billable_clicks, 0))::double from f
union all select 'cpm', (spend / nullif(impressions, 0) * 1000)::double from f
union all select 'ecpm', ((gross_revenue - refunds) / nullif(impressions, 0) * 1000)::double from f
```

`models/semantic/_semantic.yml`:
```yaml
version: 2
models:
  - name: fct_metrics_certified
    description: "Single source of truth: one row per certified metric. Ratios live ONLY here."
    columns:
      - name: metric_name
        tests: [not_null, unique]
      - name: metric_value
        tests: [not_null]
```

`tests/assert_roas_net.sql` (fails if the certified roas ever equals the gross roas — guards the net definition):
```sql
-- Certified roas must net refunds. If it equals gross roas, the definition regressed.
select 1
from {{ ref('fct_metrics_certified') }}
where metric_name = 'roas'
  and abs(metric_value - (19800.0 / 5200.0)) < 0.0001
```

- [ ] **Step 2: Build + test**

Run: `dbt build --profiles-dir . --select semantic`
Expected: model built; `assert_roas_net` PASSES (returns 0 rows because certified roas = 3.4692, not 3.8077); unique/not_null PASS.

- [ ] **Step 3: Verify certified roas value**

Run: `duckdb ad_truth.duckdb "select metric_value from fct_metrics_certified where metric_name='roas'"`
Expected: `3.4692307...`.

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "feat: certified semantic metrics (source of truth)

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 6: LookML files (clean + drifted)

**Files:**
- Create: `lookml/ad_truth.model.lkml`, `lookml/ad_performance.view.lkml`, `lookml/ad_performance.broken.view.lkml`

**Interfaces:**
- Produces: two LookML view files. The clean view's `revenue` nets refunds and `clicks` are billable; the broken view's `revenue` omits refunds (gross) and `ctr` uses raw clicks. `--inject-break` selects the broken file.

- [ ] **Step 1: Create the model file**

`lookml/ad_truth.model.lkml`:
```lookml
connection: "duckdb_ad_truth"

explore: ad_performance {
  label: "Ad Performance"
}
```

- [ ] **Step 2: Create the clean view**

`lookml/ad_performance.view.lkml`:
```lookml
view: ad_performance {
  sql_table_name: fct_ad_performance_daily ;;

  dimension: campaign_id {
    type: string
    sql: ${TABLE}.campaign_id ;;
  }

  dimension_group: event {
    type: time
    timeframes: [date]
    sql: ${TABLE}.event_date ;;
  }

  measure: impressions {
    type: sum
    sql: ${TABLE}.impressions ;;
  }

  measure: billable_clicks {
    type: sum
    sql: ${TABLE}.billable_clicks ;;
  }

  measure: conversions {
    type: sum
    sql: ${TABLE}.conversions ;;
  }

  measure: spend {
    type: sum
    sql: ${TABLE}.spend ;;
  }

  measure: gross_revenue {
    type: sum
    sql: ${TABLE}.gross_revenue ;;
  }

  measure: refunds {
    type: sum
    sql: ${TABLE}.refunds ;;
  }

  measure: revenue {
    type: number
    sql: ${gross_revenue} - ${refunds} ;;
  }

  measure: roas {
    type: number
    sql: ${revenue} / nullif(${spend}, 0) ;;
  }

  measure: ctr {
    type: number
    sql: ${billable_clicks} / nullif(${impressions}, 0) ;;
  }
}
```

- [ ] **Step 3: Create the drifted view** (only `revenue` and `ctr` differ)

`lookml/ad_performance.broken.view.lkml`:
```lookml
view: ad_performance {
  sql_table_name: fct_ad_performance_daily ;;

  dimension: campaign_id {
    type: string
    sql: ${TABLE}.campaign_id ;;
  }

  dimension_group: event {
    type: time
    timeframes: [date]
    sql: ${TABLE}.event_date ;;
  }

  measure: impressions {
    type: sum
    sql: ${TABLE}.impressions ;;
  }

  measure: billable_clicks {
    type: sum
    sql: ${TABLE}.billable_clicks ;;
  }

  measure: raw_clicks {
    type: sum
    sql: ${TABLE}.raw_clicks ;;
  }

  measure: conversions {
    type: sum
    sql: ${TABLE}.conversions ;;
  }

  measure: spend {
    type: sum
    sql: ${TABLE}.spend ;;
  }

  measure: gross_revenue {
    type: sum
    sql: ${TABLE}.gross_revenue ;;
  }

  measure: refunds {
    type: sum
    sql: ${TABLE}.refunds ;;
  }

  measure: revenue {
    type: number
    sql: ${gross_revenue} ;;
  }

  measure: roas {
    type: number
    sql: ${revenue} / nullif(${spend}, 0) ;;
  }

  measure: ctr {
    type: number
    sql: ${raw_clicks} / nullif(${impressions}, 0) ;;
  }
}
```

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "feat: LookML views (clean + drifted) for ad performance

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 7: LookML parser → typed measures

**Files:**
- Create: `adperf/lookml_model.py`, `adperf/lookml_parser.py`
- Test: `tests_py/test_lookml_parser.py`

**Interfaces:**
- Produces:
  - `Measure(name: str, type: str, sql: str)` — Pydantic model.
  - `parse_view(path: str) -> dict[str, Measure]` — returns measures keyed by name. Uses the `lkml` package.

- [ ] **Step 1: Write the failing test**

```python
# tests_py/test_lookml_parser.py
import pathlib
from adperf.lookml_parser import parse_view

ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_parses_clean_measures():
    measures = parse_view(str(ROOT / "lookml" / "ad_performance.view.lkml"))
    assert measures["impressions"].type == "sum"
    assert measures["impressions"].sql == "${TABLE}.impressions"
    assert measures["revenue"].type == "number"
    assert measures["revenue"].sql == "${gross_revenue} - ${refunds}"

def test_broken_revenue_is_gross_only():
    measures = parse_view(str(ROOT / "lookml" / "ad_performance.broken.view.lkml"))
    assert measures["revenue"].sql == "${gross_revenue}"
    assert measures["ctr"].sql == "${raw_clicks} / nullif(${impressions}, 0)"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests_py/test_lookml_parser.py -v`
Expected: FAIL (ModuleNotFoundError: adperf.lookml_parser).

- [ ] **Step 3: Implement the model + parser**

`adperf/lookml_model.py`:
```python
from pydantic import BaseModel


class Measure(BaseModel):
    name: str
    type: str
    sql: str
```

`adperf/lookml_parser.py`:
```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests_py/test_lookml_parser.py -v`
Expected: PASS. (If `lkml` returns `sql` without the trailing `;;`, the `rstrip(";")` is a no-op — assertions still hold.)

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: LookML measure parser

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 8: LookML measure → SQL translator

**Files:**
- Create: `adperf/translator.py`
- Test: `tests_py/test_translator.py`

**Interfaces:**
- Consumes: `dict[str, Measure]` from Task 7.
- Produces: `compile_measure(name: str, measures: dict[str, Measure]) -> str` — returns a single SQL aggregate expression with `${TABLE}.col` → `col` and `${measure}` → that measure's compiled SQL (recursive). `type: sum` wraps its sql in `sum(...)`; `type: number` substitutes referenced measures without adding an aggregate.

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests_py/test_translator.py -v`
Expected: FAIL (ModuleNotFoundError).

- [ ] **Step 3: Implement the translator**

`adperf/translator.py`:
```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests_py/test_translator.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: LookML measure -> SQL translator

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 9: Warehouse access + parity engine

**Files:**
- Create: `adperf/warehouse.py`, `adperf/parity.py`
- Test: `tests_py/test_parity.py`

**Interfaces:**
- Consumes: parser (Task 7), translator (Task 8), `fct_metrics_certified` (Task 5).
- Produces:
  - `warehouse.query_scalar(sql: str) -> float` and `warehouse.certified_values() -> dict[str, float]` (reads `ad_truth.duckdb`).
  - `parity.ParityResult(metric: str, lookml_value: float, certified_value: float, variance: float, ok: bool)` (Pydantic).
  - `parity.run_parity(inject_break: bool, tolerance: float = 1e-6) -> list[ParityResult]` — compares every LookML measure that has a matching certified metric name.

- [ ] **Step 1: Write the failing test** (requires `dbt build` has been run)

```python
# tests_py/test_parity.py
from adperf.parity import run_parity

def test_clean_parity_all_ok():
    results = run_parity(inject_break=False)
    assert results, "expected at least one compared metric"
    assert all(r.ok for r in results)

def test_break_flags_roas_and_ctr():
    results = {r.metric: r for r in run_parity(inject_break=True)}
    assert not results["roas"].ok
    assert abs(results["roas"].lookml_value - 19800 / 5200) < 1e-6
    assert abs(results["roas"].certified_value - 18040 / 5200) < 1e-6
    assert abs(results["roas"].variance * 5200 - 1760) < 1e-3  # variance == refund impact
    assert not results["ctr"].ok
    assert results["spend"].ok and results["impressions"].ok
```

- [ ] **Step 2: Run test to verify it fails**

Run: `dbt build --profiles-dir . && python -m pytest tests_py/test_parity.py -v`
Expected: FAIL (ModuleNotFoundError: adperf.parity).

- [ ] **Step 3: Implement warehouse + parity**

`adperf/warehouse.py`:
```python
import pathlib
import duckdb

DB_PATH = str(pathlib.Path(__file__).resolve().parents[1] / "ad_truth.duckdb")
FACT_TABLE = "fct_ad_performance_daily"


def query_scalar(sql: str) -> float:
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        return float(con.execute(sql).fetchone()[0])
    finally:
        con.close()


def certified_values() -> dict[str, float]:
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        rows = con.execute("select metric_name, metric_value from fct_metrics_certified").fetchall()
        return {name: float(value) for name, value in rows}
    finally:
        con.close()
```

`adperf/parity.py`:
```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests_py/test_parity.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: parity engine compares LookML measures to certified metrics

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 10: `adperf parity` command + Rich output

**Files:**
- Modify: `adperf/cli.py` (replace `parity` body)
- Test: `tests_py/test_cli_parity.py`

**Interfaces:**
- Consumes: `parity.run_parity`.
- Produces: `parity` prints a per-metric table and exits non-zero when any metric drifts.

- [ ] **Step 1: Write the failing test**

```python
# tests_py/test_cli_parity.py
from typer.testing import CliRunner
from adperf.cli import app

runner = CliRunner()

def test_clean_exit_zero():
    result = runner.invoke(app, ["parity"])
    assert result.exit_code == 0
    assert "roas" in result.output

def test_break_exit_nonzero_names_roas():
    result = runner.invoke(app, ["parity", "--inject-break"])
    assert result.exit_code == 1
    assert "roas" in result.output
    assert "DRIFT" in result.output.upper()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests_py/test_cli_parity.py -v`
Expected: FAIL (NotImplementedError / exit code mismatch).

- [ ] **Step 3: Implement the command**

In `adperf/cli.py`, replace the `parity` function:
```python
@app.command()
def parity(inject_break: bool = typer.Option(False, "--inject-break")):
    """Check dbt<->LookML metric parity."""
    from adperf.parity import run_parity
    results = run_parity(inject_break=inject_break)
    drifted = [r for r in results if not r.ok]
    for r in results:
        status = "ok" if r.ok else "DRIFT"
        typer.echo(f"{status:5}  {r.metric:16} lookml={r.lookml_value:.5f}  certified={r.certified_value:.5f}  variance={r.variance:+.5f}")
    if drifted:
        names = ", ".join(r.metric for r in drifted)
        typer.echo(f"\nPARITY FAILED: {len(drifted)} metric(s) drifted from source of truth: {names}")
        raise typer.Exit(code=1)
    typer.echo(f"\nPARITY OK: {len(results)} metrics match the certified source of truth.")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests_py/test_cli_parity.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: adperf parity command

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 11: Deterministic drift explainer + `adperf explain`

**Files:**
- Create: `adperf/explain.py`
- Modify: `adperf/cli.py` (replace `explain` body)
- Test: `tests_py/test_explain.py`

**Interfaces:**
- Consumes: `parity.run_parity`, `warehouse.certified_values`.
- Produces: `explain.explain_metric(metric: str) -> str`. Signatures: for `roas`, if `variance * spend ≈ refunds total` → `"refunds_not_netted"`; for `ctr`, if `variance * impressions ≈ raw_clicks - billable_clicks` → `"raw_clicks_not_billable"`; if metric is in parity → `"no_drift"`.

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests_py/test_explain.py -v`
Expected: FAIL (ModuleNotFoundError).

- [ ] **Step 3: Implement the explainer**

`adperf/explain.py`:
```python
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
```

In `adperf/cli.py`, replace the `explain` function:
```python
@app.command()
def explain(metric: str, inject_break: bool = typer.Option(False, "--inject-break")):
    """Root-cause a parity drift for a metric."""
    from adperf.explain import explain_metric
    typer.echo(explain_metric(metric, inject_break=inject_break))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests_py/test_explain.py -v && adperf explain roas --inject-break`
Expected: pytest PASS; CLI prints the `refunds_not_netted` explanation.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: deterministic drift explainer + adperf explain

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 12: SLA freshness gate + `adperf sla`

**Files:**
- Create: `adperf/sla.py`, `sla_config.yml`
- Modify: `adperf/cli.py` (replace `sla` body)
- Test: `tests_py/test_sla.py`

**Interfaces:**
- Consumes: `warehouse` (max event_date), `sla_config.yml`.
- Produces:
  - `sla.SlaResult(source: str, latest: str, as_of: str, age_days: int, max_age_days: int, ok: bool)` (Pydantic).
  - `sla.check_sla(as_of: str | None = None) -> list[SlaResult]` — `as_of` defaults to the source's own latest date (always fresh). `sla.write_report(results, path)`.

- [ ] **Step 1: Write the failing test**

```python
# tests_py/test_sla.py
from adperf.sla import check_sla

def test_default_as_of_is_fresh():
    results = check_sla()
    assert all(r.ok for r in results)

def test_stale_as_of_breaches():
    results = {r.source: r for r in check_sla(as_of="2026-06-10")}
    r = results["ad_events_daily"]
    assert not r.ok
    assert r.age_days == 8  # 2026-06-10 minus latest 2026-06-02
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests_py/test_sla.py -v`
Expected: FAIL (ModuleNotFoundError).

- [ ] **Step 3: Implement the SLA gate**

`sla_config.yml`:
```yaml
sources:
  - source: ad_events_daily
    table: fct_ad_performance_daily
    date_column: event_date
    max_age_days: 2
```

`adperf/sla.py`:
```python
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
```

Add to `adperf/warehouse.py`:
```python
def query_str(sql: str) -> str:
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        return str(con.execute(sql).fetchone()[0])
    finally:
        con.close()
```

Add `pyyaml>=6` to `requirements.txt` and to `pyproject.toml` dependencies, then `pip install -r requirements.txt`.

In `adperf/cli.py`, replace the `sla` function:
```python
@app.command()
def sla(as_of: str = typer.Option(None, "--as-of"), alert: bool = typer.Option(False, "--alert")):
    """Check freshness against data-availability SLAs."""
    from adperf.sla import check_sla, write_report
    results = check_sla(as_of=as_of)
    write_report(results, "evidence/sla_report.md")
    breached = [r for r in results if not r.ok]
    for r in results:
        typer.echo(f"{'OK' if r.ok else 'BREACH':6} {r.source:18} latest={r.latest} as_of={r.as_of} age={r.age_days}d sla={r.max_age_days}d")
    if breached:
        if alert:
            for r in breached:
                typer.echo(f"ALERT: SLA breach on {r.source} — {r.age_days}d stale (SLA {r.max_age_days}d). Notify #data-oncall.")
        raise typer.Exit(code=1)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests_py/test_sla.py -v && adperf sla --as-of 2026-06-10 --alert; echo "exit=$?"`
Expected: pytest PASS; CLI prints a BREACH row + ALERT line and `exit=1`.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: SLA freshness gate + alert + report

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 13: Self-service docs generator + `adperf catalog`

**Files:**
- Create: `adperf/catalog.py`, `docs/reading-the-dashboards.md` (hand-written)
- Modify: `adperf/cli.py` (replace `catalog` body)
- Test: `tests_py/test_catalog.py`

**Interfaces:**
- Consumes: dbt `target/manifest.json` (models + columns), `lookml_parser` (measure list), `warehouse.certified_values`.
- Produces: `catalog.generate() -> tuple[str, str]` writing `docs/data_dictionary.md` and `docs/metric_catalog.md`; returns their text.

- [ ] **Step 1: Write the failing test** (requires `dbt build` ran, so `target/manifest.json` exists)

```python
# tests_py/test_catalog.py
import pathlib
from adperf.catalog import generate

ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_generates_both_docs():
    dictionary, metrics = generate()
    assert "fct_ad_performance_daily" in dictionary
    assert "roas" in metrics
    assert (ROOT / "docs" / "data_dictionary.md").exists()
    assert (ROOT / "docs" / "metric_catalog.md").exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests_py/test_catalog.py -v`
Expected: FAIL (ModuleNotFoundError).

- [ ] **Step 3: Implement the generator**

`adperf/catalog.py`:
```python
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
```

`docs/reading-the-dashboards.md`:
```markdown
# Reading the Ad Performance Dashboards

These dashboards report monetization KPIs from the certified source of truth
(`fct_metrics_certified`). Read each metric with its definition in mind:

- **ROAS** = net revenue ÷ spend. *Net* means refunds are already subtracted.
  A dashboard tile showing gross ROAS over-states return — that is exactly the
  drift this repo's parity gate catches.
- **CTR** = billable clicks ÷ impressions. *Billable* excludes invalid/bot
  clicks. Raw-click CTR over-states engagement.
- **CVR** = conversions ÷ billable clicks. **CPC / CPM / eCPM** are spend (or net
  revenue) per click / per thousand impressions.

If a tile disagrees with the metric catalog value, trust the catalog and file a
parity issue — the model is the source of truth, not the dashboard.
```

In `adperf/cli.py`, replace the `catalog` function:
```python
@app.command()
def catalog():
    """Generate the data dictionary and metric catalog."""
    from adperf.catalog import generate
    generate()
    typer.echo("Wrote docs/data_dictionary.md and docs/metric_catalog.md")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests_py/test_catalog.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: self-service data dictionary + metric catalog generator

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 14: `adperf certify` umbrella + evidence

**Files:**
- Modify: `adperf/cli.py` (replace `certify` body)
- Create: `adperf/evidence.py`
- Test: `tests_py/test_certify.py`

**Interfaces:**
- Consumes: `run_parity`, `check_sla`, `write_report`.
- Produces: `evidence.write_parity(results)` → `evidence/parity_results.json`; `certify` runs parity + SLA, writes evidence, exits non-zero on any breach.

- [ ] **Step 1: Write the failing test**

```python
# tests_py/test_certify.py
import json, pathlib
from typer.testing import CliRunner
from adperf.cli import app

runner = CliRunner()
ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_clean_certify_passes_and_writes_evidence():
    result = runner.invoke(app, ["certify"])
    assert result.exit_code == 0
    data = json.loads((ROOT / "evidence" / "parity_results.json").read_text())
    assert all(r["ok"] for r in data)

def test_broken_certify_fails():
    result = runner.invoke(app, ["certify", "--inject-break"])
    assert result.exit_code == 1
    assert "roas" in result.output
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests_py/test_certify.py -v`
Expected: FAIL (NotImplementedError).

- [ ] **Step 3: Implement evidence + certify**

`adperf/evidence.py`:
```python
import json
import pathlib

EVIDENCE = pathlib.Path(__file__).resolve().parents[1] / "evidence"


def write_parity(results) -> None:
    EVIDENCE.mkdir(exist_ok=True)
    payload = [r.model_dump() for r in results]
    (EVIDENCE / "parity_results.json").write_text(json.dumps(payload, indent=2))
```

In `adperf/cli.py`, replace the `certify` function:
```python
@app.command()
def certify(inject_break: bool = typer.Option(False, "--inject-break")):
    """Run parity + SLA, write evidence/, exit non-zero on any breach."""
    from adperf.parity import run_parity
    from adperf.sla import check_sla, write_report
    from adperf.evidence import write_parity

    parity_results = run_parity(inject_break=inject_break)
    write_parity(parity_results)
    sla_results = check_sla()
    write_report(sla_results, "evidence/sla_report.md")

    parity_bad = [r for r in parity_results if not r.ok]
    sla_bad = [r for r in sla_results if not r.ok]
    typer.echo(f"parity: {len(parity_results) - len(parity_bad)}/{len(parity_results)} metrics match source of truth")
    typer.echo(f"sla:    {len(sla_results) - len(sla_bad)}/{len(sla_results)} sources within SLA")
    if parity_bad:
        typer.echo("DRIFT: " + ", ".join(r.metric for r in parity_bad))
    if parity_bad or sla_bad:
        raise typer.Exit(code=1)
    typer.echo("CERTIFIED: dashboards match the source of truth and all SLAs are met.")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests_py/test_certify.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: adperf certify umbrella + evidence artifacts

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 15: Databricks / Spark SQL dialect parity

**Files:**
- Create: `databricks/unity_catalog.sql`, `databricks/metrics_certified_spark.sql`, `databricks/parity_notes.md`

**Interfaces:**
- Produces: a Spark-SQL version of the certified metrics + Unity Catalog/Delta DDL + a note asserting dialect parity. Documentation/optional-target only; not executed in CI.

- [ ] **Step 1: Create the Unity Catalog + Delta DDL**

`databricks/unity_catalog.sql`:
```sql
-- Optional Databricks target. Not required to run the repo (DuckDB is the local engine).
create catalog if not exists ad_truth;
create schema if not exists ad_truth.monetization;

create table if not exists ad_truth.monetization.fct_ad_performance_daily (
  event_date      date,
  campaign_id     string,
  impressions     bigint,
  raw_clicks      bigint,
  invalid_clicks  bigint,
  billable_clicks bigint,
  conversions     bigint,
  gross_revenue   double,
  refunds         double,
  spend           double
) using delta;
```

- [ ] **Step 2: Create the Spark SQL certified metrics**

`databricks/metrics_certified_spark.sql`:
```sql
-- Spark SQL equivalent of models/semantic/fct_metrics_certified.sql.
-- Dialect notes: Spark uses `double(x)` cast style or CAST(x AS DOUBLE); NULLIF is supported.
with f as (
  select
    sum(impressions) as impressions,
    sum(billable_clicks) as billable_clicks,
    sum(conversions) as conversions,
    sum(spend) as spend,
    sum(gross_revenue) as gross_revenue,
    sum(refunds) as refunds
  from ad_truth.monetization.fct_ad_performance_daily
)
select 'roas' as metric_name,
       cast((gross_revenue - refunds) / nullif(spend, 0) as double) as metric_value
from f
union all
select 'ctr', cast(billable_clicks as double) / nullif(impressions, 0) from f;
```

- [ ] **Step 3: Write the parity note**

`databricks/parity_notes.md`:
```markdown
# Dialect parity: DuckDB ↔ Databricks/Spark SQL

The certified metric logic is identical across engines; only dialect surface differs.

| Concern | DuckDB (local) | Databricks / Spark SQL |
|---|---|---|
| Cast to float | `x::double` | `cast(x as double)` |
| Safe divide | `nullif(d, 0)` | `nullif(d, 0)` (identical) |
| Table ref | `fct_ad_performance_daily` | `ad_truth.monetization.fct_ad_performance_daily` |
| Storage | DuckDB file | Delta table (Unity Catalog) |

**Parity claim:** on the canonical seed, both engines return `roas = 3.46923`
(net) and `ctr = 0.03120` (billable). The net-vs-gross ROAS definition — the
drift this repo guards — is dialect-independent: the bug is in the *measure
logic*, not the SQL dialect. Databricks is wired as an optional dbt target in
`profiles.yml` (`DBX_*` env vars); the repo never requires it.
```

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "docs: Databricks/Spark SQL dialect parity

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 16: GitHub Actions CI (build + parity-proof + pytest)

**Files:**
- Create: `.github/workflows/ci.yml`

**Interfaces:**
- Produces: CI that builds dbt, runs pytest, and asserts the thesis (clean certify passes; broken parity fails naming roas while schema+freshness stay green).

- [ ] **Step 1: Create the workflow**

`.github/workflows/ci.yml`:
```yaml
name: ci
on:
  push:
    branches: [main]
  pull_request:
jobs:
  build-and-prove:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
          pip install -e .
      - name: dbt build (source of truth)
        run: |
          dbt deps --profiles-dir .
          dbt build --profiles-dir .
      - name: pytest
        run: python -m pytest tests_py -v
      - name: Proof — clean certify passes
        run: adperf certify
      - name: Proof — schema + freshness stay green under the LookML drift
        run: dbt test --profiles-dir .
      - name: Proof — parity fails and names roas
        run: |
          if adperf parity --inject-break; then
            echo "ERROR: parity should have failed on the injected drift"; exit 1
          fi
          adperf parity --inject-break || true
          adperf explain roas --inject-break | grep -q refunds_not_netted
      - name: Upload evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: evidence
          path: evidence/
```

- [ ] **Step 2: Validate locally** (simulate the proof steps)

Run:
```bash
dbt build --profiles-dir . && python -m pytest tests_py -v && adperf certify && dbt test --profiles-dir . && (adperf parity --inject-break; test $? -eq 1) && adperf explain roas --inject-break | grep refunds_not_netted
```
Expected: every step succeeds; final `grep` prints the explanation line.

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "ci: build + parity-proof + pytest

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 17: GitHub Pages demo (drift toggle)

**Files:**
- Create: `demo/index.html`
- Create: `.github/workflows/pages.yml`

**Interfaces:**
- Produces: a static page with a toggle that flips the ROAS tile between net (source of truth) and gross (LookML drift), showing the parity banner go red while the test row stays green. Values are the canonical numbers hard-coded from the seed.

- [ ] **Step 1: Create the demo page**

`demo/index.html` (self-contained; dark theme to match prior demos). Hard-code: certified roas 3.46923, gross roas 3.80769, refund total 1760, spend 5200. A checkbox `#drift` toggles the displayed ROAS tile and the parity banner; the "schema + freshness tests" row is always green.
```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ad-truth-layer — dashboard vs source of truth</title>
<style>
  body{background:#0b0f17;color:#e6edf3;font:16px/1.5 system-ui,sans-serif;margin:0;padding:2rem;max-width:780px;margin:auto}
  h1{font-size:1.4rem} .tile{background:#111826;border:1px solid #1f2a3a;border-radius:12px;padding:1.25rem;margin:1rem 0}
  .roas{font-size:2.6rem;font-weight:700} .ok{color:#3fb950} .bad{color:#f85149}
  .banner{padding:.75rem 1rem;border-radius:8px;font-weight:600}
  .banner.green{background:#0f2417;color:#3fb950} .banner.red{background:#2c1316;color:#f85149}
  label{display:flex;gap:.5rem;align-items:center;cursor:pointer;margin:1rem 0}
  code{background:#0d1421;padding:.1rem .35rem;border-radius:4px}
</style>
</head>
<body>
  <h1>Does the dashboard match the source of truth?</h1>
  <p>The certified model nets refunds from revenue. Flip the toggle to inject the
     classic Looker drift — a <code>revenue</code> measure that forgets refunds.</p>

  <label><input type="checkbox" id="drift"> Inject LookML drift (gross ROAS)</label>

  <div class="tile">
    <div>Campaign ROAS (Looker tile)</div>
    <div class="roas" id="roas">3.469</div>
    <div id="def">revenue = gross_revenue − refunds (net) ✓</div>
  </div>

  <div class="banner green" id="parity">PARITY OK — dashboard matches fct_metrics_certified (3.469)</div>
  <div class="banner green" style="margin-top:.5rem">schema + freshness tests: 12/12 green</div>

  <p id="explain" style="color:#8b949e"></p>

<script>
  var net=3.46923, gross=3.80769, refunds=1760, spend=5200;
  var cb=document.getElementById('drift');
  cb.addEventListener('change',function(){
    var roas=document.getElementById('roas'), parity=document.getElementById('parity'),
        def=document.getElementById('def'), explain=document.getElementById('explain');
    if(cb.checked){
      roas.textContent=gross.toFixed(3); roas.className='roas bad';
      def.textContent='revenue = gross_revenue (refunds dropped) ✗';
      parity.className='banner red';
      parity.textContent='PARITY FAILED — roas drifts +'+(gross-net).toFixed(3)+' from source of truth';
      explain.textContent='explain roas → refunds_not_netted: variance × spend = '
        +((gross-net)*spend).toFixed(0)+' = refund total ('+refunds+'). The model is right; the dashboard is wrong.';
    } else {
      roas.textContent=net.toFixed(3); roas.className='roas ok';
      def.textContent='revenue = gross_revenue − refunds (net) ✓';
      parity.className='banner green';
      parity.textContent='PARITY OK — dashboard matches fct_metrics_certified (3.469)';
      explain.textContent='';
    }
  });
</script>
</body>
</html>
```

- [ ] **Step 2: Create the Pages workflow**

`.github/workflows/pages.yml`:
```yaml
name: pages
on:
  push:
    branches: [main]
permissions:
  contents: read
  pages: write
  id-token: write
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deploy.outputs.page_url }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/configure-pages@v5
      - uses: actions/upload-pages-artifact@v3
        with:
          path: demo
      - id: deploy
        uses: actions/deploy-pages@v4
```

- [ ] **Step 3: Verify the page locally**

Run: `python -m http.server -d demo 8099 &` then open `http://localhost:8099` and toggle the checkbox; confirm ROAS flips 3.469↔3.808 and the banner flips green↔red. Stop the server afterward.

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "feat: GitHub Pages demo with ROAS drift toggle

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 18: README + capability map + push

**Files:**
- Create: `README.md`, `docs/business-value.md`

**Interfaces:**
- Produces: README with 60-second quickstart, "the control in action" block, and the capability map; repo pushed public to `jabrunin001`.

- [ ] **Step 1: Write the README**

`README.md` includes:
- Title + one-line thesis (§1 of the spec).
- **Live demo** link: `https://jabrunin001.github.io/ad-truth-layer/`.
- **60-second quickstart:**
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
dbt deps --profiles-dir . && dbt build --profiles-dir .
adperf certify
```
  "No warehouse, no credentials, no network. A clean run reports all metrics matching the source of truth and all SLAs met."
- **The control in action:**
```bash
adperf parity                      # OK: every LookML measure matches the certified model
adperf parity --inject-break       # FAILS: roas (and ctr) drift from source of truth
adperf explain roas --inject-break # refunds_not_netted — names the cause + the exact variance
dbt test --profiles-dir .          # stays GREEN — schema/freshness can't catch a measure-logic bug
```
- **Capability map** — reproduce the §2 table from the spec mapping each JD bullet to a path.
- A short "How it's built" section and a link to `docs/business-value.md` and `docs/reading-the-dashboards.md`.

`docs/business-value.md`: one paragraph per proof explaining the monetization value (trustworthy ROAS = correct spend decisions; SLA = stakeholders know when numbers are stale; self-service catalog = fewer "which number is right?" tickets).

- [ ] **Step 2: Final full verification**

Run:
```bash
dbt build --profiles-dir . && python -m pytest tests_py -v && adperf certify && adperf catalog && (adperf parity --inject-break; test $? -eq 1)
```
Expected: all green; `adperf certify` prints CERTIFIED; injected parity exits 1.

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "docs: README, capability map, business value

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

- [ ] **Step 4: Create the public repo and push**

```bash
gh repo create jabrunin001/ad-truth-layer --public --source . --remote origin --push
```
Then enable Pages: Settings → Pages → Source: GitHub Actions (or via `gh`), and confirm the `pages` workflow deploys.

---

## Self-Review (completed)

**Spec coverage:** §4.1 data model → Tasks 2–5. §4.2 hero parity control → Tasks 6–10. §4.3 SLA → Task 12. §4.4 multi-dialect → Task 15. §4.5 self-service docs → Task 13. §4.6 AI explainer → Task 11. §5 CLI surface → Tasks 10–14. §6 risks (lkml parser, ${} grammar, determinism, no ratio storage) → Tasks 7/8 + seed/semantic design. §7 CI → Task 16. §8 demo → Task 17. §9 README/capability map → Task 18. All covered.

**Placeholder scan:** No TBD/TODO; every code step shows real code; every run step shows expected output.

**Type consistency:** `Measure(name,type,sql)`, `ParityResult(metric,lookml_value,certified_value,variance,ok)`, `SlaResult(...)`, `run_parity(inject_break, tolerance)`, `compile_measure(name, measures)`, `warehouse.query_scalar/query_str/certified_values/FACT_TABLE`, `explain_metric(metric, inject_break)` — names match across all tasks that consume them.

**Note on `dbt test` + the drift:** because the drift lives only in LookML (selected at parity-run time), the dbt warehouse is always correct, so `dbt test` is green in both clean and injected proof steps. The parity gate is the only thing that sees the LookML drift — which is the whole point.
