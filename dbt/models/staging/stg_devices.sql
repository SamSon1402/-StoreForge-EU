-- One row per IoT device (ESL / e-paper / DOOH) from the Azure registry.

select
    device_id,
    store_source_id,
    upper(device_type) as device_type,     -- ESL | EPAPER | DOOH
    sales_area_code,
    status = 'active' as is_active,
    last_seen_at
from {{ source('raw', 'devices') }}
where lower(device_type) in ('esl', 'epaper', 'dooh')
