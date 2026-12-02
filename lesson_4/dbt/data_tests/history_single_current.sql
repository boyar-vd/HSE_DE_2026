select promo_product_key from {{ ref('fct_promo_products') }} where is_current group by 1 having count(*)>1
