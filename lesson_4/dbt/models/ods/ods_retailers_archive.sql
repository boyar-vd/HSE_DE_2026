{{ config(alias='retailers_archive') }}
-- Архив типизированных справочников по полным пакетам.
select snapshot_id,retailer_id,name,region
from {{ source('stg','retailers') }}
