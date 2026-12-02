-- Детальные версии участия продукта в промо. Это не таблица продаж.
select dbt_scd_id as version_key,promo_product_key,promo_id,product_id,
       md5('product:' || product_id) as product_key,
       md5('retailer:' || retailer_id) as retailer_key,
       promo_name,status,retailer_id,start_date,end_date,mechanic_id,discount_percent,bundle_size,
       row_hash,source_system,snapshot_id,loaded_at,last_modified_date,
       dbt_valid_from as valid_from,dbt_valid_to as valid_to,
       (dbt_valid_to is null) as is_current
from {{ ref('promo_product_history') }}
