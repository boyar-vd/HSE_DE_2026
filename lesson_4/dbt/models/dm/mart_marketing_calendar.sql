-- Витрина текущего календаря: одна строка — одно промо.
-- SCD2 уже отфильтрован в current_promo_products, поэтому старые версии не размножают JOIN.
select c.promo_id, c.promo_name, c.status,
       c.start_date, c.end_date, c.discount_percent,
       r.retailer_id, r.name as retailer_name, r.region,
       m.name as mechanic_name,
       array_agg(p.product_id order by p.product_id) as product_ids,
       array_agg(p.name order by p.product_id) as product_names,
       count(*)::integer as product_count
from {{ ref('current_promo_products') }} c
join {{ ref('dim_product') }} p on p.product_key = c.product_key
join {{ ref('dim_retailer') }} r on r.retailer_key = c.retailer_key
join {{ ref('ods_mechanics') }} m on m.mechanic_id = c.mechanic_id
group by c.promo_id, c.promo_name, c.status,
         c.start_date, c.end_date, c.discount_percent,
         r.retailer_id, r.name, r.region, m.name
