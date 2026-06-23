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
