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
