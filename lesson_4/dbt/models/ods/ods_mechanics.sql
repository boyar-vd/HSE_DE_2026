{{ config(alias='mechanics') }}
select d.snapshot_id,d.mechanic_id,name,min_products::integer as min_products
from {{ source('stg','mechanics') }} d
join {{ source('stg','current_batch') }} b using(snapshot_id)
