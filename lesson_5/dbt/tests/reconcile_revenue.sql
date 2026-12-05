-- Независимо сверяем витрину с ODS: результат проверки должен быть пустым.
with actual as (select sum(revenue) as revenue,sum(paid_orders) as orders from {{ ref('sales_daily') }}),
expected as (select sum(amount) as revenue,count(*) as orders from {{ source('ods','orders') }} where status='paid')
select a.* from actual a join expected e on true
where a.revenue is distinct from e.revenue or a.orders is distinct from e.orders
