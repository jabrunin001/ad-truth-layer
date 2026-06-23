-- Optional Databricks target. Not required to run the repo (DuckDB is the local engine).
create catalog if not exists ad_truth;
create schema if not exists ad_truth.monetization;

create table if not exists ad_truth.monetization.fct_ad_performance_daily (
  event_date      date,
  campaign_id     string,
  impressions     bigint,
  raw_clicks      bigint,
  invalid_clicks  bigint,
  billable_clicks bigint,
  conversions     bigint,
  gross_revenue   double,
  refunds         double,
  spend           double
) using delta;
