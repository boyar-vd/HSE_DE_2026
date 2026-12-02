{{ config(alias='products_archive') }}
-- Архив типизированных справочников по полным пакетам.
select snapshot_id,product_id,name,category,brand
from {{ source('stg','products') }}
