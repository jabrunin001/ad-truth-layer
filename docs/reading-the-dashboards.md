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
