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
