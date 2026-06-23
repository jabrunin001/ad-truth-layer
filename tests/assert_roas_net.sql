-- Certified roas must net refunds. If it equals gross roas, the definition regressed.
select 1
from {{ ref('fct_metrics_certified') }}
where metric_name = 'roas'
  and abs(metric_value - (19800.0 / 5200.0)) < 0.0001
