-- The contract the delivery side consumes. A store is campaign-ready when it has
-- clean geo, a known banner, and at least one active delivery device.

with devices as (
    select
        store_key,
        count(*)                       as device_count,
        count(distinct sales_area_code) as areas_covered,
        countif(is_active)             as active_devices
    from {{ ref('fct_store_device') }}
    group by store_key
)

select
    s.store_key,
    s.country,
    s.banner,
    coalesce(d.device_count, 0)   as device_count,
    coalesce(d.areas_covered, 0)  as areas_covered,
    coalesce(d.active_devices, 0) as active_devices,
    (
        s.geo is not null
        and s.banner is not null
        and coalesce(d.active_devices, 0) > 0
    ) as is_campaign_ready
from {{ ref('dim_store') }} s
left join devices d using (store_key)
