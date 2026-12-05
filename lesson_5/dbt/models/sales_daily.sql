-- Гранулярность: день заказа × канал. Храним слагаемые, средний чек считаем при чтении.
select 
    order_date,
    channel,
    count(*) as paid_orders,
    sum(amount) as revenue
from {{ ref('order_detail') }}
where status='paid'
group by 
    order_date,
    channel
