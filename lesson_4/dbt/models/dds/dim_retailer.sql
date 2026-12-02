-- Текущий справочник торговых сетей: стабильный технический ключ для связей DDS.
select *,md5('retailer:' || retailer_id) as retailer_key
from {{ ref('ods_retailers') }}
