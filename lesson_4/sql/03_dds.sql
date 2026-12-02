-- Строка истории = версия одной пары промо–продукт.
select promo_id,product_id,status,discount_percent,mechanic_id,valid_from,valid_to,is_current from dds.fct_promo_products where promo_id in ('P00001','P00003','P00004') order by promo_id,product_id,valid_from;
