select event_date, campaign_id, refund_amount
from {{ ref('refunds') }}
