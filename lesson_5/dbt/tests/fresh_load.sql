-- loaded_at — время загрузки примера, order_date — историческая бизнес-дата.
select max(loaded_at) as last_load from {{ source('ods','orders') }} having max(loaded_at) < current_timestamp - interval '7 days'
