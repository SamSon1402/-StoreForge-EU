-- Standardise the deduplicated golden store records:
-- one canonical banner, normalised postal codes, validated geo point.

with golden as (
    select * from {{ source('staging', 'store_golden') }}
),

attrs as (
    select
        g.store_key,
        g.country,
        s.banner,
        s.name,
        s.address,
        s.postal_code,
        s.latitude,
        s.longitude
    from golden g
    left join {{ source('raw', 'stores_union') }} s using (source_id)
)

select
    store_key,
    country,
    -- collapse banner spellings to a single canonical value
    case
        when lower(banner) like 'inter%' then 'Intermarché'
        when lower(banner) like 'brico%' then 'Bricomarché'
        when lower(banner) like 'netto%' then 'Netto'
        else initcap(banner)
    end as banner,
    trim(name) as store_name,
    trim(address) as address,
    -- FR/BE/PT are 5-digit; PL is NN-NNN. Strip stray whitespace either way.
    regexp_replace(postal_code, r'\s', '') as postal_code,
    st_geogpoint(longitude, latitude) as geo
from attrs
where latitude is not null
  and longitude is not null
