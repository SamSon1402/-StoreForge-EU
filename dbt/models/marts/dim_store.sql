{{ config(materialized='table', cluster_by=['country', 'banner']) }}

-- The store dimension delivered to the RAT platform: one row per physical store.

select
    store_key,
    country,
    banner,
    store_name,
    address,
    postal_code,
    geo,
    current_timestamp() as built_at
from {{ ref('stg_stores') }}
