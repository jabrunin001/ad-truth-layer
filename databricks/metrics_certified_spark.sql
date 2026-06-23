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
