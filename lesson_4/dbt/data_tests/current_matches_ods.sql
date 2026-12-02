-- Текущая история обязана полностью совпадать с типизированным входом.
(select promo_product_key,row_hash from {{ ref('ods_calendar') }}
 except select promo_product_key,row_hash from {{ ref('current_promo_products') }})
union all
(select promo_product_key,row_hash from {{ ref('current_promo_products') }}
 except select promo_product_key,row_hash from {{ ref('ods_calendar') }})
