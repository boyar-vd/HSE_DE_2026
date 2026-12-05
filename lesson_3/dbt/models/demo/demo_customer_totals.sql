{{ config(materialized='view') }}
-- Модель 2. Одна строка — покупатель: считаем количество и сумму его заказов.
-- ref связывает эту модель с demo_orders и задаёт порядок построения.
select 
    customer_id,
    count(*) as order_count,
    sum(amount) as total_amount
from {{ ref('demo_orders') }}
group by customer_id
