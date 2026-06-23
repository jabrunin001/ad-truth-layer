# Data Dictionary

Generated from the dbt manifest.

## `stg_campaigns`

Campaign dimension seed typed and renamed; one row per campaign.

| Column | Description |
|---|---|
| campaign_id |  |

## `stg_ad_events`

Typed and renamed ad event rows; one row per campaign per day from the raw seed.

| Column | Description |
|---|---|
| campaign_id |  |
| billable_clicks | raw_clicks minus invalid_clicks; the click count used for CTR and cost-per-click. |

## `stg_refunds`

Refund events seed typed and renamed; one row per campaign refund record.

| Column | Description |
|---|---|
| campaign_id |  |

## `stg_creatives`

Creative dimension seed typed and renamed; one row per creative.

| Column | Description |
|---|---|
| creative_id |  |

## `dim_creative`

Creative dimension; one row per creative with format and copy metadata.

| Column | Description |
|---|---|
| creative_id |  |

## `dim_campaign`

Campaign dimension; one row per campaign with name, channel, and budget attributes.

| Column | Description |
|---|---|
| campaign_id |  |

## `fct_ad_performance_daily`

Daily ad performance at campaign x day grain (additive measures only).

| Column | Description |
|---|---|
| event_date | Calendar date of the ad events; half of the campaign x day grain key. |
| campaign_id | Foreign key to dim_campaign; half of the campaign x day grain key. |
| impressions | Total ad impressions served on this date for this campaign. |
| raw_clicks | Total clicks recorded before invalid-click filtering. |
| invalid_clicks | Clicks flagged as invalid (bot or duplicate); subtracted from raw_clicks to get billable_clicks. |
| billable_clicks | raw_clicks minus invalid_clicks; the click count used in CTR and cost-per-click calculations. |
| conversions | Attributed conversion events (purchases, sign-ups) for this campaign on this date. |
| gross_revenue | Revenue before refunds; used to calculate net_revenue in the semantic layer. |
| refunds | Refund amounts for this campaign on this date; subtracted from gross_revenue to get net revenue. |
| spend | Total media spend for this campaign on this date. |

## `fct_metrics_certified`

Single source of truth: one row per certified metric. Ratios (roas, ctr) live ONLY here — never in the marts layer.

| Column | Description |
|---|---|
| metric_name | Slug identifier for the metric (e.g. roas, ctr, impressions, conversions, spend). |
| metric_value | Certified scalar value for the metric. roas is net of refunds; ctr is based on billable_clicks. |

