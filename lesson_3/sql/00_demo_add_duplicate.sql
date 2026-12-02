-- Намеренно портим только маленькую учебную таблицу, не исходный CSV и не историю промо.
-- Если 101 встречается один раз, добавляем одну копию. Повтор файла новые копии не создаёт.
insert into demo.demo_orders(order_id,customer_id,order_date,amount)
select order_id,customer_id,order_date,amount
from demo.demo_orders
where order_id=101
  and (select count(*) from demo.demo_orders where order_id=101)=1;
-- Показываем найденный повтор: 101 / 2.
select order_id,count(*) as n_records from demo.demo_orders
group by order_id having count(*)>1;
