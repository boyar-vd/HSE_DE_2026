select a.version_key from {{ ref('fct_promo_products') }} a
join {{ ref('fct_promo_products') }} b on a.promo_product_key=b.promo_product_key and a.version_key<b.version_key
where a.valid_from<coalesce(b.valid_to,'infinity'::timestamptz)
  and b.valid_from<coalesce(a.valid_to,'infinity'::timestamptz)
