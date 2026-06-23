select creative_id, campaign_id, format
from {{ ref('creatives') }}
