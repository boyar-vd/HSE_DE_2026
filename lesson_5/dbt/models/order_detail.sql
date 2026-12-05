{{ config(materialized='view') }}
-- Гранулярность: один заказ. Сначала сворачиваем позиции, чтобы JOIN не размножил сумму.
with items as (
    select 
        order_id,
        count(*) as item_count
    from {{ source('ods','order_items') }} 
    group by order_id
)
select 
    o.order_id,
    o.order_date,
    o.channel,
    o.status,
    o.amount,
    o.loaded_at,
    coalesce(i.item_count, 0) as item_count
from {{ source('ods','orders') }} o
left join items i 
    on o.order_id=i.order_id
