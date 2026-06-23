select cr.creative_id, cr.campaign_id, cr.format, c.advertiser
from {{ ref('stg_creatives') }} cr
join {{ ref('stg_campaigns') }} c using (campaign_id)
