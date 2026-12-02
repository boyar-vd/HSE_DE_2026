select * from {{ ref('fct_promo_products') }} where is_current
