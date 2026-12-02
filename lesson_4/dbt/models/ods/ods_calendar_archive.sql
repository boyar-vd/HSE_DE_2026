{{ config(alias='calendar_archive', indexes=[{'columns':['snapshot_id','retailer_id','product_id']}]) }}
-- ODS: типизируем все принятые пакеты. Архив позволяет сверить типизированное состояние любого принятого пакета.
with typed as (
 select c.snapshot_id,b.as_of,b.loaded_at,'marketing_calendar'::text as source_system,
        c.promo_id,c.product_id,c.promo_name,c.status,c.retailer_id,
        c.start_date::date as start_date,c.end_date::date as end_date,c.mechanic_id,
        c.discount_percent::numeric(5,2) as discount_percent,
        c.bundle_size::integer as bundle_size,c.last_modified_date::timestamptz as last_modified_date
 from {{ source('stg','calendar') }} c
 join {{ source('stg','batches') }} b using(snapshot_id)
)
select *,md5('promo_product:' || promo_id || ':' || product_id) as promo_product_key,
       -- JSON-массив из скаляров однозначно кодирует значения и NULL для хеша.
       -- Служебные времена не включаем: новая доставка не означает бизнес-изменение.
       md5(jsonb_build_array(promo_id,product_id,promo_name,status,retailer_id,
           start_date,end_date,mechanic_id,discount_percent,bundle_size)::text) as row_hash
from typed
