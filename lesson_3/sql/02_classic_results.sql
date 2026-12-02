-- Выполнять блоками в DBeaver: типизированные заказы и итог по покупателям.
select order_id,customer_id,order_date,amount
from classic_ods.orders order by order_id;

-- CLI-помощник sql.py выводит результат последнего SELECT файла.
select customer_id,order_count,total_amount
from classic_dm.customer_totals order by customer_id;
