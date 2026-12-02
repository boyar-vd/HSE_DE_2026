-- Текущий справочник продуктов: стабильный технический ключ для связей DDS.
select *,md5('product:' || product_id) as product_key
from {{ ref('ods_products') }}
