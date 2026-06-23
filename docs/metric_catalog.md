# Metric Catalog

Each certified metric is the single source of truth. The LookML column shows the matching Looker measure.

| Metric | Certified value | LookML measure SQL |
|---|---|---|
| billable_clicks | 2340.00000 | `${TABLE}.billable_clicks` |
| cpc | 2.22222 | `_(not surfaced in Looker)_` |
| cpm | 69.33333 | `_(not surfaced in Looker)_` |
| ctr | 0.03120 | `${billable_clicks} / nullif(${impressions}, 0)` |
| cvr | 0.08462 | `_(not surfaced in Looker)_` |
| ecpm | 240.53333 | `_(not surfaced in Looker)_` |
| gross_revenue | 19800.00000 | `${TABLE}.gross_revenue` |
| impressions | 75000.00000 | `${TABLE}.impressions` |
| refunds | 1760.00000 | `${TABLE}.refunds` |
| revenue | 18040.00000 | `${gross_revenue} - ${refunds}` |
| roas | 3.46923 | `${revenue} / nullif(${spend}, 0)` |
| spend | 5200.00000 | `${TABLE}.spend` |
