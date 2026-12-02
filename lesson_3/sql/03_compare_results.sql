-- Обе реализации читают stg.demo_orders и дают одинаковые бизнес-итоги.
-- Запускайте после функций и после dbt run.
select 'functions' as approach,customer_id,order_count,total_amount
from classic_dm.customer_totals
union all
select 'dbt' as approach,customer_id,order_count,total_amount
from demo.demo_customer_totals
order by customer_id,approach;
