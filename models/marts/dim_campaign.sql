select campaign_id, campaign_name, advertiser, objective, start_date
from {{ ref('stg_campaigns') }}
