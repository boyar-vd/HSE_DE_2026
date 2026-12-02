{{ config(alias='promotions') }}
-- Убираем повтор заголовка промо, появившийся из-за плоского обменного формата.
select distinct snapshot_id,promo_id,promo_name,status,retailer_id,start_date,end_date,
       mechanic_id,discount_percent,bundle_size,last_modified_date
from {{ ref('ods_calendar') }}
