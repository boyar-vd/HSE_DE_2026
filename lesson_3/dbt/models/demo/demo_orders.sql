-- Модель 1. Читаем входную таблицу STG и приводим текстовые значения к нужным типам.
-- table-материализация сохраняет результат в demo.demo_orders.
select 
    order_id::integer as order_id,
    customer_id,
    order_date_text::date as order_date,
    amount_text::numeric(12,2) as amount
from {{ source('stg', 'demo_orders') }}
