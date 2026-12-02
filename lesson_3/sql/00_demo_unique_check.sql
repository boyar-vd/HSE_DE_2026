-- Упрощённый запрос generic-теста unique. Одна строка результата = один повторяющийся ключ.
-- unique не заменяет not_null: NULL проверяется отдельно.
select order_id,count(*) as n_records
from demo.demo_orders
where order_id is not null
group by order_id
having count(*)>1;
