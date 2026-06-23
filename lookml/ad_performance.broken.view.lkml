view: ad_performance {
  sql_table_name: fct_ad_performance_daily ;;

  dimension: campaign_id {
    type: string
    sql: ${TABLE}.campaign_id ;;
  }

  dimension_group: event {
    type: time
    timeframes: [date]
    sql: ${TABLE}.event_date ;;
  }

  measure: impressions {
    type: sum
    sql: ${TABLE}.impressions ;;
  }

  measure: billable_clicks {
    type: sum
    sql: ${TABLE}.billable_clicks ;;
  }

  measure: raw_clicks {
    type: sum
    sql: ${TABLE}.raw_clicks ;;
  }

  measure: conversions {
    type: sum
    sql: ${TABLE}.conversions ;;
  }

  measure: spend {
    type: sum
    sql: ${TABLE}.spend ;;
  }

  measure: gross_revenue {
    type: sum
    sql: ${TABLE}.gross_revenue ;;
  }

  measure: refunds {
    type: sum
    sql: ${TABLE}.refunds ;;
  }

  measure: revenue {
    type: number
    sql: ${gross_revenue} ;;
  }

  measure: roas {
    type: number
    sql: ${revenue} / nullif(${spend}, 0) ;;
  }

  measure: ctr {
    type: number
    sql: ${raw_clicks} / nullif(${impressions}, 0) ;;
  }
}
