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
