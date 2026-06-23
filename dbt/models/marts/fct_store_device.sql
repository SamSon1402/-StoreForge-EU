-- Bind each device to its golden store via the source-id crosswalk.

with xref as (
    select store_key, source_id from {{ ref('stg_store_xref') }}
)

select
    d.device_id,
    x.store_key,
    d.device_type,
    d.sales_area_code,
    d.is_active
from {{ ref('stg_devices') }} d
inner join xref x
    on d.store_source_id = x.source_id
