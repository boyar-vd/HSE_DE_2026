-- Нарушение составного ключа витрины.
select order_date,channel from {{ ref('sales_daily') }}
group by order_date,channel having count(*)>1
