-- Упрощённый запрос not_null: возвращает строки с отсутствующим значением.
select order_id from demo.demo_orders where order_id is null;
