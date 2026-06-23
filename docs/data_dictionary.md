# Data Dictionary

Generated from the dbt manifest.

## `stg_campaigns`

| Column | Description |
|---|---|
| campaign_id |  |

## `stg_creatives`

| Column | Description |
|---|---|
| creative_id |  |

## `stg_refunds`

| Column | Description |
|---|---|
| campaign_id |  |

## `stg_ad_events`

| Column | Description |
|---|---|
| campaign_id |  |
| billable_clicks |  |

## `fct_ad_performance_daily`

Daily ad performance at campaign x day grain (additive measures only).

| Column | Description |
|---|---|
| campaign_id |  |
| impressions |  |
| billable_clicks |  |
| spend |  |

## `dim_campaign`

| Column | Description |
|---|---|
| campaign_id |  |

## `dim_creative`

| Column | Description |
|---|---|
| creative_id |  |

## `fct_metrics_certified`

Single source of truth: one row per certified metric. Ratios live ONLY here.

| Column | Description |
|---|---|
| metric_name |  |
| metric_value |  |

