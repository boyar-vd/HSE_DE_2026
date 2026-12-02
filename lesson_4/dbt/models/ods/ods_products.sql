{{ config(alias='products') }}
select d.* from {{ ref('ods_products_archive') }} d
join {{ source('stg','current_batch') }} b using(snapshot_id)
