-- Crosswalk: every source id that collapsed into a golden store.
-- Devices register against the source id they were first seen with, so we resolve
-- them through this bridge rather than the survivor's source id alone.

select
    store_key,
    source_id
from {{ source('staging', 'store_golden') }},
    unnest(merged_source_ids) as source_id
