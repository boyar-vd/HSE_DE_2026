-- Первый наблюдавшийся момент. Пара SKU0008 отсутствует в текущем плане, но остаётся в истории.
with moment as (select min(valid_from) as t from dds.fct_promo_products where promo_id='P00001')
select h.promo_id,h.product_id,h.status,h.discount_percent
from dds.fct_promo_products h join moment m
  on h.valid_from<=m.t and (h.valid_to>m.t or h.valid_to is null)
where h.promo_id='P00001' order by h.product_id;
